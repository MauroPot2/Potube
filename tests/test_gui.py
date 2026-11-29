import unittest
from potube.gui import valid_url

class GuiTests(unittest.TestCase):
    def test_valid_youtube(self):
        self.assertTrue(valid_url("https://youtu.be/example"))
        self.assertTrue(valid_url("https://www.youtube.com/watch?v=example"))

    def test_reject_other_inputs(self):
        for value in ("", "--help", "https://youtube.com.example.org", "file:///tmp/test", "https://youtube.com@evil.example"):
            self.assertFalse(valid_url(value))
