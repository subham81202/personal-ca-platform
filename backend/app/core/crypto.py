from __future__ import annotations

import base64
import hashlib
import hmac
import re

from cryptography.fernet import Fernet

PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")


def normalize_pan(pan: str) -> str:
    cleaned = pan.strip().upper()
    if not PAN_REGEX.match(cleaned):
        raise ValueError("Invalid PAN format")
    return cleaned


def mask_pan(pan: str) -> str:
    cleaned = normalize_pan(pan)
    return f"{cleaned[:2]}XXXXXX{cleaned[-2:]}"


def derive_fernet_key(raw_secret: str) -> bytes:
    """Accept either a valid Fernet key or derive a deterministic 32-byte key for dev."""
    secret_bytes = raw_secret.encode("utf-8")
    try:
        Fernet(secret_bytes)
        return secret_bytes
    except ValueError:
        digest = hashlib.sha256(secret_bytes).digest()
        return base64.urlsafe_b64encode(digest)


class FieldEncryptor:
    """Encrypts sensitive identifiers (such as PAN) with key-version prefixing."""

    def __init__(self, key_secret: str, blind_index_secret: str, key_version: str = "v1") -> None:
        if not key_secret or not blind_index_secret:
            raise ValueError("Encryption and blind-index secrets must be non-empty")
        self._fernet = Fernet(derive_fernet_key(key_secret))
        self._blind_secret = blind_index_secret.encode("utf-8")
        self._key_version = key_version

    def encrypt_value(self, plaintext: str) -> str:
        token = self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")
        return f"{self._key_version}:{token}"

    def decrypt_value(self, ciphertext: str) -> str:
        if ":" not in ciphertext:
            raise ValueError("Ciphertext missing key version prefix")
        _version, token = ciphertext.split(":", 1)
        return self._fernet.decrypt(token.encode("utf-8")).decode("utf-8")

    def compute_pan_blind_index(self, tenant_id: str, pan: str) -> str:
        """Tenant-scoped keyed HMAC-SHA256 blind index for exact lookup without plaintext PAN."""
        normalized = normalize_pan(pan)
        msg = f"{tenant_id}:{normalized}".encode()
        return hmac.new(self._blind_secret, msg, hashlib.sha256).hexdigest()
