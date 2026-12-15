import pytest
from cryptography.fernet import Fernet

from app.core.config import get_settings
from app.core.encryption import CredentialEncryptor, EncryptionError
from app.monitoring.pg_client import SSRFBlockedError, validate_target_host


def test_credential_encryption_and_key_rotation() -> None:
    old_key = Fernet.generate_key().decode()
    new_key = Fernet.generate_key().decode()

    old_encryptor = CredentialEncryptor([old_key])
    token = old_encryptor.encrypt("pg_secret_credential")
    assert "pg_secret_credential" not in token

    # MultiFernet with new primary + old fallback decrypts and rotates cleanly
    rotated_encryptor = CredentialEncryptor([new_key, old_key])
    assert rotated_encryptor.decrypt(token) == "pg_secret_credential"

    rotated_token = rotated_encryptor.rotate(token)
    new_only_encryptor = CredentialEncryptor([new_key])
    assert new_only_encryptor.decrypt(rotated_token) == "pg_secret_credential"

    with pytest.raises(EncryptionError):
        new_only_encryptor.decrypt(token)


def test_ssrf_blocks_metadata_and_private_ranges(monkeypatch) -> None:
    # Cloud metadata endpoint is always blocked
    with pytest.raises(SSRFBlockedError):
        validate_target_host("169.254.169.254")

    # When private networks are disallowed, RFC1918 and loopback are blocked
    monkeypatch.setenv("SSRF_ALLOW_PRIVATE_NETWORKS", "false")
    get_settings.cache_clear()
    try:
        with pytest.raises(SSRFBlockedError):
            validate_target_host("127.0.0.1")
        with pytest.raises(SSRFBlockedError):
            validate_target_host("10.0.0.15")
    finally:
        monkeypatch.setenv("SSRF_ALLOW_PRIVATE_NETWORKS", "true")
        get_settings.cache_clear()
