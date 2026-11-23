from typing import List

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import get_settings


class EncryptionError(Exception):
    """Raised when credential encryption or decryption fails."""


class CredentialEncryptor:
    """Authenticated symmetric encryption wrapper supporting Fernet key rotation."""

    def __init__(self, keys: List[str]) -> None:
        if not keys:
            raise EncryptionError("At least one Fernet encryption key is required")
        try:
            fernets = [Fernet(key.encode("utf-8")) for key in keys]
        except Exception as exc:
            raise EncryptionError("Invalid Fernet encryption key format") from exc
        self._cipher = MultiFernet(fernets)

    def encrypt(self, plaintext: str) -> str:
        if plaintext is None:
            raise EncryptionError("Cannot encrypt empty payload")
        token = self._cipher.encrypt(plaintext.encode("utf-8"))
        return token.decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        try:
            raw = self._cipher.decrypt(ciphertext.encode("utf-8"))
            return raw.decode("utf-8")
        except InvalidToken as exc:
            raise EncryptionError("Failed to decrypt stored database credential") from exc

    def rotate(self, ciphertext: str) -> str:
        """Re-encrypt an existing token using the current primary Fernet key."""
        try:
            rotated = self._cipher.rotate(ciphertext.encode("utf-8"))
            return rotated.decode("utf-8")
        except InvalidToken as exc:
            raise EncryptionError("Failed to rotate stored database credential") from exc


def get_encryptor() -> CredentialEncryptor:
    settings = get_settings()
    return CredentialEncryptor(settings.encryption_key_list)
