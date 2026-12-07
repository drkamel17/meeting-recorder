"""Auth rate limiting + token handling on RemoteControlService (no I/O)."""

import time
import unittest

from src.remote_control import (
    _RemoteRequestHandler,
    RemoteControlService,
    _token_matches,
)


class TestAuthRateLimit(unittest.TestCase):
    def _svc(self):
        return RemoteControlService(web_enabled=False, web_token="token")

    def test_clean_ip_not_limited(self):
        self.assertFalse(self._svc().auth_rate_limited("1.2.3.4"))

    def test_four_failures_still_allowed(self):
        svc = self._svc()
        for _ in range(4):
            svc.record_auth_failure("9.9.9.9")
        self.assertFalse(svc.auth_rate_limited("9.9.9.9"))

    def test_five_failures_block(self):
        svc = self._svc()
        for _ in range(5):
            svc.record_auth_failure("9.9.9.9")
        self.assertTrue(svc.auth_rate_limited("9.9.9.9"))

    def test_clear_unblocks(self):
        svc = self._svc()
        for _ in range(5):
            svc.record_auth_failure("9.9.9.9")
        self.assertTrue(svc.auth_rate_limited("9.9.9.9"))
        svc.clear_auth_failures("9.9.9.9")
        self.assertFalse(svc.auth_rate_limited("9.9.9.9"))

    def test_failures_outside_window_are_pruned(self):
        svc = self._svc()
        stale = time.monotonic() - 400  # older than the 300 s sliding window
        svc._auth_failures["9.9.9.9"] = [stale] * 5
        self.assertFalse(svc.auth_rate_limited("9.9.9.9"))

    def test_recent_block_persists_within_900_s(self):
        svc = self._svc()
        recent = time.monotonic() - 10
        svc._auth_failures["9.9.9.9"] = [recent] * 5
        self.assertTrue(svc.auth_rate_limited("9.9.9.9"))

    def test_empty_ip_is_never_tracked(self):
        svc = self._svc()
        svc.record_auth_failure("")
        svc.clear_auth_failures("")
        self.assertFalse(svc.auth_rate_limited(""))
        self.assertEqual(svc._auth_failures, {})

    def test_ips_are_tracked_independently(self):
        svc = self._svc()
        for _ in range(5):
            svc.record_auth_failure("1.1.1.1")
        self.assertTrue(svc.auth_rate_limited("1.1.1.1"))
        self.assertFalse(svc.auth_rate_limited("2.2.2.2"))


class TestTokenMatching(unittest.TestCase):
    def test_exact_and_case_insensitive(self):
        self.assertTrue(_token_matches("abcd", "abcd"))
        self.assertTrue(_token_matches("ABCD", "abcd"))

    def test_ambiguous_glyphs_normalised(self):
        self.assertTrue(_token_matches("l", "1"))
        self.assertTrue(_token_matches("o", "0"))
        self.assertTrue(_token_matches("l", "I"))
        self.assertTrue(_token_matches("l", "i"))

    def test_empty_expected_rejects_all(self):
        self.assertFalse(_token_matches("", "anything"))
        self.assertFalse(_token_matches("abc", ""))

    def test_mismatch(self):
        self.assertFalse(_token_matches("aaaa", "bbbb"))


class TestQueryMasking(unittest.TestCase):
    """Request lines must never leak the access token into the log."""

    def test_token_query_removed_from_log_line(self):
        line = "GET /?token=SECRET123 HTTP/1.1"
        self.assertEqual(_RemoteRequestHandler._mask_query(line), "GET /? HTTP/1.1")

    def test_no_query_untouched(self):
        line = "GET /health HTTP/1.1"
        self.assertEqual(_RemoteRequestHandler._mask_query(line), line)

    def test_no_http_marker(self):
        self.assertEqual(_RemoteRequestHandler._mask_query("GET /?a=b"), "GET /?")
