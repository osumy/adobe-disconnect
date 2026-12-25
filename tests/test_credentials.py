import os

import pytest
from cryptography.fernet import Fernet

from adobe_disconnect.config import config
from adobe_disconnect.storage.credentials import (
    CredentialError,
    decrypt_password,
    encrypt_password,
    prepare_key,
)


def test_local_key_is_private_and_reused(key_file):
    prepare_key(encrypted_accounts=False)
    if os.name == "posix":
        assert key_file.stat().st_mode & 0o777 == 0o600
    first = encrypt_password("démo 🐍")
    assert first != encrypt_password("démo 🐍")
    prepare_key(encrypted_accounts=True)
    assert decrypt_password(first) == "démo 🐍"
    with pytest.raises(CredentialError):
        decrypt_password(first[:-10])


def test_missing_key_cannot_replace_existing_one(key_file):
    with pytest.raises(CredentialError, match="Missing"):
        prepare_key(encrypted_accounts=True)
    assert not key_file.exists()


def test_external_key_does_not_write_file(key_file, monkeypatch):
    monkeypatch.setattr(config, "LMS_ENCRYPTION_KEY", Fernet.generate_key().decode())
    prepare_key(encrypted_accounts=False)
    assert decrypt_password(encrypt_password("sample")) == "sample"
    assert not key_file.exists()


def test_invalid_key_fails_without_exposing_it(key_file, monkeypatch):
    monkeypatch.setattr(config, "LMS_ENCRYPTION_KEY", "invalid-key-material")
    with pytest.raises(CredentialError) as error:
        prepare_key(encrypted_accounts=False)
    assert "invalid-key-material" not in str(error.value)
    assert not key_file.exists()
