import httpx
import pytest
import respx

from app.core.exceptions import SuapTokenRejectedError, SuapUnavailableError
from app.integrations.suap.client import SuapClient
from tests.conftest import SUAP_BASE_URL

URL = f"{SUAP_BASE_URL}/api/ensino/disciplinas/2027.1/"
PERIODS_URL = f"{SUAP_BASE_URL}/api/ensino/periodos/"
DIARIES_URL = f"{SUAP_BASE_URL}/api/ensino/diarios/2026.2/"


def item(sigla="GRAD.0001", nome="DISCIPLINA A", aulas=72, faltas=4, freq=89):
    return {"descricao": nome, "sigla": sigla, "ch_total_aula": aulas, "qtd_faltas": faltas, "frequencia": freq}


def page(results, next_url=None):
    return httpx.Response(200, json={"results": results, "count": len(results), "next": next_url, "previous": None})


@pytest.fixture
def suap(settings) -> SuapClient:
    return SuapClient(settings)


@respx.mock
async def test_envia_bearer_token_e_pagina(suap):
    route = respx.get(URL).mock(return_value=page([item()]))

    result = await suap.list_disciplines("TOKEN123", "2027.1")

    assert [d.sigla for d in result] == ["GRAD.0001"]
    request = route.calls.last.request
    assert request.headers["authorization"] == "Bearer TOKEN123"
    assert request.url.params["page"] == "1"


@respx.mock
async def test_percorre_todas_as_paginas_ate_next_ser_nulo(suap):
    route = respx.get(URL).mock(
        side_effect=[
            page([item("A", "Disc A")], next_url=f"{URL}?page=2"),
            page([item("B", "Disc B")], next_url=f"{URL}?page=3"),
            page([item("C", "Disc C")], next_url=None),
        ]
    )

    result = await suap.list_disciplines("T", "2027.1")

    assert [d.sigla for d in result] == ["A", "B", "C"]
    assert [c.request.url.params["page"] for c in route.calls] == ["1", "2", "3"]


@respx.mock
async def test_lista_vazia_e_um_resultado_valido(suap):
    respx.get(URL).mock(return_value=page([]))
    assert await suap.list_disciplines("T", "2027.1") == []


@respx.mock
async def test_token_recusado_pelo_suap(suap):
    respx.get(URL).mock(return_value=httpx.Response(401, json={"detail": "token inválido"}))
    with pytest.raises(SuapTokenRejectedError):
        await suap.list_disciplines("T", "2027.1")


@respx.mock
async def test_erro_5xx_vira_indisponibilidade_com_mensagem_academica(suap):
    respx.get(URL).mock(return_value=httpx.Response(502))
    with pytest.raises(SuapUnavailableError) as exc:
        await suap.list_disciplines("T", "2027.1")
    assert "consulta acadêmica" in exc.value.message


@respx.mock
async def test_falha_de_rede_com_retry_e_depois_erro(suap):
    route = respx.get(URL).mock(side_effect=httpx.ConnectError("fora"))
    with pytest.raises(SuapUnavailableError) as exc:
        await suap.list_disciplines("T", "2027.1")
    assert route.call_count == 2  # SUAP_MAX_RETRIES=1 nos testes
    assert "consulta acadêmica" in exc.value.message


@respx.mock
async def test_resposta_fora_do_formato(suap):
    respx.get(URL).mock(return_value=httpx.Response(200, json={"foo": "bar"}))
    with pytest.raises(SuapUnavailableError):
        await suap.list_disciplines("T", "2027.1")


@respx.mock
async def test_paginacao_nao_e_infinita(suap):
    route = respx.get(URL).mock(return_value=page([item()], next_url=f"{URL}?page=999"))
    result = await suap.list_disciplines("T", "2027.1")
    assert route.call_count == 50
    assert len(result) == 50


@respx.mock
async def test_list_periods_percorre_todas_as_paginas_com_next(suap):
    route = respx.get(PERIODS_URL).mock(
        side_effect=[
            page(
                [{"id": 267267, "semestre": "2026.2"}, {"id": 262572, "semestre": "2026.1"}],
                next_url=f"{PERIODS_URL}?page=2",
            ),
            page(
                [{"id": 250001, "semestre": "2025.2"}],
                next_url=None,
            ),
        ]
    )

    result = await suap.list_periods("TOKEN123")

    assert [p.semestre for p in result] == ["2026.2", "2026.1", "2025.2"]
    assert [c.request.url.params["page"] for c in route.calls] == ["1", "2"]
    assert route.calls.last.request.headers["authorization"] == "Bearer TOKEN123"


@respx.mock
async def test_list_periods_token_recusado_e_erros(suap):
    respx.get(PERIODS_URL).mock(return_value=httpx.Response(401))
    with pytest.raises(SuapTokenRejectedError):
        await suap.list_periods("T")

    respx.get(PERIODS_URL).mock(return_value=httpx.Response(502))
    with pytest.raises(SuapUnavailableError):
        await suap.list_periods("T")

    respx.get(PERIODS_URL).mock(return_value=httpx.Response(200, json={"foo": "bar"}))
    with pytest.raises(SuapUnavailableError):
        await suap.list_periods("T")


@respx.mock
async def test_list_diaries_pagina_e_usa_semestre_completo(suap):
    def diary(sigla, dia, horario):
        return {
            "disciplina": {"descricao": f"Disc {sigla}", "sigla": sigla},
            "professores": [{"nome": "Prof X"}],
            "horarios": [{"dia": dia, "horario": horario}],
            "local": {"sala": "Sala 1"},
        }

    route = respx.get(DIARIES_URL).mock(
        side_effect=[
            page([diary("A", "Segunda", "08:00 - 09:40")], next_url=f"{DIARIES_URL}?page=2"),
            page([diary("B", "Terça", "10:00 - 11:40")], next_url=None),
        ]
    )

    result = await suap.list_diaries("TOKEN123", "2026.2")

    assert [d.sigla for d in result] == ["A", "B"]
    assert [c.request.url.params["page"] for c in route.calls] == ["1", "2"]
    assert route.calls.last.request.headers["authorization"] == "Bearer TOKEN123"


@respx.mock
async def test_list_diaries_token_recusado_e_erros(suap):
    respx.get(DIARIES_URL).mock(return_value=httpx.Response(401))
    with pytest.raises(SuapTokenRejectedError):
        await suap.list_diaries("T", "2026.2")

    respx.get(DIARIES_URL).mock(return_value=httpx.Response(500))
    with pytest.raises(SuapUnavailableError):
        await suap.list_diaries("T", "2026.2")

    respx.get(DIARIES_URL).mock(return_value=httpx.Response(200, json={"foo": "bar"}))
    with pytest.raises(SuapUnavailableError):
        await suap.list_diaries("T", "2026.2")
