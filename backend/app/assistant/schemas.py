"""Contratos de entrada e saída do Assistente Inteligente de Frequência."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)

    @field_validator("content")
    @classmethod
    def _limpar_conteudo(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("mensagem vazia")
        return cleaned


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)

    @field_validator("message")
    @classmethod
    def _limpar_mensagem(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("mensagem vazia")
        return cleaned


class ChatResponse(BaseModel):
    reply: str
    tools_used: list[str] = []
