#!/usr/bin/env python3
"""Package the Firefox workspace with Binder's existing offline viewers.

Needs Pillow for icon sizes. Never changes Android or vendored source files.
"""
import argparse
import base64
import html
import json
from pathlib import Path
import re
import shutil
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "extension"
VIEWERS = ("pdf", "docx", "xlsx", "pptx", "md", "text", "prose", "epub")


def prepare_page(source, target, policy):
    scripts = []

    def remove_script(match):
        attrs, body = match.groups()
        if re.search(r"\bnomodule\b", attrs):
            return ""
        src = re.search(r'\bsrc=[\"\']([^\"\']+)[\"\']', attrs)
        kind = re.search(r'\btype=[\"\']([^\"\']+)[\"\']', attrs)
        name = src.group(1) if src else f"{source.stem}-inline-{len(scripts)}.js"
        if not src:
            (target.parent / name).write_text(body)
        spec = {"src": name}
        if kind:
            spec["type"] = kind.group(1)
        scripts.append(spec)
        return ""

    content = re.sub(r"<script\b([^>]*)>(.*?)</script>", remove_script, source.read_text(), flags=re.S | re.I)
    content, count = re.subn(r'<meta http-equiv="Content-Security-Policy" content="[^"]*">',
                             f'<meta http-equiv="Content-Security-Policy" content="{html.escape(policy, quote=True)}">', content)
    if count != 1:
        raise ValueError(f"Expected exactly one CSP in {source.name}")
    if source.stem == "pdf":
        main = next(i for i, spec in enumerate(scripts) if spec["src"] == "pdf.mjs")
        scripts[main:main + 1] = [{"src": name} for name in (
            "browser-pdf-assets.js", "browser-pdf-lib.js", "browser-pdf-main.js")]
    config = html.escape(json.dumps(scripts, separators=(",", ":")), quote=True)
    content = content.replace("</body>", f'<script src="browser-frame.js" data-scripts="{config}"></script>\n</body>')
    target.write_text(content)


def prepare_pdf(viewer):
    """Load private packaged modules inside Firefox's opaque sandbox, without public resources."""
    library = (viewer / "lib/pdf.min.mjs").read_text()
    library, exports = re.subn(r"export\{[^{}]+\};\s*$", "", library)
    if exports != 1 or "globalThis.pdfjsLib=" not in library or re.search(r"\bimport\s+[^(']", library):
        raise ValueError("Review the private PDF module adapter after upgrading pdf.js")
    library = library.replace("import.meta.url", "binderPdfModuleUrl")
    # The library publishes its own API globally. An async closure retains its Node-only
    # top-level-await syntax without evaluating code strings or exposing extension APIs.
    (viewer / "browser-pdf-lib.js").write_text(
        'window.binderPdfReady = (async function () {\nconst binderPdfModuleUrl = new URL("lib/pdf.min.mjs", document.baseURI).href;\n' + library + "\n})();\n")
    worker = (viewer / "lib/pdf.worker.min.mjs").read_text()
    encoded = {}
    for folder in ("cmaps", "wasm"):
        for path in sorted((viewer / "lib" / folder).rglob("*")):
            if path.is_file() and path.suffix in (".bcmap", ".wasm"):
                encoded[path.relative_to(viewer / "lib").as_posix()] = base64.b64encode(path.read_bytes()).decode("ascii")
    (viewer / "browser-pdf-assets.js").write_text(
        "window.binderPdfWorkerUrl = URL.createObjectURL(new Blob([" + json.dumps(worker) + "], {type: 'text/javascript'}));\n"
        "(function () {\nconst assets = " + json.dumps(encoded, separators=(",", ":")) + ";\n"
        "window.binderPdfBinaryFactory = class {\n"
        "  async fetch({kind, filename}) {\n"
        "    const folder = {cMapUrl:'cmaps/', wasmUrl:'wasm/'}[kind];\n"
        "    const key = folder + filename;\n"
        "    if (!folder || !Object.hasOwn(assets, key)) throw new Error('Missing packaged PDF asset');\n"
        "    return Uint8Array.from(atob(assets[key]), c => c.charCodeAt(0));\n"
        "  }\n};\n})();\n")
    main = (viewer / "pdf.mjs").read_text()
    old = 'import * as pdfjsLib from "./lib/pdf.min.mjs";'
    worker_line = 'pdfjsLib.GlobalWorkerOptions.workerSrc = "./lib/pdf.worker.min.mjs";'
    if main.count(old) != 1 or main.count(worker_line) != 1 or main.count("opts.cMapPacked = true;") != 1:
        raise ValueError("Review the PDF worker boundary after the shared viewer changed")
    main = main.replace(old, "var pdfjsLib = globalThis.pdfjsLib;")
    main = main.replace(worker_line, "pdfjsLib.GlobalWorkerOptions.workerPort = new Worker(window.binderPdfWorkerUrl, {type: 'module'});")
    main = main.replace("opts.cMapPacked = true;", "opts.cMapPacked = true;\n  opts.useWorkerFetch = false;\n  opts.BinaryDataFactory = window.binderPdfBinaryFactory;\n  opts.isEvalSupported = false;")
    (viewer / "browser-pdf-main.js").write_text("(async function () {\n" + main + "\n})();\n")


