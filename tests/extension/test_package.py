"""Package invariants that do not require a browser or Android toolchain."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("build_extension", ROOT / "scripts/build-extension.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = builder.build(ROOT / "dist/firefox")
        cls.output = ROOT / "dist/firefox"
        cls.manifest = json.loads((cls.output / "manifest.json").read_text())

    def test_no_browser_or_host_access_and_no_public_resources(self):
        self.assertEqual(self.manifest["permissions"], [])
        for key in ("host_permissions", "optional_host_permissions", "content_scripts", "web_accessible_resources", "externally_connectable"):
            self.assertNotIn(key, self.manifest)
        self.assertEqual(self.manifest["browser_specific_settings"]["gecko"]["data_collection_permissions"]["required"], ["none"])

    def test_every_document_page_is_sandboxed_and_scripts_are_packaged(self):
        pages = {str(p.relative_to(self.output)) for p in (self.output / "viewer").rglob("*.html")}
        self.assertEqual(pages, set(self.manifest["sandbox"]["pages"]))
        self.assertNotIn("allow-same-origin", self.manifest["content_security_policy"]["sandbox"])
        for relative in pages:
            text = (self.output / relative).read_text()
            self.assertIn("browser-frame.js", text)
            self.assertNotRegex(text, r'<script(?![^>]*\bsrc=)[^>]*>')
            self.assertNotIn("unsafe-eval", text.replace("wasm-unsafe-eval", ""))
        self.assertIn("connect-src 'none'", self.manifest["content_security_policy"]["extension_pages"])

    def test_vendored_bytes_and_notices_survive_packaging(self):
        original = ROOT / "app/src/main/assets/viewer/lib"
        for source in original.rglob("*"):
            if source.is_file() and source.suffix != ".html":
                self.assertEqual(source.read_bytes(), (self.output / "viewer/lib" / source.relative_to(original)).read_bytes(), source.name)
        self.assertEqual((ROOT / "LICENSE").read_bytes(), (self.output / "LICENSE").read_bytes())
        self.assertIn("Arjun", (self.output / "THIRD_PARTY_NOTICES.md").read_text())

    def test_private_pdf_adapter_keeps_a_real_worker_and_bounded_asset_allowlist(self):
        main = (self.output / "viewer/browser-pdf-main.js").read_text()
        self.assertIn("new Worker(window.binderPdfWorkerUrl", main)
        self.assertIn("opts.useWorkerFetch = false", main)
        self.assertNotIn('import * as pdfjsLib', main)
        assets = (self.output / "viewer/browser-pdf-assets.js").read_text()
        self.assertIn('Object.hasOwn(assets, key)', assets)
        self.assertIn('cmaps/UniGB-UCS2-H.bcmap', assets)
        self.assertIn('wasm/openjpeg.wasm', assets)

    def test_archive_has_no_private_files_and_is_reproducible(self):
        first = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        builder.build(self.output)
        self.assertEqual(first, hashlib.sha256(self.archive.read_bytes()).hexdigest())
        with zipfile.ZipFile(self.archive) as package:
            self.assertIn("manifest.json", package.namelist())
            for name in package.namelist():
                self.assertFalse(name.startswith("/"))
                self.assertNotIn("..", Path(name).parts)
                self.assertFalse(re.search(r"(?:^|/)(?:\.git|signing\.properties)(?:/|$)|\.(?:jks|p12)$", name))


if __name__ == "__main__":
    unittest.main()
