"""Hermetic test helpers: workspace-local temp dirs + patched module paths.

System ``tempfile`` dirs are unreliable under the DSH sandbox (cleanup can
hit WinError 5), so scratch directories live under the repository root
(``_tmp_test_<name>/<uuid>/``) and each test removes its own scratch dir.
The base folder is also removed when it becomes empty, so no residue lingers.
"""

import os
import shutil
import sys
import uuid
from contextlib import contextmanager
from pathlib import Path

REPO_ROOT = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).resolve()
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


@contextmanager
def temp_dir(name: str):
    """Yield a fresh scratch dir under ``<repo>/_tmp_test_<name>/`` and remove it.

    On exit the per-test ``<uuid>`` subdir is removed; the base
    ``_tmp_test_<name>`` folder is also removed if it becomes empty.
    """
    base = REPO_ROOT / f"_tmp_test_{name}"
    base.mkdir(exist_ok=True)
    sub = base / uuid.uuid4().hex
    sub.mkdir()
    try:
        yield sub
    finally:
        shutil.rmtree(sub, ignore_errors=True)
        try:
            base.rmdir()  # succeeds only if now empty
        except OSError:
            pass


@contextmanager
def isolated_db(root: Path):
    """Redirect all ``src.database`` I/O into ``root`` and yield a ready manager.

    ``DatabaseManager`` resolves the DB location from module-level names
    imported into ``src.database``, so patching those attributes is enough to
    keep every test away from the real database.
    """
    import src.database as db

    saved = (db.DB_PATH, db.DATA_DIR, db.DEFAULT_RECORDINGS_DIR)
    db.DB_PATH = root / "zoom_auto_recorder.db"
    db.DATA_DIR = root
    db.DEFAULT_RECORDINGS_DIR = root / "recordings"
    try:
        manager = db.DatabaseManager()
        manager.init_db()
        yield manager
    finally:
        db.DB_PATH, db.DATA_DIR, db.DEFAULT_RECORDINGS_DIR = saved


@contextmanager
def isolated_settings(root: Path):
    """Redirect ``src.settings`` file I/O into ``root/settings.json``.

    Yields the settings file path. A fresh (nonexistent) path yields a
    settings object that behaves like first launch.
    """
    import src.settings as settings

    target = root / "settings.json"
    saved = settings.APP_SETTINGS_PATH
    settings.APP_SETTINGS_PATH = target
    try:
        yield target
    finally:
        settings.APP_SETTINGS_PATH = saved
