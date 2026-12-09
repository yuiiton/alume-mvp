"""Contratos de entrada e saída para gestão da chave de API do Gemini."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class SaveApiKeyRequest(BaseModel):
    api_key: str = Field(min_length=20, max_length=256)

    @field_validator("api_key")
    @classmethod
    def _validar_formato(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 20 or any(ch.isspace() for ch in cleaned):
            raise ValueError("Chave de API em formato inválido.")
        return cleaned


class ApiKeyStatusResponse(BaseModel):
    configured: bool
    masked_key: str | None = None
    updated_at: datetime | None = None
