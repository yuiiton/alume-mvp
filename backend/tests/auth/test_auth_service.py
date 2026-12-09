import httpx
import pytest
import respx

from app.auth.jwt import decode_alume_jwt
from app.auth.service import AuthService
from app.auth.session import SessionStore
from app.core.exceptions import (
    InvalidCredentialsError,
    SessionServiceUnavailableError,
    SuapUnavailableError,
)
from app.disciplines.cache import AcademicCacheStore
from app.integrations.suap.client import SuapClient
from tests.auth.test_session import _RedisQuebrado
from tests.conftest import SUAP_BASE_URL, make_suap_access_token

TOKEN_URL = f"{SUAP_BASE_URL}/api/token/pair"


@pytest.fixture
def service(settings, store, redis) -> AuthService:
    return AuthService(SuapClient(settings), store, settings, AcademicCacheStore(redis))


@respx.mock
async def test_login_com_sucesso_cria_sessao_e_emite_jwt(service, store, settings):
    access = make_suap_access_token(expires_in=3600)
    route = respx.post(TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"username": "202700000001", "refresh": "R", "access": access})
    )

    result = await service.login("202700000001", "senha")

    assert route.called
    assert route.calls.last.request.read() == b'{"username":"202700000001","password":"senha"}'
    claims = decode_alume_jwt(result.jwt, settings)
    session = await store.get(claims["sid"])
    assert session is not None
    assert session.matricula == "202700000001"
    assert session.suap_access_token == access
    assert 3590 <= result.ttl_seconds <= 3600
    # O JWT do Alume não carrega nenhum token do SUAP.
    assert access not in result.jwt


@respx.mock
async def test_relogin_remove_sessao_anterior(service, store, settings):
    access = make_suap_access_token(expires_in=3600)
    respx.post(TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"username": "202700000001", "refresh": "R", "access": access})
    )

    first = await service.login("202700000001", "senha")
    first_sid = decode_alume_jwt(first.jwt, settings)["sid"]

    second = await service.login("202700000001", "senha", previous_token=first.jwt)
    second_sid = decode_alume_jwt(second.jwt, settings)["sid"]

    assert first_sid != second_sid
    assert await store.get(first_sid) is None
    assert await store.get(second_sid) is not None


@respx.mock
async def test_credenciais_invalidas(service, redis):
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(401, json={"detail": "No active account"}))

    with pytest.raises(InvalidCredentialsError):
        await service.login("202700000001", "errada")

    assert await redis.keys("alume:session:*") == []


@respx.mock
async def test_suap_indisponivel_por_falha_de_rede(service):
    respx.post(TOKEN_URL).mock(side_effect=httpx.ConnectError("sem conexão"))
    with pytest.raises(SuapUnavailableError):
        await service.login("202700000001", "senha")


@respx.mock
async def test_suap_com_erro_5xx(service):
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(502))
    with pytest.raises(SuapUnavailableError):
        await service.login("202700000001", "senha")


@respx.mock
async def test_resposta_do_suap_sem_access(service):
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(200, json={"foo": "bar"}))
    with pytest.raises(SuapUnavailableError):
        await service.login("202700000001", "senha")


@respx.mock
async def test_token_do_suap_ja_expirado(service):
    access = make_suap_access_token(expires_in=-60)
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(200, json={"refresh": "R", "access": access}))
    with pytest.raises(SuapUnavailableError):
        await service.login("202700000001", "senha")


@respx.mock
async def test_redis_indisponivel_nao_emite_jwt(settings):
    access = make_suap_access_token()
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(200, json={"refresh": "R", "access": access}))
    service = AuthService(SuapClient(settings), SessionStore(_RedisQuebrado()), settings)

    with pytest.raises(SessionServiceUnavailableError):
        await service.login("202700000001", "senha")


@respx.mock
async def test_logout_remove_sessao_do_redis(service, store, settings):
    access = make_suap_access_token()
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(200, json={"refresh": "R", "access": access}))
    result = await service.login("202700000001", "senha")
    sid = decode_alume_jwt(result.jwt, settings)["sid"]

    await service.logout(result.jwt)

    assert await store.get(sid) is None


async def test_logout_com_jwt_invalido_ou_ausente_nao_falha(service):
    await service.logout(None)
    await service.logout("lixo")
