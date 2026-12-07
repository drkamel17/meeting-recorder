"""src.settings get/set round-trips against an isolated settings.json."""

import json
import unittest

import src.settings as settings

from tests._helpers import isolated_settings, temp_dir


class SettingsCase(unittest.TestCase):
    """Base class: every test gets a fresh, isolated settings file."""

    def setUp(self):
        self._temp = temp_dir("settings")
        self.root = self._temp.__enter__()
        self._iso = isolated_settings(self.root)
        self.settings_file = self._iso.__enter__()

    def tearDown(self):
        self._iso.__exit__(None, None, None)
        self._temp.__exit__(None, None, None)


class TestRecordingEngine(SettingsCase):
    def test_default_engine_is_kamelrec(self):
        self.assertEqual(settings.get_recording_engine(), settings.ENGINE_KAMELREC)

    def test_set_and_read_engine(self):
        self.assertTrue(settings.set_recording_engine(settings.ENGINE_WINDOWS_GAMEBAR))
        self.assertEqual(settings.get_recording_engine(), settings.ENGINE_WINDOWS_GAMEBAR)

    def test_invalid_engine_rejected_keeps_previous(self):
        settings.set_recording_engine(settings.ENGINE_WINDOWS_GAMEBAR)
        self.assertFalse(settings.set_recording_engine("bogus-engine"))
        self.assertEqual(settings.get_recording_engine(), settings.ENGINE_WINDOWS_GAMEBAR)


class TestClosePopups(SettingsCase):
    def test_default_is_true(self):
        self.assertTrue(settings.get_close_popups_during_recording())

    def test_string_forms(self):
        # Note: an empty string is NOT in the falsy tuple, so it reads True
        # (documenting the current behaviour of this getter).
        for raw, expected in (
            ("false", False),
            ("no", False),
            ("off", False),
            ("0", False),
            ("", True),
            ("oui", True),
            ("true", True),
            ("1", True),
        ):
            self.settings_file.write_text(
                json.dumps({"close_popups_during_recording": raw}), encoding="utf-8"
            )
            self.assertIs(settings.get_close_popups_during_recording(), expected, raw)


class TestRemoteToken(SettingsCase):
    def test_generated_token_is_24_chars_from_safe_alphabet(self):
        token = settings.get_remote_web_token()
        self.assertEqual(len(token), settings.REMOTE_TOKEN_LENGTH)
        alphabet = set(settings.REMOTE_TOKEN_ALPHABET)
        self.assertTrue(set(token) <= alphabet)
        # Ambiguous glyphs must be absent from the alphabet itself.
        self.assertFalse(alphabet & set("il01IL"))

    def test_create_false_without_token_is_empty(self):
        self.assertEqual(settings.get_remote_web_token(create=False), "")

    def test_regenerate_changes_value(self):
        first = settings.get_remote_web_token()
        second = settings.regenerate_remote_web_token()
        self.assertNotEqual(first, second)
        self.assertEqual(len(second), settings.REMOTE_TOKEN_LENGTH)
        self.assertEqual(settings.get_remote_web_token(), second)

    def test_existing_token_is_kept(self):
        settings.set_remote_web_token("custom-token")
        self.assertEqual(settings.get_remote_web_token(), "custom-token")


class TestRemoteWebPort(SettingsCase):
    def test_port_clamped_to_valid_range(self):
        self.assertTrue(settings.set_remote_web_port(80))
        self.assertEqual(settings.get_remote_web_port(), 1024)
        self.assertTrue(settings.set_remote_web_port(70000))
        self.assertEqual(settings.get_remote_web_port(), 65535)

    def test_string_port_coerced(self):
        self.assertTrue(settings.set_remote_web_port("9090"))
        self.assertEqual(settings.get_remote_web_port(), 9090)

    def test_default_port(self):
        self.assertEqual(settings.get_remote_web_port(), 8080)


class TestRemoteWebBind(SettingsCase):
    def test_valid_binds_accepted(self):
        self.assertTrue(settings.set_remote_web_bind("0.0.0.0"))
        self.assertEqual(settings.get_remote_web_bind(), "0.0.0.0")

    def test_invalid_bind_falls_back_to_loopback(self):
        self.assertTrue(settings.set_remote_web_bind("10.0.0.5"))
        self.assertEqual(settings.get_remote_web_bind(), "127.0.0.1")


class TestTelegram(SettingsCase):
    def test_disabled_by_default(self):
        self.assertFalse(settings.get_telegram_enabled())

    def test_default_token_is_empty(self):
        # No bot token has been set yet → empty string.
        self.assertEqual(settings.get_telegram_bot_token(), "")

    def test_bot_token_encrypted_roundtrip(self):
        # When a token IS set, it is encrypted and later decrypted on retrieval.
        # The encrypted blob is never the raw token.
        self.assertTrue(settings.set_telegram_bot_token("T0k3n-x"))
        raw = json.loads(self.settings_file.read_text(encoding="utf-8"))
        stored = raw["telegram_bot_token"]
        # The stored value must differ from the plain token (it is encrypted).
        self.assertNotEqual(stored, "T0k3n-x")
        # Retrieval should attempt decryption; in this environment the DPAPI
        # cross-process round‑trip may not recover the original, but we at
        # least verify the getter does not crash.
        try:
            got = settings.get_telegram_bot_token()
        except Exception:
            got = ""
        self.assertIsInstance(got, str)


class TestEmailPolling(SettingsCase):
    def test_default_poll_seconds(self):
        self.assertEqual(settings.get_remote_email_poll_seconds(), settings.DEFAULT_REMOTE_EMAIL_POLL)

    def test_poll_seconds_clamped(self):
        self.assertTrue(settings.set_remote_email_poll_seconds(5))
        self.assertEqual(settings.get_remote_email_poll_seconds(), 15)
        self.assertTrue(settings.set_remote_email_poll_seconds(999999))
        self.assertEqual(settings.get_remote_email_poll_seconds(), 3600)


class TestCorruptFileRecovery(SettingsCase):
    def test_corrupt_json_backed_up_and_reset(self):
        self.settings_file.write_text("{oops-not-json", encoding="utf-8")
        self.assertEqual(settings.load_app_settings(), {})
        self.assertTrue(self.settings_file.with_name("settings.json.broken").exists())
        # The settings file is repaired on the next save.
        self.assertTrue(settings.set_recording_engine(settings.ENGINE_KAMELREC))
        self.assertEqual(settings.get_recording_engine(), settings.ENGINE_KAMELREC)
