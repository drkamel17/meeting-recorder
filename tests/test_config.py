"""Import-time facts about src.config: paths, candidates, regexes, states."""

import re
import sys
import unittest

import src.config as config


class TestConfigPaths(unittest.TestCase):
    def test_development_mode_paths(self):
        # When running from source (non-frozen), everything is repo-relative.
        self.assertFalse(getattr(sys, "frozen", False))
        self.assertEqual(config.APP_DIR.name, "meeting-recorder")
        self.assertEqual(config.DATA_DIR, config.APP_DIR / "data")
        self.assertEqual(config.LOG_DIR, config.APP_DIR / "logs")
        self.assertEqual(config.DB_PATH.name, "zoom_auto_recorder.db")
        self.assertEqual(config.APP_SETTINGS_PATH.name, "settings.json")

    def test_kamelrec_candidates_unique(self):
        candidates = config.KAMELREC_EXE_CANDIDATES
        self.assertEqual(len(candidates), len(dict.fromkeys(candidates)))

    def test_zoom_candidates_unique(self):
        candidates = config.ZOOM_EXE_CANDIDATES
        self.assertEqual(len(candidates), len(dict.fromkeys(candidates)))

    def test_poll_intervals_are_positive(self):
        for name in (
            "POLL_INTERVAL_IDLE",
            "POLL_INTERVAL_ACTIVE",
            "POLL_INTERVAL_JOINING",
            "POLL_INTERVAL_RECORDING",
        ):
            self.assertGreater(getattr(config, name), 0, name)

    def test_meeting_states_are_distinct(self):
        states = (
            config.STATE_WAITING_ROOM,
            config.STATE_IN_MEETING,
            config.STATE_RECORDING,
            config.STATE_COMPLETED,
            config.STATE_ERROR,
        )
        self.assertEqual(len(set(states)), len(states))


class TestZoomMeetingIdRegex(unittest.TestCase):
    def test_eleven_digit_id(self):
        match = re.search(config.ZOOM_MEETING_ID_REGEX, "https://zoom.us/j/92345678901?pwd=abc")
        self.assertEqual(match.group(1), "92345678901")

    def test_zoommtg_scheme_trailing_id(self):
        match = re.search(config.ZOOM_MEETING_ID_REGEX, "zoommtg://923456789")
        self.assertEqual(match.group(1), "923456789")

    def test_too_short_id_rejected(self):
        self.assertIsNone(re.search(config.ZOOM_MEETING_ID_REGEX, "https://zoom.us/j/123"))
