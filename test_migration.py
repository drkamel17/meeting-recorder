"""Test script for DPAPI migration."""
import os
import json
import base64
import logging
from src.security import encrypt_secret, decrypt_secret
from src.config import APP_SETTINGS_PATH

def test_migration():
    # Setup test
    test_key = "test_password_123"
    
    # 1. Simulate old XOR storage
    # Mimic legacy _decrypt_legacy_xor logic to create old-format data
    import hashlib
    username = os.environ.get("USERNAME", "default")
    machine_id = os.environ.get("COMPUTERNAME", "default")
    key = hashlib.sha256(f"{username}{machine_id}ZoomAutoRecorder".encode()).digest()[:16]
    xor_data = bytes(b ^ key[i % len(key)] for i, b in enumerate(test_key.encode("utf-8")))
    legacy_encoded = base64.b64encode(xor_data).decode("ascii")
    
    print(f"Legacy encoded: {legacy_encoded}")
    
    # 2. Test decryption
    decrypted = decrypt_secret(legacy_encoded)
    print(f"Decrypted: {decrypted}")
    
    if decrypted == test_key:
        print("Migration test PASSED!")
    else:
        print("Migration test FAILED!")

if __name__ == "__main__":
    test_migration()
