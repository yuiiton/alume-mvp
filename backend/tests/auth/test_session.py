import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.auth.session import SessionStore, generate_sid
from app.core.exceptions import SessionServiceUnavailableError


def test_sid_e_unico_e_longo():
    sids = {generate_sid() for _ in range(100)}
    assert len(sids) == 100
    assert all(len(s) >= 40 for s in sids)


async def test_cria_e_recupera_sessao_com_ttl(store, redis):
    await store.create("sid1", "202700000001", "token-suap", ttl_seconds=300)

    session = await store.get("sid1")

    assert session is not None
    assert session.sid == "sid1"
    assert session.matricula == "202700000001"
    assert session.suap_access_token == "token-suap"
    ttl = await redis.ttl("alume:session:sid1")
    assert 0 < ttl <= 300


async def test_sessao_inexistente_retorna_none(store):
    assert await store.get("nao-existe") is None


async def test_remove_sessao(store):
    await store.create("sid1", "202700000001", "token-suap", ttl_seconds=300)
    await store.delete("sid1")
    assert await store.get("sid1") is None


async def test_remover_sessao_inexistente_nao_e_erro(store):
    await store.delete("nao-existe")


async def test_registro_corrompido_e_tratado_como_sessao_inexistente(store, redis):
    await redis.set("alume:session:sid1", "{nao-e-json")
    assert await store.get("sid1") is None

    await redis.set("alume:session:sid2", '{"suap_access_token": "t"}')
    assert await store.get("sid2") is None


class _RedisQuebrado:
    async def set(self, *a, **k):
        raise RedisConnectionError("fora do ar")

    async def get(self, *a, **k):
        raise RedisConnectionError("fora do ar")

    async def delete(self, *a, **k):
        raise RedisConnectionError("fora do ar")


async def test_redis_indisponivel_vira_erro_de_dominio():
    store = SessionStore(_RedisQuebrado())
    with pytest.raises(SessionServiceUnavailableError):
        await store.create("sid1", "202700000001", "t", 60)
    with pytest.raises(SessionServiceUnavailableError):
        await store.get("sid1")
    with pytest.raises(SessionServiceUnavailableError):
        await store.delete("sid1")
