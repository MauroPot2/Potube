import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from potube import updater


class UpdaterTests(unittest.TestCase):
    def test_version_order(self):
        self.assertGreater(updater.version_key("2026.11.10"), updater.version_key("2026.09.30"))

    def test_checksum_exact_name(self):
        digest = "a" * 64
        self.assertEqual(updater.expected_hash(f"{digest}  yt-dlp.exe\n".encode(), "yt-dlp.exe"), digest)
        with self.assertRaises(RuntimeError):
            updater.expected_hash(f"{digest}  other.exe\n".encode(), "yt-dlp.exe")

    def test_error_classification(self):
        self.assertTrue(updater.update_suggested("ERROR: signature extraction failed"))
        self.assertFalse(updater.update_suggested("HTTP Error 429"))
        self.assertFalse(updater.update_suggested("private video"))
        self.assertFalse(updater.update_suggested("sign in to confirm"))

    def test_bad_checksum_does_not_replace(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "yt-dlp.exe"
            target.write_bytes(b"old")
            with patch.object(updater, "managed_path", return_value=target), patch.object(updater, "read_version", return_value="2026.01.01"), patch.object(updater, "asset_name", return_value="yt-dlp.exe"), patch.object(updater, "fetch", side_effect=[b"a"*64+b"  yt-dlp.exe", b"bad"]):
                with self.assertRaises(RuntimeError):
                    updater.install_update("2026.02.01", lambda _: None)
            self.assertEqual(target.read_bytes(), b"old")

    def test_verified_install_and_rollback(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "yt-dlp.exe"
            target.write_bytes(b"old")
            data = b"new"
            manifest = (hashlib.sha256(data).hexdigest()+"  yt-dlp.exe").encode()
            with patch.object(updater, "managed_path", return_value=target), patch.object(updater, "read_version", side_effect=["2026.01.01", "2026.02.01", "2026.01.01"]), patch.object(updater, "asset_name", return_value="yt-dlp.exe"), patch.object(updater, "fetch", side_effect=[manifest, data]):
                self.assertTrue(updater.install_update("2026.02.01", lambda _: None))
                self.assertEqual(target.read_bytes(), data)
                self.assertTrue(updater.rollback())
            self.assertEqual(target.read_bytes(), b"old")

    def test_progress_keeps_verified_install(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "yt-dlp.exe"
            payload = b"new"
            manifest = (hashlib.sha256(payload).hexdigest() + "  yt-dlp.exe").encode()
            progress = []
            def fake_fetch(url, limit, on_progress=None):
                if on_progress:
                    on_progress(100)
                return manifest if url.endswith("SHA2-256SUMS") else payload
            with patch.object(updater, "managed_path", return_value=target), patch.object(updater, "read_version", side_effect=[None, "2026.02.01"]), patch.object(updater, "asset_name", return_value="yt-dlp.exe"), patch.object(updater, "fetch", side_effect=fake_fetch):
                self.assertTrue(updater.install_update("2026.02.01", lambda _: None, progress.append))
            self.assertEqual(progress, [100])
            self.assertEqual(target.read_bytes(), payload)
