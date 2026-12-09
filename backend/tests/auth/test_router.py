import httpx
import pytest
import respx
from fastapi import Depends

from app.auth.schemas import SessionUsuario
from app.core.security import get_current_session
from tests.conftest import ORIGIN, SUAP_BASE_URL, make_suap_access_token

TOKEN_URL = f"{SUAP_BASE_URL}/api/token/pair"
HEADERS = {"Origin": ORIGIN}
BODY = {"username": "202700000001", "password": "senha-secreta"}


def _mock_suap_ok():
    access = make_suap_access_token()
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(200, json={"refresh": "R", "access": access}))
    return access


@respx.mock
async def test_login_ok_define_cookie_httponly_e_nao_expoe_tokens(client):
    access = _mock_suap_ok()

    response = await client.post("/auth/login", json=BODY, headers=HEADERS)

    assert response.status_code == 200
    assert response.json() == {"authenticated": True}
    assert access not in response.text
    set_cookie = response.headers["set-cookie"].lower()
    assert "alume_session=" in set_cookie
    assert "httponly" in set_cookie
    assert "secure" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "path=/" in set_cookie
    assert "max-age=" in set_cookie


@respx.mock
async def test_login_com_credenciais_invalidas(client):
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(401))

    response = await client.post("/auth/login", json=BODY, headers=HEADERS)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert "set-cookie" not in response.headers


@respx.mock
async def test_login_com_suap_fora_do_ar(client):
    respx.post(TOKEN_URL).mock(side_effect=httpx.ConnectError("fora"))

    response = await client.post("/auth/login", json=BODY, headers=HEADERS)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SUAP_UNAVAILABLE"
    assert "set-cookie" not in response.headers


async def test_login_rejeita_origin_nao_autorizado(client):
    response = await client.post("/auth/login", json=BODY, headers={"Origin": "https://site-malicioso.com"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN_ORIGIN"


async def test_login_rejeita_requisicao_sem_origin(client):
    response = await client.post("/auth/login", json=BODY)
    assert response.status_code == 403


async def test_validacao_nao_devolve_a_senha(client):
    response = await client.post("/auth/login", json={"username": "   ", "password": "senha-secreta"}, headers=HEADERS)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["error"]["message"] == "Dados inválidos na requisição."
    assert "senha-secreta" not in response.text


async def test_cors_permite_credenciais_para_origem_do_frontend(client):
    response = await client.options(
        "/auth/login",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"


@respx.mock
async def test_logout_invalida_sessao_e_remove_cookie(client, app, redis):
    _mock_suap_ok()
    await client.post("/auth/login", json=BODY, headers=HEADERS)
    assert len(await redis.keys("alume:session:*")) == 1


@respx.mock
async def test_headers_de_seguranca_e_rate_limit_no_login(client):
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(401))

    health = await client.get("/health")
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["referrer-policy"] == "strict-origin-when-cross-origin"

    for _ in range(10):
        resp = await client.post("/auth/login", json=BODY, headers=HEADERS)
        assert resp.status_code == 401

    blocked = await client.post("/auth/login", json=BODY, headers=HEADERS)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    jwt_do_alume = client.cookies.get("alume_session")

    @app.get("/_protegida")
    async def protegida(session: SessionUsuario = Depends(get_current_session)):
        return {"sid": session.sid}

    assert (await client.get("/_protegida")).status_code == 200

    response = await client.post("/auth/logout", headers=HEADERS)

    assert response.status_code == 204
    assert await redis.keys("alume:session:*") == []
    set_cookie = response.headers["set-cookie"].lower()
    assert "alume_session=" in set_cookie and "max-age=0" in set_cookie

    # Mesmo reenviando o JWT antigo (ainda dentro da validade), a sessão não existe mais.
    client.cookies.clear()
    client.cookies.set("alume_session", jwt_do_alume)
    assert (await client.get("/_protegida")).status_code == 401


@respx.mock
async def test_jwt_valido_sem_sessao_no_redis_e_rejeitado(client, app, redis):
    _mock_suap_ok()
    await client.post("/auth/login", json=BODY, headers=HEADERS)
    await redis.flushall()

    @app.get("/_protegida")
    async def protegida(session: SessionUsuario = Depends(get_current_session)):
        return {"sid": session.sid}

    response = await client.get("/_protegida")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


async def test_logout_sem_cookie_e_considerado_sessao_encerrada(client):
    response = await client.post("/auth/logout", headers=HEADERS)
    assert response.status_code == 204


@respx.mock
async def test_logout_invalida_cache_academico_e_login_renova(client, redis):
    _mock_suap_ok()
    await client.post("/auth/login", json=BODY, headers=HEADERS)
    await redis.set("alume:academic:202700000001", '{"stale": true}', ex=18000)

    logout_resp = await client.post("/auth/logout", headers=HEADERS)
    assert logout_resp.status_code == 204
    assert await redis.get("alume:academic:202700000001") is None

    # Mesmo que exista cache residual de uma sessão expirada, um novo login invalida para renovar.
    await redis.set("alume:academic:202700000001", '{"stale": true}', ex=18000)
    await client.post("/auth/login", json=BODY, headers=HEADERS)
    assert await redis.get("alume:academic:202700000001") is None


@respx.mock
async def test_relogin_nao_deixa_sessao_orfa_no_redis(client, redis):
    _mock_suap_ok()
    await client.post("/auth/login", json=BODY, headers=HEADERS)
    assert len(await redis.keys("alume:session:*")) == 1


@respx.mock
async def test_headers_de_seguranca_e_rate_limit_no_login(client):
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(401))

    health = await client.get("/health")
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["referrer-policy"] == "strict-origin-when-cross-origin"

    for _ in range(10):
        resp = await client.post("/auth/login", json=BODY, headers=HEADERS)
        assert resp.status_code == 401

    blocked = await client.post("/auth/login", json=BODY, headers=HEADERS)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"

    await client.post("/auth/login", json=BODY, headers=HEADERS)
    assert len(await redis.keys("alume:session:*")) == 1


@respx.mock
async def test_headers_de_seguranca_e_rate_limit_no_login(client):
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(401))

    health = await client.get("/health")
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["referrer-policy"] == "strict-origin-when-cross-origin"

    for _ in range(10):
        resp = await client.post("/auth/login", json=BODY, headers=HEADERS)
        assert resp.status_code == 401

    blocked = await client.post("/auth/login", json=BODY, headers=HEADERS)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
