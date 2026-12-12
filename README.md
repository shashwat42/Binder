# Binder

![Binder icon](docs/branding/binder-icon.png)

**Your files, together—across devices.**

Binder is an independent, open-source document viewer maintained by
[shashwat42](https://github.com/shashwat42), built on
[Gander](https://github.com/mokshablr/gander) by Arjun Maniyani and contributors.

Building on Gander's lightweight, offline viewing experience, Binder aims to bring
familiar document access to Android and browsers, with optional Google Drive integration
for moving files between devices.

## A shared foundation, a new direction

Binder branches from Gander's account-free foundation to explore optional connected
features and cross-platform access.

The goal is to let users view documents locally without signing in, while offering
the choice to connect their own Google Drive account when they want to upload,
retrieve, or access files on another device.

This direction gives Binder an independent roadmap while retaining its roots in Gander,
preserving attribution, and sharing reusable improvements upstream where practical.

## Project goals

### View documents across Android and browsers

Build a consistent viewing experience across the Android app and a browser extension,
sharing rendering components wherever practical. The planned browser experience would
let users select or drag in local documents, including Word and Excel files, and view
them directly in the browser with processing performed locally.

### Make cross-device access optional and straightforward

Introduce an optional Google Drive connection so users can:

- Upload a local file from Binder to their own Drive.
- Open or download selected Drive files on another device.
- Keep downloaded copies available for offline viewing.
- See transfer progress and confirm replacements before overwriting files.

Start with explicit upload and download actions. Automatic synchronization is a later
consideration, requiring conflict handling, retries, and clear control over local and
remote copies.

### Keep local viewing independent of cloud services

Local viewing should remain usable without an account or an internet connection.
Cloud access should be an optional feature users deliberately enable, with narrowly
scoped access to selected files wherever possible and clear explanations of when
files leave the device.

### Preserve a lightweight, reliable application

Reuse existing components, avoid unnecessary dependencies, improve accessibility and
usability, and test rendering compatibility across supported formats and platforms.

## Current status and roadmap

| Area | Status |
| --- | --- |
| Android document viewer | Implemented, based on Gander's existing viewers |
| Independent Binder branding and application identity | Implemented |
| Binder 1.0.0 | Release preparation |
| Browser extension | Planned |
| Optional Google Drive upload/download | Planned |
| Automatic cross-device synchronization | Future consideration |
| Document editing and live collaboration | Outside the initial scope |

Planned features are project goals, not current capabilities. Their implementation
requires separate design, testing, and review.

Binder 1.0.0 is prepared as the first independent release (Android version code 48).
Historical Gander release notes are retained separately below Binder's notes in the changelog.
There is no Binder Google Play listing configured. See the repository's Releases page for
published APKs; preparing this source does not publish a release.

## What the Android app opens

- PDF; Word (`.docx`, `.doc`, `.docm`, `.dotx`); OpenDocument and Rich Text.
- Excel and OpenDocument spreadsheets, CSV, and PowerPoint OOXML presentations.
- EPUB books without DRM, Markdown, saved HTML, text and code.
- Images, local audio and video, ZIP archives, STL models, and text DXF drawings.

See the in-app File types page for the complete list. Legacy binary `.ppt`, binary
DXF, and DRM-protected books remain unsupported. Format fidelity and codec support vary.
The current application focuses on viewing; editing would require additional development.

## Android compatibility and privacy

Android 8.0 (API 26) or later. Some renderers require a recent Android System WebView:
PDF 125, Markdown 93, and Word 80. The inherited isolated PDF fallback is available on
supported Android/WebView combinations; see [architecture](docs/ARCHITECTURE.md).

Files are opened through the system picker, folder grants, Open with, or Share.
The current Android build declares no INTERNET or broad storage permission and has no
accounts, ads, or analytics. Bundled document viewers run inside a restricted WebView.
[Privacy policy](docs/privacy.html).

Direct Google Drive integration would require internet access and updated permissions,
documentation, and privacy disclosures before it ships. Local viewing should remain
available without connecting an account.

Application ID: `io.github.shashwat42.binder` (debug: `io.github.shashwat42.binder.debug`).
Binder and Gander install separately; their app data and folder grants are independent.

## Build

Use JDK 21 and Android SDK platform 36 with the repository's Gradle wrapper.

```sh
./gradlew assembleDebug
./gradlew binderDebugApk
./gradlew binderReleaseApk
```

The named copies are written to `app/build/outputs/binder/debug/` and
`app/build/outputs/binder/release/`. Release output is labelled `-unsigned` without a key.
Debug APKs use Android's debug signing and must not be distributed as production releases.

For signed release builds, keep the keystore and private signing properties outside
this repository and run:

```sh
python3 scripts/build-signed-release.py ../Keys/Binder/signing.properties
```

The helper validates the keystore and passes signing properties through the build process's
environment, without placing passwords on the command line or copying keys into the repo.
No signing credentials are included. The standard Gradle tasks still build unsigned APKs
when no key is configured. See [the release guide](docs/RELEASING.md) for setup,
verification, first-release steps, and the files to back up.

## Development and checks

Branches: `main` for stable releases, `development` for integration,
`feature/*` for features, and `fix/*` for fixes.

```sh
./gradlew testDebugUnitTest ktlintCheck lintDebug
pytest tests/viewer
./gradlew connectedDebugAndroidTest
```

See [contributing](CONTRIBUTING.md) for test prerequisites, fixture rules, and format additions.
GitHub Actions checks pull requests and pushes to `main` and `development`, uploads a debug
APK, and builds an unsigned release when no key is present. Device tests run nightly,
on `v*` tags, and manually. Signing and GitHub Release publishing are manual for now.

## Branding and provenance

The logo keeps the original Gander goose, adapted inside a spiral binder.
The blue-and-white launcher, themed and notification icons, wordmark, and store icon are
built by `scripts/make-brand-assets.py` from the approved PNG using Pillow, PyGObject/librsvg, and pycairo.
[Brand assets](docs/branding/README.md). Historical Gander screenshots, promo material, and
fixture content are retained as upstream reference material, not represented as new Binder captures.

## License and attribution

[MIT](LICENSE), original copyright © 2026 Arjun Maniyani. Binder is independently maintained
by shashwat42. Credit to Gander and its contributors is retained in the app's About screen
and bundled licence page. Third-party libraries retain their own licenses; see
[vendored libraries](docs/VENDORED.md) and `app/src/main/assets/licences.md`.
