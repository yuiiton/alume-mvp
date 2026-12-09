"""Fixtures globais e mocks."""

import os
import time

os.environ.setdefault("JWT_SECRET", "segredo-de-testes-com-mais-de-32-caracteres!!")
os.environ.setdefault("COOKIE_SECURE", "true")
os.environ.setdefault("ALLOWED_ORIGINS", '["http://localhost:5500"]')
os.environ.setdefault("SUAP_MAX_RETRIES", "1")

import jwt
import pytest
from fakeredis import FakeAsyncRedis
from httpx import ASGITransport, AsyncClient

from app.auth.jwt import issue_alume_jwt
from app.auth.session import SessionStore
from app.core.config import Settings, get_settings
from app.core.redis import get_redis
from app.main import create_app

ORIGIN = "http://localhost:5500"
SUAP_BASE_URL = "https://suap.ifs.edu.br"
SESSION_MATRICULA = "202700000001"


@pytest.fixture
def settings() -> Settings:
    return Settings()


@pytest.fixture
async def redis():
    client = FakeAsyncRedis(decode_responses=True)
    yield client
    await client.aclose()


@pytest.fixture
def store(redis) -> SessionStore:
    return SessionStore(redis)


@pytest.fixture
def app(redis, settings):
    application = create_app()
    application.dependency_overrides[get_redis] = lambda: redis
    application.dependency_overrides[get_settings] = lambda: settings
    return application


@pytest.fixture
async def client(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver") as c:
        yield c


SESSION_SID = "sid-de-teste"


@pytest.fixture
async def auth_client(client, store, settings):
    """Cliente já autenticado: sessão criada no Redis falso e cookie com o JWT do Alume."""
    await store.create(SESSION_SID, SESSION_MATRICULA, "token-suap-fake", 3600)
    token = issue_alume_jwt(SESSION_SID, int(time.time()) + 3600, settings)
    client.cookies.set(settings.cookie_name, token)
    return client


def make_suap_access_token(expires_in: int = 3600) -> str:
    """Gera um JWT fictício no formato do access token do SUAP."""
    return jwt.encode({"exp": int(time.time()) + expires_in, "user_id": 1}, "chave-do-suap-fake-com-mais-de-32-caracteres", algorithm="HS256")
