"""Error-path return codes of run_scheduled_meeting.

Only the paths that never launch Zoom are exercised (codes 2, 3, 4, 5);
the success path would open desktop automation and is out of scope for
unit tests. Task Scheduler and Telegram effects are mocked; the database
is isolated.
"""

from datetime import datetime, timedelta
import unittest
from unittest import mock

import src.scheduled_runner as runner
from src.config import STATE_ERROR
from src.database import Meeting

from tests._helpers import isolated_db, temp_dir


class ScheduledRunnerErrorPaths(unittest.TestCase):
    def setUp(self):
        self._temp = temp_dir("runner")
        self.root = self._temp.__enter__()
        self._iso = isolated_db(self.root)
        self.db = self._iso.__enter__()

        self.removed_tasks = []
        self.notified = []
        self._p_task = mock.patch.object(
            runner, "remove_windows_task",
            side_effect=lambda mid: self.removed_tasks.append(mid),
        )
        self._p_telegram = mock.patch.object(
            runner, "send_telegram_notice",
            side_effect=lambda event, name, detail="": self.notified.append(
                (event, name, detail)
            ),
        )
        self._p_task.start()
        self._p_telegram.start()

    def tearDown(self):
        self._p_task.stop()
        self._p_telegram.stop()
        self._iso.__exit__(None, None, None)
        self._temp.__exit__(None, None, None)

    def _add(self, **overrides):
        fields = {
            "name": "Team",
            "meeting_id": "9234567890",
            "start_time": "2026-12-07T10:00:00",
        }
        fields.update(overrides)
        return self.db.add_meeting(Meeting(**fields))

    def test_not_found_returns_2(self):
        self.assertEqual(runner.run_scheduled_meeting(999999), 2)
        self.assertEqual(self.removed_tasks, [])

    def test_disabled_returns_3_and_removes_task(self):
        mid = self._add(is_enabled=False)
        self.assertEqual(runner.run_scheduled_meeting(mid), 3)
        self.assertEqual(self.removed_tasks, [mid])

    def test_invalid_date_returns_4_and_removes_task(self):
        mid = self._add(start_time="not-a-date")
        self.assertEqual(runner.run_scheduled_meeting(mid), 4)
        self.assertEqual(self.removed_tasks, [mid])

    def test_missed_window_returns_5_marks_error_notifies(self):
        late = (datetime.now() - timedelta(hours=2)).isoformat(timespec="seconds")
        mid = self._add(name="Late", start_time=late)
        self.assertEqual(runner.run_scheduled_meeting(mid), 5)
        self.assertEqual(self.db.get_meeting_by_id(mid).status, STATE_ERROR)
        self.assertEqual(self.removed_tasks, [mid])
        self.assertIn(
            ("failed", "Late", "Fenêtre de démarrage dépassée."), self.notified
        )