def build(output):
    output = output.resolve()
    if output != ROOT / "dist/firefox":
        raise ValueError("Generated extension output must be dist/firefox")
    if output.is_symlink():
        raise ValueError("Refusing a symlink output directory")
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    for name in ("background.js", "workspace.html", "workspace.css", "workspace.js", "formats.js", "files.js"):
        shutil.copyfile(SOURCE / name, output / name)
    manifest = json.loads((SOURCE / "manifest.json").read_text())
    renderer_policy = manifest["content_security_policy"]["sandbox"].split("; ", 1)[1]
    assets = ROOT / "app/src/main/assets"
    viewer = output / "viewer"
    shutil.copytree(assets / "viewer", viewer)
    # A copied HTML page must never accidentally become a privileged extension page.
    for path in viewer.rglob("*.html"):
        path.unlink()
    for name in VIEWERS:
        prepare_page(assets / f"viewer/{name}.html", viewer / f"{name}.html", renderer_policy)
    manifest["sandbox"]["pages"] = [f"viewer/{name}.html" for name in VIEWERS]
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    shutil.copyfile(SOURCE / "browser-frame.js", viewer / "browser-frame.js")
    prepare_pdf(viewer)
    # PPTXjs has one Android-specific URL; fail clearly if upstream changes this boundary.
    deck = viewer / "pptx.js"
    before = deck.read_text()
    old = 'pptxFileUrl: "/doc/file.pptx"'
    if before.count(old) != 1:
        raise ValueError("Review the presentation file adapter after the shared viewer changed")
    deck.write_text(before.replace(old, "pptxFileUrl: vwDocUrl()"))
    # Dark application surfaces do not force a document's own colors to turn over.
    (viewer / "browser-desktop.css").write_text(
        ":root { color-scheme: dark; }\n"
        "body { --vw-ground: #222226; --vw-card: #2E2E32; --vw-ink: #EEEEF0; "
        "--vw-accent: #DEDEE2; --vw-accent-ink: #29292D; }\n"
    )
    for name in VIEWERS:
        path = viewer / f"{name}.html"
        path.write_text(path.read_text().replace("</head>", '<link rel="stylesheet" href="browser-desktop.css">\n</head>'))
    icons = output / "icons"
    icons.mkdir()
    with Image.open(ROOT / "docs/branding/binder-icon.png") as icon:
        for size in (16, 32, 48, 128):
            icon.resize((size, size), Image.Resampling.LANCZOS).save(icons / f"binder-{size}.png")
    notices = (ROOT / "LICENSE").read_text() + "\n\n" + (assets / "licences.md").read_text()
    (output / "notices.js").write_text("export default " + json.dumps(notices) + ";\n")
    shutil.copyfile(ROOT / "LICENSE", output / "LICENSE")
    shutil.copyfile(assets / "licences.md", output / "THIRD_PARTY_NOTICES.md")
    archive = output.parent / f'binder-firefox-{manifest["version"]}.zip'
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for path in sorted(output.rglob("*")):
            if not path.is_file():
                continue
            info = zipfile.ZipInfo(path.relative_to(output).as_posix(), date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, path.read_bytes())
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    artifact = build(ROOT / "dist/firefox")
    print(f"Built {artifact.relative_to(ROOT)} ({artifact.stat().st_size / 1024 / 1024:.2f} MB)")
    print("Load dist/firefox/manifest.json from Firefox's about:debugging page.")
