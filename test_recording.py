"""Tests de la fiabilisation de l'enregistrement (phase 5).

Vérifie les utilitaires purs (aucune fenetre, aucun Desktop) :
  - _unique_path : ne jamais ecraser un fichier existant ;
  - _free_space_gb : espace libre du volume, None si indisponible ;
  - _select_zoom_recording : preferer un fichier NOUVEAU, repli sur le plus
    recent (comportement historique) sinon, (None, False) si aucun fichier ;
  - _zoom_capture_files_snapshot : instantane des fichiers existants ;
  - set_meeting_name : tronque et nettoie le nom.

ZoomAutomation n'est pas instancie (son __init__ cree un Desktop pywinauto) ;
on n'utilise que les methodes statiques / classmethods du classe.
"""
import os
import sys
import time
import uuid
import shutil
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.automation import ZoomAutomation  # noqa: E402


@contextmanager
def _tdir():
    """Repertoire temporaire dans le WORKSPACE (le temp systemique est
    sandbaxe ici : le nettoyage de tempfile.TemporaryDirectory echoue)."""
    base = Path(os.path.dirname(os.path.abspath(__file__))) / "_tmp_test_recording"
    base.mkdir(exist_ok=True)
    sub = base / uuid.uuid4().hex
    sub.mkdir()
    try:
        yield sub
    finally:
        shutil.rmtree(sub, ignore_errors=True)


# ── _unique_path ────────────────────────────────────────────────────────
def test_unique_path_no_collision():
    with _tdir() as d:
        p = Path(d) / "video.mp4"
        assert ZoomAutomation._unique_path(p) == p


def test_unique_path_collision_appends_suffix():
    with _tdir() as d:
        p = Path(d) / "video.mp4"
        p.write_bytes(b"x")
        q = ZoomAutomation._unique_path(p)
        assert q == Path(d) / "video_1.mp4"
        q.write_bytes(b"x")
        r = ZoomAutomation._unique_path(p)
        assert r == Path(d) / "video_2.mp4"


# ── _free_space_gb ──────────────────────────────────────────────────────
def test_free_space_gb_existing():
    val = ZoomAutomation._free_space_gb(Path(__file__))
    assert val is None or val >= 0


def test_free_space_gb_missing_leaf_uses_ancestor():
    with _tdir() as d:
        deep = Path(d) / "ne" / "existe" / "pas.mp4"
        val = ZoomAutomation._free_space_gb(deep)
        assert val is None or val >= 0


# ── _select_zoom_recording ──────────────────────────────────────────────
def _touch(path: Path, mtime: float):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"vid")
    os.utime(str(path), (mtime, mtime))


def test_select_prefers_new_file():
    with _tdir() as d:
        now = time.time()
        old = Path(d) / "old.mp4"
        new = Path(d) / "new.mp4"
        _touch(old, now - 1000)
        _touch(new, now)
        before = {str(old)}
        got, is_new = ZoomAutomation._select_zoom_recording([d], before)
        assert is_new, "un fichier absent de l'instantane doit etre choisi"
        assert Path(got) == new


def test_select_falls_back_to_newest_when_no_new_file():
    with _tdir() as d:
        now = time.time()
        a = Path(d) / "a.mp4"
        b = Path(d) / "b.mp4"
        _touch(a, now - 500)
        _touch(b, now)
        # Les deux fichiers etaient deja presents : pas de "nouveau".
        before = {str(a), str(b)}
        got, is_new = ZoomAutomation._select_zoom_recording([d], before)
        assert not is_new, "repli historique : aucun fichier nouveau"
        assert Path(got) == b, "repli sur le plus recent"


def test_select_no_files_returns_none():
    with _tdir() as d:
        got, is_new = ZoomAutomation._select_zoom_recording([d], set())
        assert got is None and is_new is False


def test_select_none_snapshot_legacy_behavior():
    # before=None -> comportement historique (plus recent, pas de "nouveau").
    with _tdir() as d:
        now = time.time()
        _touch(Path(d) / "x.mp4", now - 10)
        got, is_new = ZoomAutomation._select_zoom_recording([d], None)
        assert is_new is False
        assert Path(got) == Path(d) / "x.mp4"


# ── _zoom_capture_files_snapshot ────────────────────────────────────────
def test_snapshot_returns_set_of_str():
    # La methode reelle parcours les dossiers Zoom reels de la machine ;
    # on verifie seulement son contrat (set de chemins en format os.path).
    found = ZoomAutomation._zoom_capture_files_snapshot()
    assert isinstance(found, set)
    for item in found:
        assert isinstance(item, str)
        assert item.endswith((".mp4", ".m4v"))


# ── set_meeting_name (logique, sans Desktop) ────────────────────────────
def test_set_meeting_name_truncates_and_strips():
    # set_meeting_name ne touche que self._current_meeting_name : on la
    # teste sur un objet minimal, sans instancier ZoomAutomation (Desktop).
    class Stub:
        _current_meeting_name = ""

    stub = Stub()
    ZoomAutomation.set_meeting_name(stub, "   " + ("R" * 300) + "   ")
    assert stub._current_meeting_name == "R" * 200

    ZoomAutomation.set_meeting_name(stub, "   ")
    assert stub._current_meeting_name == ""

    ZoomAutomation.set_meeting_name(stub, None)
    assert stub._current_meeting_name == ""

    ZoomAutomation.set_meeting_name(stub, "Ma Réunion")
    assert stub._current_meeting_name == "Ma Réunion"


if __name__ == "__main__":
    test_unique_path_no_collision()
    test_unique_path_collision_appends_suffix()
    test_free_space_gb_existing()
    test_free_space_gb_missing_leaf_uses_ancestor()
    test_select_prefers_new_file()
    test_select_falls_back_to_newest_when_no_new_file()
    test_select_no_files_returns_none()
    test_select_none_snapshot_legacy_behavior()
    test_snapshot_returns_set_of_str()
    test_set_meeting_name_truncates_and_strips()
    print("ALL PHASE 5 TESTS PASSED")
