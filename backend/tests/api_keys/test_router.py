from tests.conftest import ORIGIN, SESSION_MATRICULA

SAMPLE_KEY = "AIzaSyD-ChaveSecretaGeminiExemplo123456789"


async def test_api_key_exige_sessao(client):
    assert (await client.get("/api-key")).status_code == 401
    assert (
        await client.put("/api-key", json={"api_key": SAMPLE_KEY}, headers={"Origin": ORIGIN})
    ).status_code == 401
    assert (await client.delete("/api-key", headers={"Origin": ORIGIN})).status_code == 401


async def test_api_key_exige_origin_em_mutacoes(auth_client):
    assert (await auth_client.put("/api-key", json={"api_key": SAMPLE_KEY})).status_code == 403
    assert (await auth_client.delete("/api-key")).status_code == 403


async def test_salva_consulta_e_apaga_chave_sem_ttl_e_sem_vazar_texto_plano(auth_client, redis):
    initial = await auth_client.get("/api-key")
    assert initial.status_code == 200
    assert initial.json() == {"configured": False, "masked_key": None, "updated_at": None}

    saved = await auth_client.put(
        "/api-key",
        json={"api_key": SAMPLE_KEY},
        headers={"Origin": ORIGIN},
    )
    assert saved.status_code == 200
    assert saved.headers["cache-control"] == "no-store"
    assert SAMPLE_KEY not in saved.text
    body = saved.json()
    assert body["configured"] is True
    assert body["masked_key"] == "AIza••••6789"
    assert body["updated_at"] is not None

    # No Redis, a chave fica criptografada e sem prazo de expiração (ttl == -1).
    redis_key = f"alume:apikey:{SESSION_MATRICULA}"
    raw_stored = await redis.get(redis_key)
    assert raw_stored is not None
    assert SAMPLE_KEY not in raw_stored
    assert await redis.ttl(redis_key) == -1

    # Nova consulta confirma persistência e mascaramento
    fetched = await auth_client.get("/api-key")
    assert fetched.status_code == 200
    assert SAMPLE_KEY not in fetched.text
    assert fetched.json()["configured"] is True
    assert fetched.json()["masked_key"] == "AIza••••6789"

    # Logout NÃO apaga a chave de API do usuário
    await auth_client.post("/auth/logout", headers={"Origin": ORIGIN})
    assert await redis.get(redis_key) is not None


async def test_remove_chave_de_api_e_idempotente(auth_client, redis):
    await auth_client.put("/api-key", json={"api_key": SAMPLE_KEY}, headers={"Origin": ORIGIN})
    assert await redis.exists(f"alume:apikey:{SESSION_MATRICULA}") == 1

    deleted = await auth_client.delete("/api-key", headers={"Origin": ORIGIN})
    assert deleted.status_code == 204
    assert await redis.exists(f"alume:apikey:{SESSION_MATRICULA}") == 0

    status = await auth_client.get("/api-key")
    assert status.json()["configured"] is False

    # Apagar novamente quando já não existe continua retornando 204
    assert (await auth_client.delete("/api-key", headers={"Origin": ORIGIN})).status_code == 204


async def test_validacao_nao_vaza_chave_invalida(auth_client):
    short = "AIza-curta"
    resp = await auth_client.put("/api-key", json={"api_key": short}, headers={"Origin": ORIGIN})
    assert resp.status_code == 422
    assert short not in resp.text

    with_space = "AIzaSyD-Chave Com Espaco 1234567890"
    resp2 = await auth_client.put(
        "/api-key", json={"api_key": with_space}, headers={"Origin": ORIGIN}
    )
    assert resp2.status_code == 422
    assert with_space not in resp2.text
