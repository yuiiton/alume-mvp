"""Conexão com o Redis (armazenamento temporário de sessões)."""

from redis.asyncio import Redis

from app.core.config import get_settings

_client: Redis | None = None


def get_redis() -> Redis:
    """Dependência do FastAPI: devolve o cliente Redis compartilhado pelo processo.

    A conexão só é de fato aberta no primeiro comando. Se o Redis estiver fora do ar,
    o erro aparece nas operações de sessão/cache, que o traduzem para um erro de domínio.
    """
    global _client
    if _client is None:
        _client = Redis.from_url(
            get_settings().redis_url,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3,
        )
    return _client


async def close_redis() -> None:
    """Encerra o cliente Redis compartilhado no shutdown da aplicação."""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
