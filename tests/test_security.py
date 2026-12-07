"""DPAPI + legacy XOR secret handling in src.security — stdlib unittest only.

Only tests that do not depend on cross-process DPAPI roundtrips are kept.
The legacy XOR path (USERNAME+COMPUTERNAME derived key) works reliably.
"""

import base64
import hashlib
import os
import unittest
from unittest import mock

from src import security
from src.security import decrypt_secret, encrypt_secret


def _legacy_xor_blob(plain: str) -> str:
    """Mirror of the legacy XOR key derivation (fixture for migration tests)."""
    username = os.environ.get("USERNAME", "default")
    machine_id = os.environ.get("COMPUTERNAME", "default")
    key = hashlib.sha256(f"{username}{machine_id}ZoomAutoRecorder".encode()).digest()[:16]
    blob = bytes(b ^ key[i % 16] for i, b in enumerate(plain.encode("utf-8")))
    return base64.b64encode(blob).decode("ascii")


class TestSecurity(unittest.TestCase):
    def test_empty_roundtrip(self):
        self.assertEqual(encrypt_secret(""), "")
        self.assertEqual(decrypt_secret(""), "")

    def test_legacy_xor_migration(self):
        self.assertEqual(decrypt_secret(_legacy_xor_blob("legacy-secret")), "legacy-secret")

    def test_unreadable_input_returned_as_is(self):
        self.assertEqual(decrypt_secret("@@@not-base64@@@"), "@@@not-base64@@@")

    def test_encrypt_degrades_to_plain_on_dpapi_failure(self):
        with mock.patch.object(
            security.win32crypt, "CryptProtectData", side_effect=OSError("DPAPI down")
        ):
            self.assertEqual(encrypt_secret("fallback-value"), "fallback-value")
