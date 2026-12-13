# Binder for Firefox

## Approved scope

Firefox is the first browser target. The first milestone is a local, read-only document
workspace with Binder's dark-grey appearance. Google Drive is a later phase, not part
of this build. No account, remote rendering, content scripts or host access is needed.

## Existing codebase analysis

Binder has one Kotlin Android module (SDK 26–36), AndroidX/Material UI, Media3 for media,
SAF document access, and bundled HTML/JavaScript document viewers. MainActivity owns
recent files/folders; ViewerActivity owns navigation, toolbar and document state.
Settings/Positions persist native preferences and reading positions. The viewers use
plain JavaScript, CSS and a validated MessageChannel command protocol, not a UI framework.
See [Android architecture](ARCHITECTURE.md) and [library provenance](VENDORED.md).

The portable renderers include pdf.js, docx-preview, SheetJS, PPTXjs, Markdown/DOMPurify,
plain text, EPUB and the existing prose readers. Image tiling, Media3, archive providers,
SAF grants and isolated Android PDFium rendering are platform-specific. They cannot be
copied into an extension as native Android components.

Viewers currently read `/doc/file`, optionally through byte ranges, and some resolve
pictures from `/beside`. They use Android message commands for search, page navigation
and document night mode. The browser needs a file adapter and desktop controls for those
boundaries. Android's no-permission manifest, DocumentServer request interception,
WebView sanitization and isolated PDF fallback remain untouched.

## Architecture and fork configuration

Keep this feature in the Binder repository, on `feature/browser-extension`, based on
merged `main`. `origin` is Binder; no `upstream` remote is configured. The existing MIT,
Gander attribution and third-party notices must ship with the extension.

- `extension/`: Firefox manifest, action handler, desktop workspace and file bridge.
- `scripts/build-extension.py`: packages the existing viewers with reproducible inputs and browser
  adapter under ignored `dist/firefox/`, plus an installable development ZIP.
- `tests/extension/`: packaging, file-boundary, browser workflow and security checks.
- `docs/BROWSER_EXTENSION.md`: installation, platform limitations and release notes.

The desktop shell owns selected File objects and session-only state. A fresh sandboxed
frame receives only the active File through a checked MessageChannel. It has no extension
API access. Reopening/switching a file replaces that frame and closes its channel.
The adapter supplies document bytes and paged text to the unchanged rendering code.
Build-only transformations externalize inline scripts to meet extension CSP; source
Android HTML/JavaScript and vendored library hashes stay intact.

Packaged scripts and libraries load locally; network resource requests are forbidden.
The shell validates renderer messages before changing its UI. No document text is
inserted as shell HTML. Local files are never sent to a background service or persisted.
Firefox 154+ is the initial target because it supports manifest sandbox pages; other
browsers and older Firefox versions require separate validation.

## Rebranding and configuration checklist

Use Binder's approved PNG, dark-grey UI, developer name shashwat42, existing attribution
and license texts. Android keeps `io.github.shashwat42.binder` and its signing settings.
The extension has a separate Firefox add-on ID and independent version, initially 1.0.0.
Do not expose Android package names, signing credentials or platform-only instructions
as browser controls. Unsupported native formats must have an honest explanation.

## Prioritized roadmap and implementation plan

| Priority | Deliverable | Approach and affected components | Complexity / risks / validation |
| --- | --- | --- | --- |
| 1 | Local document workspace | `extension/` shell: picker/drop, file list, close/reopen, save original, keyboard controls | Moderate; stale-file races, memory and accessible focus; browser workflow tests |
| 1 | Shared document viewing | Build copies existing PDF/Office/text/Markdown/EPUB/prose renderers; browser bridge replaces Android byte access | High; worker/CSP compatibility and large/untrusted files; real Firefox tests with existing fixtures |
| 1 | Document controls | Existing channel for search, pages and document night mode; browser zoom and session state | Moderate; format-specific capabilities and malformed messages; interaction tests |
| 1 | Packaging and offline boundary | Manifest V3, sandboxed viewers, packaged assets/notices; no permissions or external URLs | High; opaque-origin workers and active documents; installed-extension/network tests |
| 2 | Reading position and recents | Design explicit local-storage consent and retention before persistence | Moderate; document metadata privacy and invalidated handles; separate approval |
| 2 | Desktop format parity | Assess images, media, archives, STL and DXF using portable/browser equivalents | High; codecs, archive limits and large files; separate format-by-format approval |
| 3 | Optional Google Drive | OAuth and explicit selected-file upload/download, separate from offline core | High; scopes, conflict handling and privacy disclosures; design/approval before implementation |
| 3 | Chromium distribution | Browser manifest/API compatibility and packaging variant | Moderate; sandbox and CSP differences; real target-browser checks |

No document editing, automatic synchronization or live collaboration is included.

## Testing and release strategy

Test extension packaging and CSP, malicious messages/documents, unsupported files,
size bounds, file switching, document controls and cancelled picks. Use existing invented
fixtures for PDF, DOCX/XLSX, slides, Markdown, text and EPUB; check large documents,
malformed inputs, offline behavior, memory cleanup and missing-resource errors. Verify
in Firefox as an installed temporary add-on, not only on an HTTP development page.
Keep the existing Android/viewer suites; add extension checks without weakening them.

