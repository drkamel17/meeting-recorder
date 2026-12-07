"""
Scheduler logic to check for upcoming meetings.
"""
from datetime import datetime, timedelta, timezone
from src.database import DatabaseManager

class MeetingScheduler:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager

    def _as_aware(self, dt: datetime) -> datetime:
        """Convert a naive datetime to aware (local time), leave aware unchanged."""
        if dt.tzinfo is None:
            return dt.astimezone()
        return dt

    def get_due_meeting(self):
        """Checks for meetings that are due to start within the next minute."""
        now_aware = self._as_aware(datetime.now())
        meetings = self.db.get_all_meetings()
        
        for m in meetings:
            if not m.is_enabled or m.status != "Waiting":
                continue
            start_time = self._as_aware(datetime.fromisoformat(m.start_time))
            
            # Check if it's time to start (or slightly past due)
            # Window: [start, start + 5 minutes] — DST-safe (wall-time, not UTC)
            if now_aware >= start_time and now_aware <= (start_time + timedelta(minutes=5)):
                return m
        return None
