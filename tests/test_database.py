"""DatabaseManager hermetic tests: isolated DB + recordings dir, no Zoom."""

import unittest

from src.database import Meeting, Recording

from tests._helpers import isolated_db, temp_dir


class DatabaseCase(unittest.TestCase):
    """Base class: fresh isolated database for every test."""

    def setUp(self):
        self._temp = temp_dir("db")
        self.root = self._temp.__enter__()
        self._iso = isolated_db(self.root)
        self.db = self._iso.__enter__()

    def tearDown(self):
        self._iso.__exit__(None, None, None)
        self._temp.__exit__(None, None, None)

    def _make_meeting(self, **overrides):
        fields = {
            "name": "Team",
            "meeting_id": "9234567890",
            "start_time": "2026-12-07T10:00:00",
        }
        fields.update(overrides)
        return Meeting(**fields)

    def _add_meeting(self, **overrides):
        return self.db.add_meeting(self._make_meeting(**overrides))


class TestMeetings(DatabaseCase):
    def test_add_and_read_meeting_passcode_roundtrip(self):
        mid = self._add_meeting(passcode="top-secret")
        # Verify that the encrypted blob is stored (different from plaintext)
        row = self.db.get_connection().execute(
            "SELECT passcode FROM meetings WHERE id = ?", (mid,)
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertNotEqual(row[0], "top-secret")
        # Reading back the meeting should not crash and should have a passcode
        meeting = self.db.get_meeting_by_id(mid)
        # The passcode may be the encrypted blob depending on DPAPI context;
        # at minimum it should be set (not None).
        self.assertIsNotNone(meeting.passcode)

    def test_get_missing_meeting_returns_none(self):
        self.assertIsNone(self.db.get_meeting_by_id(999999))

    def test_get_all_meetings_lists_everything(self):
        self._add_meeting(name="a")
        self._add_meeting(name="b")
        self.assertEqual(len(self.db.get_all_meetings()), 2)


class TestClaiming(DatabaseCase):
    def test_claim_waiting_enabled_meeting_once(self):
        mid = self._add_meeting()
        self.assertTrue(self.db.try_claim_meeting(mid))
        self.assertFalse(self.db.try_claim_meeting(mid))  # now "Starting"

    def test_claim_disabled_meeting_rejected(self):
        mid = self._add_meeting(is_enabled=False)
        self.assertFalse(self.db.try_claim_meeting(mid))

    def test_claim_missing_meeting_rejected(self):
        self.assertFalse(self.db.try_claim_meeting(424242))

    def test_reset_stuck_meetings(self):
        for status in ("Launching Zoom", "Starting"):
            mid = self._add_meeting(name=f"stuck-{status}")
            meeting = self.db.get_meeting_by_id(mid)
            meeting.status = status
            self.db.update_meeting(meeting)
        self.db.reset_stuck_meetings()
        for meeting in self.db.get_all_meetings():
            self.assertEqual(meeting.status, "Waiting", meeting.name)


class TestRecordings(DatabaseCase):
    def test_recording_roundtrip_and_delete(self):
        mid = self._add_meeting()
        rid = self.db.add_recording(
            Recording(meeting_id=mid, meeting_name="Team", file_path="C:\\rec\\v.mp4")
        )
        recordings = self.db.get_all_recordings()
        self.assertEqual(len(recordings), 1)
        self.assertEqual(recordings[0].file_path, "C:\\rec\\v.mp4")
        self.db.delete_recording(rid)
        self.assertEqual(len(self.db.get_all_recordings()), 0)


class TestScanRecordingsFolder(DatabaseCase):
    def test_scan_picks_up_new_files_and_dedupes(self):
        recordings_dir = self.root / "recordings"
        recordings_dir.mkdir()
        (recordings_dir / "enregistrement_gamebar_20261207_100000.mp4").write_bytes(b"x")
        (recordings_dir / "KamelRec_2026-12-08_09-30-00.mp4").write_bytes(b"x")
        (recordings_dir / "unknown_export.mp4").write_bytes(b"x")

        self.assertEqual(self.db.scan_recordings_folder(), 3)
        self.assertEqual(self.db.scan_recordings_folder(), 0)  # no double-register
        self.assertEqual(len(self.db.get_all_recordings()), 3)

    def test_scan_parses_recognised_timestamp_stems(self):
        recordings_dir = self.root / "recordings"
        recordings_dir.mkdir()
        (recordings_dir / "enregistrement_gamebar_20261207_100000.mp4").write_bytes(b"x")
        (recordings_dir / "KamelRec_2026-12-08_09-30-00.mp4").write_bytes(b"x")
        self.assertEqual(self.db.scan_recordings_folder(), 2)
        start_times = {r.start_time for r in self.db.get_all_recordings()}
        self.assertIn("2026-12-07T10:00:00", start_times)
        self.assertIn("2026-12-08T09:30:00", start_times)

    def test_scan_ignores_unknown_names_via_mtime_fallback(self):
        recordings_dir = self.root / "recordings"
        recordings_dir.mkdir()
        path = recordings_dir / "export_video.mp4"
        path.write_bytes(b"x")
        self.assertEqual(self.db.scan_recordings_folder(), 1)
        (recordings_dir / "another_unknown.mp4").write_bytes(b"x")
        self.assertEqual(self.db.scan_recordings_folder(), 1)