Development packaging is local and unsigned. Firefox temporary installation is for
review; public or permanent distribution needs Mozilla signing and store review.
Use independent semantic extension versions and a reproducible package; publication,
commits and pushes require the user's authorization. Android keys are never used to
sign the extension. Before release, validate supported Firefox versions, permissions,
privacy text, keyboard/screen-reader behavior and artifact contents.

## Upstream synchronization and technical risks

Generate copies from shared Android viewer sources rather than maintaining a second
hand-edited renderer tree. Review upstream diffs, preserve dependency licenses/hashes,
and run both platform suites when shared code changes. Keep browser-specific fixes in
adapters/build transforms wherever possible.

Main risks are opaque-origin module/worker loading, mobile assumptions in layout,
Office rendering fidelity, malformed archive expansion and main-thread memory pressure.
The first version limits input size, keeps documents isolated, replaces frames on file
switch, and exposes failures rather than silently uploading or changing renderers.
Sandboxing limits privileges; it does not impose a hard memory/CPU quota. Browser
rendering/printing, fonts, codecs and file access differ from Android; the inherited
PDFium fallback and Android SAF/folder grants are not available.

## Version 1.0.0 and local installation

The implementation has a session file list, picker/drop target, search, page navigation,
document night mode, zoom, close/switch and Save original. Unsupported files do not
replace the current preview. Limits: 64 MB per file, 20 session files, a 4 MB ZIP directory,
10,000 entries, 64 MB per declared expanded entry and 256 MB declared total expansion.
ZIP64 and multi-volume archives are refused. These metadata checks cannot guarantee
CPU/heap limits for dishonest or computationally expensive content.

Build with Python 3 and Pillow:

```sh
python3 scripts/build-extension.py
```

Load `dist/firefox/manifest.json` through **Load Temporary Add-on** at Firefox's
`about:debugging#/runtime/this-firefox`. Click Binder in the extensions menu for its
full-tab workspace. The unsigned ZIP is `dist/binder-firefox-1.0.0.zip`. Reload the add-on
from about:debugging after rebuilding. Temporary installation ends on browser restart;
permanent/public installation requires Mozilla signing.

Every copied viewer HTML page is listed in the manifest sandbox, without same-origin,
form-navigation, popup or top-navigation privileges. The active File travels through a
one-time transferred port, not through URLs, a background service, persistent storage
or a public server. External links are disabled. The password adapter dispatches only
the existing local PDF submit callback; actual form navigation remains forbidden.

Firefox blocks private module imports from an opaque sandbox. The PDF adapter wraps
the library's existing global API in a packaged classic script, removing terminal module
exports and replacing its Node-only import metadata reference. It uses an async closure,
never string evaluation. Original vendored files remain byte-for-byte unchanged in the
repository and package. Build checks fail if known module boundaries change. The real
PDF worker runs from a Blob created inside the renderer. A private binary factory supplies
packaged CMaps and WASM bytes without cross-origin fetches or public web-accessible
resources. Tests check Chinese text and decoded image pixels, not only a loading card.

Both layers use restrictive CSP. The renderer allows packaged scripts and local data/blob
resources needed for rendering, with no external network or code sources. The extension
requests no host permissions, content scripts, public web-accessible resources, storage
permissions, analytics or account APIs. Filenames and notices use shell text nodes.
Renderer replies are accepted only over a private port, with type, length and numeric
bounds. Android sources, permissions, document APIs and signing remain unchanged.

Run checks in an isolated Python environment:

```sh
python3 -m pip install -r tests/extension/requirements.txt
node tests/extension/test-files.mjs
python3 -m unittest discover -s tests/extension -v
```

Firefox tests temporarily install the generated add-on in a fresh headless profile.
They need Firefox 154+ and geckodriver; Selenium provisions the driver when needed.
Set `FIREFOX_BINARY` or `GECKODRIVER` to existing executables. `FIREFOX_VERSION=162.0`
requests the CI browser version through Selenium's browser manager. Automation uses its
explicit system-access flag solely to navigate the isolated add-on pages; this is not
an extension permission or a change to the user's browser profile. Previews are written
to ignored `dist/review/`. The Build PR workflow includes an extension job and unsigned
package artifact, without signing or publication.

Remaining limitations: font/layout fidelity varies by browser; zoom initially uses CSS
zoom. Native Android image/media/archive features have not been ported. External images
beside a Markdown/document file are unavailable unless embedded. Text supports UTF-8 and
BOM-marked UTF-16; Android's legacy encoding guesser is not ported. Preview and Save
original do not edit file bytes. Persistent recents, reading positions, printing and a
full accessibility review remain future work before public release. Firefox 154 is the
declared lower bound from sandbox compatibility; current installed tests exercise 162.

References: [sandbox compatibility](https://github.com/mdn/browser-compat-data/blob/main/webextensions/manifest/sandbox.json),
[extension CSP](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Content_Security_Policy),
[temporary installation](https://extensionworkshop.com/documentation/develop/temporary-installation-in-firefox/).

Package reproducibility assumes the same Python/Pillow/zlib toolchain; PNG compression
bytes can differ across operating systems even when decoded icon pixels are identical.
Published extension artifacts come from the verified CI build and have explicit checksums.
