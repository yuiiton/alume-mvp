"""Orquestração do cadastro, consulta de status e remoção da chave de API do Gemini."""

import logging
from datetime import UTC, datetime

from app.api_keys.crypto import (
    InvalidEncryptedApiKeyError,
    decrypt_api_key,
    encrypt_api_key,
    mask_api_key,
)
from app.api_keys.schemas import ApiKeyStatusResponse
from app.api_keys.store import ApiKeyStore, StoredApiKey
from app.core.config import Settings

logger = logging.getLogger(__name__)


class ApiKeyService:
    def __init__(self, store: ApiKeyStore, settings: Settings) -> None:
        self._store = store
        self._settings = settings

    async def get_status(self, matricula: str) -> ApiKeyStatusResponse:
        """Retorna se a matrícula possui chave configurada e sua versão mascarada."""
        record = await self._store.get(matricula)
        if record is None:
            return ApiKeyStatusResponse(configured=False)

        try:
            plain_key = decrypt_api_key(record.encrypted_key, self._settings)
        except InvalidEncryptedApiKeyError:
            logger.warning("Chave de API no Redis ilegível com o segredo atual.")
            return ApiKeyStatusResponse(configured=False)

        return ApiKeyStatusResponse(
            configured=True,
            masked_key=mask_api_key(plain_key),
            updated_at=record.updated_at,
        )

    async def save(self, matricula: str, api_key: str) -> ApiKeyStatusResponse:
        """Criptografa e salva a chave de API do Gemini sem expiração."""
        now = datetime.now(UTC)
        encrypted = encrypt_api_key(api_key, self._settings)
        await self._store.save(
            matricula,
            StoredApiKey(encrypted_key=encrypted, updated_at=now),
        )
        return ApiKeyStatusResponse(
            configured=True,
            masked_key=mask_api_key(api_key),
            updated_at=now,
        )

    async def delete(self, matricula: str) -> None:
        """Apaga a chave de API associada à matrícula."""
        await self._store.delete(matricula)

    async def get_decrypted(self, matricula: str) -> str | None:
        """Uso exclusivo do backend (Assistente IA): devolve a chave em texto plano ou None."""
        record = await self._store.get(matricula)
        if record is None:
            return None
        try:
            return decrypt_api_key(record.encrypted_key, self._settings)
        except InvalidEncryptedApiKeyError:
            logger.warning("Chave de API no Redis ilegível ao tentar decifrar para o assistente.")
            return None
