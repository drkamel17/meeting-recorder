"""Tests de la détection de fin de réunion multi-signaux (phase 3)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.automation import ZoomAutomation, _norm_title  # noqa: E402


class Win:
    def __init__(self, title, visible=True):
        self._t, self._v = title, visible

    def is_visible(self):
        return self._v

    def window_text(self):
        return self._t


# -- normalisation --
assert _norm_title("La réunion est terminée") == "la reunion est terminee"
assert _norm_title("Meeting Ended") == "meeting ended"
assert _norm_title("Vous avez quitté l'appel") == "vous avez quitte l'appel"

eng = ZoomAutomation()

# ===== ZOOM =====
eng._current_platform = "zoom"
eng._current_meeting_window = None
eng._end_watch = None
eng._get_meeting_window = lambda: Win("Zoom: Ma réunion")
assert eng.meeting_ended() is False and eng._end_watch is None, "zoom active title"

eng._get_meeting_window = lambda: Win("La réunion est terminée")
assert eng.meeting_ended() is True, "zoom end title (accented)"
eng._get_meeting_window = lambda: Win("The meeting has ended")
assert eng.meeting_ended() is True, "zoom EN end title"

# disparition : fenêtre absente, fenêtre principale sans marqueur
eng._end_watch = None
eng._get_meeting_window = lambda: None
eng._get_zoom_window = lambda: Win("Zoom Workplace")
assert eng.meeting_ended() is False and eng._end_watch is not None, "gone: watch started"
assert eng.meeting_ended() is False, "gone: not yet 30s"
eng._end_watch = time.time() - 35
assert eng.meeting_ended() is True, "gone: 30s confirmed"

# fenêtre principale avec marqueur
eng._end_watch = None
eng._get_meeting_window = lambda: None
eng._get_zoom_window = lambda: Win("La réunion est terminée")
assert eng.meeting_ended() is True, "zoom main window marker"
eng._get_zoom_window = lambda: Win("Zoom Workplace")
assert eng.meeting_ended() is False, "zoom main window no marker"

# ===== MEET =====
eng2 = ZoomAutomation()
eng2._current_platform = "google_meet"
eng2._end_watch = None
eng2._current_meeting_window = Win("You've left the call - Google Meet")
assert eng2.meeting_ended() is True, "meet left the call (EN)"
eng2._current_meeting_window = Win("Vous avez quitté l'appel - Google Chrome")
assert eng2.meeting_ended() is True, "meet FR left (accented)"
eng2._current_meeting_window = Win("غادرت الاجتماع - Google Chrome")
assert eng2.meeting_ended() is True, "meet AR left"
eng2._current_meeting_window = Win("meet.google.com/abc - Google Chrome")
assert eng2.meeting_ended() is False, "meet active tab no end"
eng2._current_meeting_window = None
assert eng2.meeting_ended() is False, "meet gone: watch started"
eng2._end_watch = time.time() - 35
assert eng2.meeting_ended() is True, "meet gone: 30s confirmed"

# _set_meeting_window doit réinitialiser la surveillance
eng3 = ZoomAutomation()
eng3._end_watch = time.time() - 99
eng3._set_meeting_window(Win("x"), "zoom")
assert eng3._end_watch is None, "join resets end watch"

print("ALL PHASE 3 TESTS PASSED")
