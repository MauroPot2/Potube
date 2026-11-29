import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from potube.downloader import download_audio_from_url


class DesktopDownloadTests(unittest.TestCase):
    def test_callback_receives_output_and_success(self):
        messages = []
        with tempfile.TemporaryDirectory() as folder:
            with patch("potube.downloader.shutil.which", return_value=sys.executable), patch(
                "potube.downloader.build_command",
                return_value=[sys.executable, "-c", "print('sample progress')"],
            ):
                result = download_audio_from_url("https://youtu.be/test", output_folder=folder, on_output=messages.append)
        self.assertEqual(result, 0)
        self.assertIn("sample progress", messages)

    def test_cancellation_before_start(self):
        self.assertEqual(download_audio_from_url("https://youtu.be/test", cancelled=lambda: True), 130)

    def test_cancel_silent_child(self):
        import time
        start = time.monotonic()
        with tempfile.TemporaryDirectory() as folder:
            with patch("potube.downloader.shutil.which", return_value=sys.executable), patch(
                "potube.downloader.build_command",
                return_value=[sys.executable, "-c", "import time; time.sleep(30)"],
            ):
                result = download_audio_from_url("https://youtu.be/test", output_folder=folder,
                    on_output=lambda line: None, cancelled=lambda: time.monotonic() - start > 0.5)
        self.assertEqual(result, 130)
        self.assertLess(time.monotonic() - start, 15)
