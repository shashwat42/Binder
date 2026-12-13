#!/usr/bin/env python3
"""Build and verify a release APK using a private signing file outside the checkout.

This script does not create tags, push code, upload files, or publish a release.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent.parent
FIELDS = {"BINDER_KEYSTORE_PATH", "BINDER_KEYSTORE_TYPE", "BINDER_STORE_PASSWORD", "BINDER_KEY_PASSWORD"}


def load_config(path):
    path = path.expanduser().resolve()
    if path.is_relative_to(ROOT):
        raise SystemExit("Keep the private signing file outside the repository.")
    if os.name == "posix" and path.stat().st_mode & 0o077:
        raise SystemExit("The signing file must be owner-only: chmod 600 <signing.properties>.")
    values = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "!")):
            continue
        name, separator, value = line.partition("=")
        if not separator or name not in FIELDS or not value or name in values:
            raise SystemExit("Signing file has an invalid, empty, or duplicate property.")
        values[name] = value
    if values.keys() != FIELDS:
        raise SystemExit("Signing file must contain the four documented BINDER signing properties.")
    key = Path(values["BINDER_KEYSTORE_PATH"]).expanduser()
    if not key.is_absolute():
        key = path.parent / key
    key = key.resolve()
    if key.is_relative_to(ROOT) or not key.is_file():
        raise SystemExit("Signing key must exist outside the repository.")
    if os.name == "posix" and key.stat().st_mode & 0o077:
        raise SystemExit("The keystore must be owner-only: chmod 600 <keystore>.")
    values["BINDER_KEYSTORE_PATH"] = str(key)
    return values


def android_tool(name):
    executable = shutil.which(name)
    if executable:
        return executable
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not sdk and (ROOT / "local.properties").is_file():
        match = re.search(r"^sdk\.dir=(.+)$", (ROOT / "local.properties").read_text(), re.MULTILINE)
        if match:
            sdk = match[1].replace("\\:", ":").replace("\\\\", "\\")
    if sdk:
        candidates = list((Path(sdk) / "build-tools").glob("*/" + name))
        candidates.sort(key=lambda p: (bool(re.fullmatch(r"\d+\.\d+\.\d+", p.parent.name)),
                                       tuple(map(int, re.findall(r"\d+", p.parent.name)))), reverse=True)
        if candidates:
            return str(candidates[0])
    raise SystemExit(f"Install Android SDK build-tools and configure ANDROID_HOME or sdk.dir; missing {name}.")


def private_permissions_only(permission_dump, manifest_dump):
    """Allow only AndroidX's existing self-granted signature permission, never user permissions."""
    internal = "io.github.shashwat42.binder.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"
    requested = set()
    for line in permission_dump.splitlines():
        if line.startswith("uses-permission"):
            match = re.match(r"uses-permission[^:]*: name='([^']+)'", line)
            if not match:
                return False
            requested.add(match[1])
    if requested - {internal}:
        return False
    if not requested:
        return True
    declaration = None
    for line in manifest_dump.splitlines() + ["E: end"]:
        if "E: " in line:
            if declaration is not None:
                body = "\n".join(declaration)
                name = re.search(r':name\([^)]*\)="([^\"]+)"', body)
                level = re.search(r":protectionLevel\([^)]*\)=(0x[0-9a-fA-F]+)", body)
                if name and name[1] == internal and level and int(level[1], 16) == 2:
                    return True
            declaration = [] if "E: permission (" in line else None
        elif declaration is not None:
            declaration.append(line)
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("signing_file", type=Path)
    parser.add_argument("--check", action="store_true", help="Validate the key without building or publishing")
    parser.add_argument("--unsigned-apk", type=Path, help="Sign an unsigned release APK from the verified CI source instead of building locally")
    parser.add_argument("--expected-sha256", help="Required SHA-256 of the downloaded CI APK when using --unsigned-apk")
    args = parser.parse_args()
    values = load_config(args.signing_file)
    env = os.environ.copy()
    env.update({"ORG_GRADLE_PROJECT_" + name: value for name, value in values.items()})
    password_env = "ORG_GRADLE_PROJECT_BINDER_STORE_PASSWORD"
    command = ["keytool", "-J-Duser.language=en", "-list", "-v", "-keystore", values["BINDER_KEYSTORE_PATH"],
               "-storetype", values["BINDER_KEYSTORE_TYPE"], "-alias", "binder", "-storepass:env", password_env]
    checked = subprocess.run(command, env=env, capture_output=True, text=True)
    fingerprint = re.search(r"SHA256:\s*([A-Fa-f0-9:]+)", checked.stdout)
    if checked.returncode or "PrivateKeyEntry" not in checked.stdout or not fingerprint:
        raise SystemExit("Cannot open alias binder as a private key with the supplied signing configuration.")
    print("Signing key verified; alias: binder.")
    print("Public certificate SHA-256:", fingerprint[1])
    if args.check:
        return
    signer = android_tool("apksigner")
    aapt = android_tool("aapt2")
    build = (ROOT / "app/build.gradle.kts").read_text()
    version = re.search(r'versionName\s*=\s*"([^"]+)"', build)[1]
    code = re.search(r"versionCode\s*=\s*(\d+)", build)[1]
    apk = ROOT / "app/build/outputs/binder/release" / f"Binder-{version}.apk"
    if args.unsigned_apk:
        source = args.unsigned_apk.expanduser().resolve()
        if not source.is_file() or not args.expected_sha256 or not re.fullmatch(r"[a-fA-F0-9]{64}", args.expected_sha256):
            raise SystemExit("Supply a CI unsigned APK and its verified --expected-sha256 digest.")
        if hashlib.sha256(source.read_bytes()).hexdigest() != args.expected_sha256.lower():
            raise SystemExit("Unsigned APK checksum does not match the downloaded CI artifact.")
        incoming = subprocess.run([aapt, "dump", "badging", str(source)], capture_output=True, text=True, check=True)
        identity = re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'", incoming.stdout)
        permissions = subprocess.run([aapt, "dump", "permissions", str(source)], capture_output=True, text=True, check=True)
        manifest = subprocess.run([aapt, "dump", "xmltree", str(source), "--file", "AndroidManifest.xml"], capture_output=True, text=True, check=True)
        if not identity or identity.groups() != ("io.github.shashwat42.binder", code, version) or "application-debuggable" in incoming.stdout or not private_permissions_only(permissions.stdout, manifest.stdout):
            raise SystemExit("CI APK has unexpected identity, debug status or permissions; refusing to sign it.")
        if subprocess.run([signer, "verify", str(source)], capture_output=True).returncode == 0:
            raise SystemExit("The CI input is already signed; expected an unsigned release APK.")
        apk.parent.mkdir(parents=True, exist_ok=True)
        aligned = apk.parent / ".binder-aligned.apk"
        try:
            subprocess.run([android_tool("zipalign"), "-P", "16", "-f", "4", str(source), str(aligned)], check=True)
            subprocess.run([signer, "sign", "--ks", values["BINDER_KEYSTORE_PATH"], "--ks-type", values["BINDER_KEYSTORE_TYPE"],
                            "--ks-key-alias", "binder", "--ks-pass", "env:" + password_env,
                            "--key-pass", "env:ORG_GRADLE_PROJECT_BINDER_KEY_PASSWORD", "--out", str(apk), str(aligned)],
                           env=env, check=True)
        finally:
            aligned.unlink(missing_ok=True)
    else:
        subprocess.run([str(ROOT / "gradlew"), "--no-daemon", "clean", ":app:binderReleaseApk"],
                       cwd=ROOT, env=env, check=True)
    if not apk.is_file():
        raise SystemExit("Expected signed APK is missing; do not distribute an unsigned APK.")
    result = subprocess.run([signer, "verify", "--verbose", "--print-certs", str(apk)],
                            capture_output=True, text=True)
    signed = re.search(r"Signer #1 certificate SHA-256 digest:\s*([A-Fa-f0-9]+)", result.stdout)
    if result.returncode or not signed or signed[1].lower() != fingerprint[1].replace(":", "").lower():
        raise SystemExit("APK signature verification failed or the signer does not match the release key.")
    badging = subprocess.run([aapt, "dump", "badging", str(apk)], capture_output=True, text=True, check=True)
    package = re.search(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'", badging.stdout)
    if not package or package.groups() != ("io.github.shashwat42.binder", code, version):
        raise SystemExit("APK package or version does not match Binder's release configuration.")
    checksum = hashlib.sha256(apk.read_bytes()).hexdigest()
    sums = apk.parent / "SHA256SUMS"
    sums.write_text(f"{checksum}  {apk.name}\n")
    print("Signed APK and release identity verified:", apk)
    print("Checksum file:", sums)
    print("No files uploaded and no release published.")


if __name__ == "__main__":
    main()
