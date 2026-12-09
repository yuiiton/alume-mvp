"""Criptografia autenticada (Fernet) e mascaramento da chave de API do Gemini."""

import base64
import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import Settings


class InvalidEncryptedApiKeyError(Exception):
    """Chave criptografada corrompida ou incompatível com o segredo atual."""


def _build_fernet(settings: Settings) -> Fernet:
    if settings.api_key_encryption_secret:
        digest = hashlib.sha256(settings.api_key_encryption_secret.encode("utf-8")).digest()
    else:
        digest = hmac.new(
            settings.jwt_secret.encode("utf-8"),
            b"alume:gemini-api-key:v1",
            hashlib.sha256,
        ).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_api_key(plain_key: str, settings: Settings) -> str:
    return _build_fernet(settings).encrypt(plain_key.encode("utf-8")).decode("ascii")


def decrypt_api_key(ciphertext: str, settings: Settings) -> str:
    try:
        return _build_fernet(settings).decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise InvalidEncryptedApiKeyError("Não foi possível decifrar a chave de API.") from exc


def mask_api_key(plain_key: str) -> str:
    """Exibe apenas prefixo e sufixo da chave, sem expor o segredo."""
    if len(plain_key) < 12:
        return "••••••••"
    return f"{plain_key[:4]}••••{plain_key[-4:]}"
