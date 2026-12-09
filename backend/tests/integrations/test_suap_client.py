import httpx
import pytest
import respx

from app.core.config import Settings
from app.core.exceptions import InvalidCredentialsError, SuapUnavailableError
from app.integrations.suap.client import SuapClient
from tests.conftest import SUAP_BASE_URL

TOKEN_URL = f"{SUAP_BASE_URL}/api/token/pair"


@pytest.fixture
def client(settings: Settings) -> SuapClient:
    return SuapClient(settings)  # SUAP_MAX_RETRIES=1 nos testes (2 tentativas)


@respx.mock
async def test_descarta_refresh_token(client):
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(200, json={"username": "1", "refresh": "R", "access": "A"}))
    result = await client.authenticate("1", "s")
    assert result.access_token == "A"
    assert not hasattr(result, "refresh_token")


@respx.mock
async def test_faz_retry_em_falha_de_rede_e_se_recupera(client):
    route = respx.post(TOKEN_URL).mock(
        side_effect=[httpx.ConnectTimeout("lento"), httpx.Response(200, json={"access": "A"})]
    )
    result = await client.authenticate("1", "s")
    assert result.access_token == "A"
    assert route.call_count == 2


@respx.mock
async def test_esgota_retries_e_levanta_erro(client):
    route = respx.post(TOKEN_URL).mock(side_effect=httpx.ConnectError("fora"))
    with pytest.raises(SuapUnavailableError):
        await client.authenticate("1", "s")
    assert route.call_count == 2


@respx.mock
async def test_nao_faz_retry_em_credenciais_invalidas(client):
    route = respx.post(TOKEN_URL).mock(return_value=httpx.Response(401))
    with pytest.raises(InvalidCredentialsError):
        await client.authenticate("1", "s")
    assert route.call_count == 1
