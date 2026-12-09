"""Contratos de entrada e saída do domínio de autenticação."""

from dataclasses import dataclass

from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    # O username do SUAP é o número de matrícula do estudante.
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("username")
    @classmethod
    def _limpar_username(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("username vazio")
        return value


class LoginResponse(BaseModel):
    authenticated: bool = True


@dataclass(frozen=True)
class SessionUsuario:
    """Sessão ativa recuperada do Redis. Nunca é serializada para o frontend."""

    sid: str
    matricula: str
    suap_access_token: str
