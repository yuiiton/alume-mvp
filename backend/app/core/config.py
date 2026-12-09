"""Configurações da aplicação, lidas de variáveis de ambiente (ou do arquivo .env)."""

from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # SUAP
    suap_base_url: str = "https://suap.ifs.edu.br"
    suap_timeout_seconds: float = 10.0
    suap_max_retries: int = Field(default=2, ge=0, le=5)

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    academic_cache_ttl_seconds: int = Field(default=18_000, ge=60)  # 5 horas

    # JWT do Alume
    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"

    # Criptografia da chave de API do Gemini (opcional em dev: deriva de jwt_secret se ausente)
    api_key_encryption_secret: str | None = Field(default=None, min_length=32)

    # Google Gemini (Assistente IA)
    gemini_base_url: str = "https://generativelanguage.googleapis.com"
    gemini_model: str = "gemini-flash-lite-latest"
    gemini_timeout_seconds: float = 30.0

    # Cookie da sessão
    cookie_name: str = "alume_session"
    cookie_secure: bool = True

    # CORS e validação de Origin
    allowed_origins: list[str] = ["http://localhost:5500"]

    # Rate limit de login (falhas por IP+matrícula e teto de rajada por IP para redes compartilhadas)
    login_rate_limit_max_attempts: int = Field(default=10, ge=1)
    login_ip_fail_limit_max_attempts: int = Field(default=30, ge=1)
    login_ip_burst_limit_max_attempts: int = Field(default=120, ge=1)
    login_rate_limit_window_seconds: int = Field(default=60, ge=1)

    # Fuso horário usado para decidir o período letivo a partir da data da requisição
    app_timezone: str = "America/Maceio"

    # Matrícula autorizada a visualizar o painel resumido de insights do feedback (MVP)
    feedback_admin_matricula: str = "202610030024"

    @field_validator("app_timezone")
    @classmethod
    def _validar_fuso(cls, value: str) -> str:
        ZoneInfo(value)  # levanta erro na partida se o fuso não existir
        return value

    @field_validator("suap_base_url", "gemini_base_url")
    @classmethod
    def _remove_barra_final(cls, value: str) -> str:
        return value.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
