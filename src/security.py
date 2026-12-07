"""Security: Encrypt/decrypt secrets using Windows DPAPI.

This replaces the legacy XOR-based obfuscation with machine-bound DPAPI
encryption for local secrets. Legacy XOR-encrypted secrets can still be
read during the transition phase.
"""
import base64
import os
import win32crypt
import logging

logger = logging.getLogger("ZoomAutoRecorder")

# Entropy for DPAPI encryption (application-specific)
_ENTROPY = b"ZoomAutoRecorder-Secret-Entropy-2026"


def encrypt_secret(plain: str) -> str:
    """Encrypt a string using Windows DPAPI."""
    if not plain:
        return ""
    try:
        encrypted = win32crypt.CryptProtectData(
            plain.encode("utf-8"),
            "ZoomAutoRecorder",
            _ENTROPY,
            None,
            None,
            0,
        )
        return base64.b64encode(encrypted).decode("ascii")
    except Exception as e:
        logger.error("Failed to encrypt secret: %s", e)
        return plain


def decrypt_secret(encoded: str) -> str:
    """Decrypt a secret, trying DPAPI first, then legacy XOR."""
    if not encoded:
        return ""

    # Try DPAPI first (Base64)
    try:
        decoded = base64.b64decode(encoded.encode("ascii"))
        decrypted = win32crypt.CryptUnprotectData(
            decoded,
            "ZoomAutoRecorder",
            _ENTROPY,
            None,
            None,
            0,
        )
        return decrypted[1].decode("utf-8")
    except Exception:
        # Fallback to legacy XOR
        return _decrypt_legacy_xor(encoded)


def _decrypt_legacy_xor(encoded: str) -> str:
    """Legacy XOR decryption for backward compatibility."""
    # (Simplified legacy logic kept for migration)
    try:
        import hashlib
        decoded = base64.b64decode(encoded.encode("ascii"))
        
        # Legacy key logic from original security.py
        username = os.environ.get("USERNAME", "default")
        machine_id = os.environ.get("COMPUTERNAME", "default")
        key = hashlib.sha256(f"{username}{machine_id}ZoomAutoRecorder".encode()).digest()[:16]
        
        decrypted = bytes(b ^ key[i % len(key)] for i, b in enumerate(decoded))
        return decrypted.decode("utf-8")
    except Exception:
        return encoded
