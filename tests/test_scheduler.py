"""MeetingScheduler.get_due_meeting due-window rules (patched clock).

The scheduler compares against the real ``datetime``; the test patches
``src.scheduler.datetime`` with a fake whose ``now()`` is fixed while
``fromisoformat`` keeps its real behaviour — same technique as
``test_windows_tasks.py``.
"""

from datetime import datetime
import unittest
from unittest import mock

import src.scheduler as scheduler


class FakeDB:
    def __init__(self, meetings):
        self._meetings = meetings

    def get_all_meetings(self):
        return self._meetings


def _meeting(start_time, name="m", enabled=True, status="Waiting"):
    m = mock.Mock()
    m.name = name
    m.is_enabled = enabled
    m.status = status
    m.start_time = start_time
    return m


class TestGetDueMeeting(unittest.TestCase):
    NOW = "2026-12-07T10:00:00"

    def _due(self, meetings, now="2026-12-07T10:00:00"):
        with mock.patch.object(scheduler, "datetime") as fake_dt:
            fake_dt.now.return_value = datetime.fromisoformat(now)
            fake_dt.fromisoformat = staticmethod(datetime.fromisoformat)
            fake_dt.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)
            return scheduler.MeetingScheduler(FakeDB(meetings)).get_due_meeting()

    def test_due_within_window(self):
        meeting = _meeting("2026-12-07T09:58:00")  # 2 min before now
        self.assertIs(self._due([meeting]), meeting)

    def test_at_start_instant(self):
        meeting = _meeting(self.NOW)
        self.assertIs(self._due([meeting]), meeting)

    def test_exactly_five_minutes_late_is_still_due(self):
        meeting = _meeting("2026-12-07T09:55:00")  # now == start + 5 min (inclusive)
        self.assertIs(self._due([meeting]), meeting)

    def test_six_minutes_late_is_missed(self):
        meeting = _meeting("2026-12-07T09:54:00")
        self.assertIsNone(self._due([meeting]))

    def test_future_meeting_not_due(self):
        meeting = _meeting("2026-12-07T10:03:00")
        self.assertIsNone(self._due([meeting]))

    def test_disabled_or_not_waiting_are_skipped(self):
        off = _meeting("2026-12-07T09:58:00", enabled=False)
        running = _meeting("2026-12-07T09:58:00", status="In Meeting")
        self.assertIsNone(self._due([off, running]))

    def test_earliest_in_iteration_wins(self):
        earliest = _meeting("2026-12-07T09:55:00", name="earliest")
        later = _meeting("2026-12-07T09:59:00", name="later")
        # The real DB orders by start_time ASC, so the oldest due meeting
        # is met first; the first due one in iteration order wins.
        self.assertIs(self._due([earliest, later]), earliest)
