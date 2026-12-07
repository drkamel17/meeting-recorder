"""ZoomAutomation._find_ffmpeg candidate chain (no window automation)."""

from subprocess import TimeoutExpired
import unittest
from unittest import mock

from src.automation import ZoomAutomation


class TestFindFfmpeg(unittest.TestCase):
    def test_returns_a_usable_path_on_this_machine(self):
        # ffmpeg is on the development machine's PATH; the search must find it.
        path = ZoomAutomation._find_ffmpeg()
        self.assertIsInstance(path, str)
        self.assertTrue(path)

    def test_returns_none_when_every_candidate_fails(self):
        with (
            mock.patch("shutil.which", return_value=None),
            mock.patch("os.path.exists", return_value=False),
            mock.patch("subprocess.run", side_effect=OSError("ffmpeg unavailable")),
        ):
            self.assertIsNone(ZoomAutomation._find_ffmpeg())

    def test_returns_none_when_probe_times_out(self):
        with (
            mock.patch("shutil.which", return_value="ffmpeg"),
            mock.patch(
                "subprocess.run",
                side_effect=TimeoutExpired(10, "ffmpeg -version"),
            ),
        ):
            self.assertIsNone(ZoomAutomation._find_ffmpeg())
