"""Phase 9 structured test package (stdlib unittest only).

Hermetic by construction: every test redirects module-level paths
(``src.database.DB_PATH`` / ``DATA_DIR`` / ``DEFAULT_RECORDINGS_DIR``,
``src.settings.APP_SETTINGS_PATH``) into workspace-local scratch dirs and
patches external effects (Task Scheduler, Telegram) with mocks. No test
touches the real database, settings file, or network.
"""
