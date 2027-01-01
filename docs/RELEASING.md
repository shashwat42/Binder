# Releasing Binder

Binder's first independent release is **1.0.0**, Android version code **48**.
The visible version restarts independently of Gander; internal codes stay above
inherited code 47 and increase for every future release. Use MAJOR.MINOR.PATCH.

This guide is manual. The signing helper builds and verifies locally; it does not
commit, push, tag, upload, or publish anything. CI still produces unsigned release
builds when no private signing configuration is supplied.

## 1. Keep the signing identity safe

The initial key was generated outside the repository in the sibling directory:

```text
../Keys/Binder/binder-release.p12
../Keys/Binder/signing.properties
../Keys/Binder/binder-release-certificate.pem
```

The keystore is PKCS12, alias `binder`, RSA 3072, with 10,000 days of validity.
The owner is `shashwat42`. The key and signing properties have owner-only permissions.
The properties file contains a randomly generated password and these four fields:

```text
BINDER_KEYSTORE_PATH
BINDER_KEYSTORE_TYPE
BINDER_STORE_PASSWORD
BINDER_KEY_PASSWORD
```

Back up the keystore and password securely in an encrypted backup separate from this
computer. Keep the password available in your password manager. Do not upload the key
or properties file to the repository or attach them to a release. The certificate is
public and contains no private key. Android requires the signing identity for future
updates; see [Android's signing documentation](https://developer.android.com/studio/publish/app-signing).

Expected public signing certificate SHA-256:

```text
AE:C8:C0:CB:27:EF:D5:23:50:49:79:43:40:CF:78:3E:22:23:59:AA:38:85:C8:61:7B:D7:F3:AC:B6:DE:B2:F4
```

Validate the key without building:

```sh
python3 scripts/build-signed-release.py ../Keys/Binder/signing.properties --check
```

The helper passes passwords through process environment variables, not command arguments.
It never prints passwords or copies the key into the repository.

## 2. Review, commit, and merge the preparation

The combined Android/Firefox preparation is on `feature/browser-extension`. Review its diff, release date in
`CHANGELOG.md`, version numbers, store changelog `48.txt`, and signing configuration.
These changes and the approved logo exports must be reviewed, committed and merged
through a pull request before publishing. Check every listed file before staging.

From the repository root, after reviewing the diff:

```sh
git diff --check
git diff
git add -A
git commit -m "Prepare Binder 1.0.0"
git push -u origin feature/browser-extension
```

Open a pull request from `feature/browser-extension` to `main` on GitHub. Wait for the Android build, shared-viewer and installed-Firefox jobs to pass, then merge it. Build CI runs on PRs targeting `main`, including updates to an open PR; branch pushes do not start a second run.
No signing secrets need to be added to GitHub for this manual release process.

## 3. Configure the local build tools

Install JDK 21 and Android SDK platform 36 with Android SDK build-tools. Android Studio's
SDK Manager can install the SDK. Set `JAVA_HOME` to JDK 21, and set `ANDROID_HOME` to the SDK
or configure `sdk.dir` in the ignored `local.properties` file. Ensure `java` and `keytool`
on PATH come from the selected JDK. The helper also needs Python 3.9 or later.

Check that `java -version` reports 21. The machine used to prepare this guide currently
has Java 25 and no configured Android SDK, so a signed APK has not been built here.
The keystore itself has been opened and verified successfully.

## 4. Build the merged source and verify it

```sh
git switch main
git pull --ff-only origin main
git status --short
python3 scripts/build-signed-release.py ../Keys/Binder/signing.properties
```

Start from a clean working tree. The helper cleans old build outputs, builds the release,
verifies its signature using SDK `apksigner`, checks that its certificate matches the
private key's public certificate, and checks the APK package and version with `aapt2`.
It only reports success after all checks pass. It creates:

```text
app/build/outputs/binder/release/Binder-1.0.0.apk
app/build/outputs/binder/release/SHA256SUMS
```

Do not distribute `-debug.apk` or `-unsigned.apk` as the production release.
The signed APK must identify itself as `io.github.shashwat42.binder`, version `1.0.0`,
version code `48`, and use the public certificate fingerprint above.

Verify the checksum independently if desired:

```sh
cd app/build/outputs/binder/release
sha256sum -c SHA256SUMS
```

## 5. Test the signed APK

Install `Binder-1.0.0.apk` on your phone and test the release build, not just the previous
debug APK: branding, file picker and folders, supported file formats, large-file behavior,
sharing/printing, and errors. Release shrinking differs from debug builds.

The debug package ends in `.debug`, so the debug APK and production Binder can coexist.
Their app data and grants are separate. Gander also remains a separate application.
Future Binder releases should additionally be tested as upgrades over the previous
signed production APK, keeping app data intact.

## 6. Prepare the Firefox artifact and shared checksums

The Firefox manifest and About screen must both say `1.0.0`. Build with Python and
Pillow, then run the installed extension and package tests:

```sh
python3 scripts/build-extension.py
node tests/extension/test-files.mjs
python3 -m unittest discover -s tests/extension -v
```

The release attaches `binder-firefox-1.0.0-unsigned.zip`, a renamed copy of the verified
`dist/binder-firefox-1.0.0.zip`. Its bytes must match the tested CI package. It is explicitly
unsigned and uses **Load Temporary Add-on** in Firefox 154+. Do not describe it as a
permanently installable XPI or a Mozilla store release. Mozilla signing is deferred by
choice; this limitation must remain visible in the release notes.

For environments without the full local Android build toolchain, CI uploads
`binder-release-apk-unsigned`. Download it only from the successful run for the reviewed
release source. Verify the run's source/tree and logged SHA-256, then sign locally:

```sh
python3 scripts/build-signed-release.py ../Keys/Binder/signing.properties \
  --unsigned-apk /path/to/Binder-1.0.0-unsigned.apk \
  --expected-sha256 SHA256_FROM_THE_VERIFIED_CI_LOG
```

This path checks the unsigned input digest, release identity, non-debug status and no
user/platform permissions (only the existing self-granted signature permission) before alignment/signing. It never uploads the private key. It
needs SDK `aapt2`, `zipalign` and `apksigner`, but does not run Gradle. Both signing paths
verify the final APK certificate, package and version. Stage the signed APK, unsigned
Firefox ZIP and a `SHA256SUMS` covering both final filenames. Never attach signing files.

## 7. Tag the exact tested commit

Return to the repository root, confirm the clean `main` checkout still matches the commit
you built and tested, then create and push the tag yourself:

```sh
git status --short
git log -1 --oneline
git tag -a v1.0.0 -m "Binder 1.0.0"
git push origin v1.0.0
```

Do not reuse or move an existing tag. Pushing a `v*` tag triggers the repository's Device
tests workflow. Wait for both device jobs to pass before publishing. If a tag run fails,
resolve the problem before releasing; do not silently publish an APK from different source.

## 8. Publish the shared GitHub release

1. Open [Binder Releases](https://github.com/shashwat42/Binder/releases).
2. Choose **Draft a new release**.
3. Select the existing tag **v1.0.0**.
4. Set the title to **Binder 1.0.0**.
5. Write the release notes below, or adapt them after reviewing the final changes.
6. Attach **Binder-1.0.0.apk**, **binder-firefox-1.0.0-unsigned.zip** and the combined **SHA256SUMS**.
7. Mark it as the latest release and leave the pre-release option off for the stable release.
8. Save the draft, review the tag, notes and three assets, then click **Publish release** yourself.

These steps follow [GitHub's release instructions](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository).
Do not attach the keystore or signing properties. A GitHub Actions artifact ZIP is not the
production APK release asset; attach the signed `.apk` itself.

Release notes are maintained in [the 1.0.0 notes](releases/1.0.0.md). Both platform
artifacts belong to the same `v1.0.0` tag and verified source tree. If the reviewed PR
is merged with a merge commit, compare its tree with the tested source before tagging.
Never move or reuse an existing release tag. Device checks on the tag must pass before
publication, and release-download checksums must be verified afterward.

After publishing, download the release asset once and verify its checksum against the
locally generated file. Future releases reuse this key, increment the internal version
code, update the semantic version and changelogs, and repeat the verification steps.
