"""Load the LMS encryption key independently of SQLite and bot credentials."""

import os
from functools import cache
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from adobe_disconnect.config import config


class CredentialError(RuntimeError):
    """Report a key or ciphertext problem without including the secret."""


def _create_key(path: Path) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Never overwrite an existing key, even if another process created it first.
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(Fernet.generate_key())
        stream.flush()
        os.fsync(stream.fileno())


def prepare_key(*, encrypted_accounts: bool) -> None:
    path = config.LMS_KEY_FILE
    if not config.LMS_ENCRYPTION_KEY and not path.exists():
        if encrypted_accounts:
            raise CredentialError(
                "Missing LMS key. Restore the original key file or set LMS_ENCRYPTION_KEY."
            )
        _create_key(path)
    cipher.cache_clear()
    cipher()


@cache
def cipher() -> Fernet:
    """Keep the same key for the running process, including background jobs."""
    try:
        key = config.LMS_ENCRYPTION_KEY or config.LMS_KEY_FILE.read_bytes().strip()
        return Fernet(key)
    except (OSError, ValueError, TypeError):
        raise CredentialError(
            "Cannot load the LMS key. Check LMS_ENCRYPTION_KEY or the key file."
        ) from None


def encrypt_password(password: str) -> bytes:
    return cipher().encrypt(password.encode("utf-8"))


def decrypt_password(token: bytes) -> str:
    try:
        return cipher().decrypt(token).decode("utf-8")
    except (InvalidToken, UnicodeError, TypeError):
        raise CredentialError(
            "Cannot decrypt an LMS password. Check the original key and database integrity."
        ) from None
