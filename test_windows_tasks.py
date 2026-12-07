"""Tests de la synchronisation Task Scheduler (phase 4).

Vérifie que sync_windows_tasks :
  - ne ré-enregistre pas une tâche inchangée ;
  - ne touche jamais à une tâche en cours d'exécution ;
  - supprime les tâches obsolètes ;
  - crée les tâches manquantes.
"""
import os
import sys
from datetime import datetime
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import src.windows_tasks as wt  # noqa: E402


class M:
    def __init__(self, id_, start_time, status="Waiting", is_enabled=True, name="m"):
        self.id, self.start_time = id_, start_time
        self.status, self.is_enabled, self.name = status, is_enabled, name


class FakeDB:
    def __init__(self, meetings):
        self._m = meetings

    def get_all_meetings(self):
        return self._m


def _managed():
    return [
        {"name": "ZoomAutoRecorder-Meeting-1", "state": "Ready",
         "start_boundary": "2026-12-07T10:00:00", "action": "x"},
        {"name": "ZoomAutoRecorder-Meeting-2", "state": "Running",
         "start_boundary": "2026-12-07T09:00:00", "action": "x"},
        {"name": "ZoomAutoRecorder-Meeting-9", "state": "Ready",
         "start_boundary": "2020-01-01T00:00:00", "action": "x"},
    ]


calls = {"reg": [], "unreg": []}


def fake_register(meeting, start):
    calls["reg"].append(meeting.id)
    return True


def fake_unregister(name):
    calls["unreg"].append(name)
    return True


def test_task_start_matches():
    s = datetime(2026, 12, 7, 10, 0, 0)
    assert wt._task_start_matches({"start_boundary": "2026-12-07T10:00:00"}, s)
    assert wt._task_start_matches({"start_boundary": "2026-12-07T10:00:00+01:00"}, s), "TZ suffix"
    assert wt._task_start_matches({"start_boundary": "2026-12-07T10:00:00.0000000"}, s), "decimals"
    assert not wt._task_start_matches({"start_boundary": "2026-12-07T10:00:01"}, s)
    assert not wt._task_start_matches({"start_boundary": ""}, s)


def run_sync(managed, meetings, now):
    calls["reg"], calls["unreg"] = [], []
    wt.get_managed_tasks = lambda: managed
    wt._register_task = fake_register
    wt._unregister_task = fake_unregister
    with patch.object(wt, "datetime") as fake_dt:
        fake_dt.now.return_value = now
        fake_dt.fromisoformat = staticmethod(datetime.fromisoformat)
        fake_dt.side_effect = lambda *a, **k: datetime(*a, **k)
        result = wt.sync_windows_tasks(FakeDB(meetings))
    return result, calls["reg"], calls["unreg"]


def test_sync_rules():
    now = datetime(2026, 12, 7, 8, 30)
    meetings = [
        M(1, "2026-12-07T10:00:00"),                      # inchangée → pas de re-reg
        M(2, "2026-12-07T09:30:00"),                      # Running + départ différent → inchangée
        M(3, "2026-12-07T12:00:00"),                      # absente → créée
        M(4, "2026-12-07T09:00:00", status="Completed"),  # terminée → obsolète
    ]
    result, reg, unreg = run_sync(_managed(), meetings, now)
    assert result == 3, f"retour: {result}"
    assert reg == [3], f"créées: {reg}"
    assert unreg == ["ZoomAutoRecorder-Meeting-9"], f"supprimées: {unreg}"


def test_sync_running_stale_kept():
    # Une tâche obsolète mais EN COURS d'exécution est conservée
    # (elle lancera l'enregistrement de sa réunion).
    now = datetime(2026, 12, 7, 8, 30)
    managed = [
        {"name": "ZoomAutoRecorder-Meeting-7", "state": "Running",
         "start_boundary": "2026-12-07T08:25:00", "action": "x"},
    ]
    result, reg, unreg = run_sync(managed, [], now)
    assert result == 0
    assert reg == [], f"créées: {reg}"
    assert unreg == [], f"supprimées (doit conserver la tâche Running) : {unreg}"


def test_sync_changed_start_reregisters():
    now = datetime(2026, 12, 7, 8, 30)
    managed = [
        {"name": "ZoomAutoRecorder-Meeting-1", "state": "Ready",
         "start_boundary": "2026-12-07T10:00:00", "action": "x"},
    ]
    result, reg, unreg = run_sync(managed, [M(1, "2026-12-07T11:00:00")], now)
    assert reg == [1], f"ré-enregistrée après changement d'horaire: {reg}"
    assert unreg == []


if __name__ == "__main__":
    test_task_start_matches()
    test_sync_rules()
    test_sync_running_stale_kept()
    test_sync_changed_start_reregisters()
    print("ALL PHASE 4 TESTS PASSED")
