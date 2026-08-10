import hashlib
import tempfile
import unittest
from pathlib import Path
import zipfile

from host.codex_oled_installer import (
    CHECKSUM_NAME,
    PACKAGE_NAME,
    parse_checksum,
    self_test,
    safe_extract,
    select_release_assets,
    sha256_file,
)


class InstallerTests(unittest.TestCase):
    def test_selects_named_assets(self):
        release = {"assets": [
            {"name": PACKAGE_NAME, "browser_download_url": "https://example/package"},
            {"name": CHECKSUM_NAME, "browser_download_url": "https://example/checksum"},
        ]}
        self.assertEqual(
            select_release_assets(release),
            ("https://example/package", "https://example/checksum"),
        )

    def test_requires_both_assets(self):
        with self.assertRaises(RuntimeError):
            select_release_assets({"assets": []})

    def test_parses_and_verifies_sha256(self):
        payload = b"codex oled"
        expected = hashlib.sha256(payload).hexdigest()
        self.assertEqual(parse_checksum(f"{expected}  package.zip\n".encode()), expected)
        with tempfile.TemporaryDirectory() as temp_name:
            path = Path(temp_name) / "payload"
            path.write_bytes(payload)
            self.assertEqual(sha256_file(path), expected)

    def test_rejects_invalid_checksum(self):
        with self.assertRaises(RuntimeError):
            parse_checksum(b"not-a-checksum")

    def test_rejects_zip_path_traversal(self):
        with tempfile.TemporaryDirectory() as temp_name:
            root = Path(temp_name)
            archive = root / "unsafe.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("../escape.txt", "bad")
            with self.assertRaises(RuntimeError):
                safe_extract(archive, root / "out")

    def test_bundled_self_test(self):
        self_test()


if __name__ == "__main__":
    unittest.main()
