"""Fernet symmetric encryption helper for OAuth tokens stored at rest."""

from __future__ import annotations

from django.conf import settings


class TokenEncryptionError(Exception):
    """Raised when GBP_TOKEN_ENCRYPTION_KEY is missing or invalid."""


class TokenCipher:
    """Encrypts and decrypts OAuth tokens using a separately managed Fernet key."""

    @staticmethod
    def _get_fernet():
        key = getattr(settings, 'GBP_TOKEN_ENCRYPTION_KEY', '') or ''
        if not key:
            raise TokenEncryptionError(
                'GBP_TOKEN_ENCRYPTION_KEY is not configured. Generate a Fernet key and set it in .env.'
            )
        from cryptography.fernet import Fernet

        try:
            return Fernet(key.encode('utf-8'))
        except Exception as exc:
            raise TokenEncryptionError('GBP_TOKEN_ENCRYPTION_KEY is invalid.') from exc

    @classmethod
    def encrypt(cls, plaintext: str) -> str:
        if not plaintext:
            return ''
        fernet = cls._get_fernet()
        return fernet.encrypt(plaintext.encode('utf-8')).decode('utf-8')

    @classmethod
    def decrypt(cls, ciphertext: str) -> str:
        if not ciphertext:
            return ''
        fernet = cls._get_fernet()
        try:
            return fernet.decrypt(ciphertext.encode('utf-8')).decode('utf-8')
        except Exception as exc:
            raise TokenEncryptionError('Failed to decrypt stored OAuth token.') from exc
