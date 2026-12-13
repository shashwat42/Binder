"""Release signing must reject added permissions and weaker internal protection."""
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[2]
allowed = runpy.run_path(str(ROOT / "scripts/build-signed-release.py"))["private_permissions_only"]
INTERNAL = "io.github.shashwat42.binder.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"
REQUEST = f"uses-permission: name='{INTERNAL}'"
DECLARATION = f'''E: permission (line=1)
  A: android:name(0x01010003)="{INTERNAL}"
  A: android:protectionLevel(0x01010009)=0x00000002
E: application (line=2)
'''


class SigningGuardTests(unittest.TestCase):
    def test_existing_signature_permission_and_empty_permissions_are_allowed(self):
        self.assertTrue(allowed(REQUEST, DECLARATION))
        self.assertTrue(allowed("package: io.github.shashwat42.binder", ""))

    def test_network_storage_and_other_permissions_are_rejected(self):
        for name in ("android.permission.INTERNET", "android.permission.READ_EXTERNAL_STORAGE", "other.app.PERMISSION"):
            with self.subTest(permission=name):
                self.assertFalse(allowed(REQUEST + f"\nuses-permission: name='{name}'", DECLARATION))

    def test_internal_permission_needs_its_own_signature_declaration(self):
        self.assertFalse(allowed(REQUEST, ""))
        self.assertFalse(allowed(REQUEST, DECLARATION.replace("0x00000002", "0x00000000")))
        self.assertFalse(allowed(REQUEST, DECLARATION.replace(INTERNAL, "other.app.PERMISSION")))
        self.assertFalse(allowed("uses-permission: unreadable", DECLARATION))


if __name__ == "__main__":
    unittest.main()
