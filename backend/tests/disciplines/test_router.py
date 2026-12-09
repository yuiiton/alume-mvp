import httpx
import respx

from tests.conftest import ORIGIN, SESSION_MATRICULA, SESSION_SID, SUAP_BASE_URL

PERIODS_URL = f"{SUAP_BASE_URL}/api/ensino/periodos/"
URL = f"{SUAP_BASE_URL}/api/ensino/disciplinas/2027.1/"


def item(sigla, nome, aulas, faltas, freq, cumpridas=36):
    return {
        "descricao": nome,
        "sigla": sigla,
        "ch_total_aula": aulas,
        "ch_cumprida_aula": cumpridas,
        "qtd_faltas": faltas,
        "frequencia": freq,
    }


def suap_periods_page(*items):
    return httpx.Response(200, json={"results": list(items), "count": len(items), "next": None, "previous": None})


def mock_periods_2027_1():
    return respx.get(PERIODS_URL).mock(
        return_value=suap_periods_page(
            {"id": 270001, "semestre": "2027.1"},
            {"id": 267267, "semestre": "2026.2"},
        )
    )


def suap_page(*items):
    return httpx.Response(200, json={"results": list(items), "count": len(items), "next": None, "previous": None})


# Q=72 L=18 F=4 -> 22%: estável | Q=54 L=13 F=8 -> 62%: em risco | Q=60 L=15 F=14 -> 93%: crítico
TRES = (
    item("GRAD.0001", "Lógica de programação", 72, 4, 92),
    item("GRAD.0002", "Administração", 54, 8, 85),
    item("GRAD.0003", "Banco de dados", 60, 14, 76),
)


async def test_exige_sessao(client):
    response = await client.get("/disciplines")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


async def test_exige_sessao_tambem_no_detalhe(client):
    assert (await client.get("/disciplines/GRAD.0001")).status_code == 401


@respx.mock
async def test_lista_com_indicadores_ordenada_do_maior_para_o_menor_risco(auth_client):
    mock_periods_2027_1()
    route = respx.get(URL).mock(return_value=suap_page(*TRES))

    response = await auth_client.get("/disciplines")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["periodo"] == {"ano": 2027, "periodo": 1, "codigo": "2027.1"}
    assert body["total_disciplinas"] == 3
    assert body["frequencia_geral"] == 84.3
    assert [d["sigla"] for d in body["disciplinas"]] == ["GRAD.0003", "GRAD.0002", "GRAD.0001"]
    assert [d["risco"] for d in body["disciplinas"]] == ["critico", "em_risco", "estavel"]

    critica = body["disciplinas"][0]
    assert critica["limite_faltas"] == 15
    assert critica["faltas_restantes"] == 1
    assert critica["aulas_cumpridas"] == 36
    assert critica["frequencia"] == 76.0
    # o token do SUAP foi usado na chamada, mas nunca aparece na resposta
    assert route.calls.last.request.headers["authorization"] == "Bearer token-suap-fake"
    assert "token-suap-fake" not in response.text


@respx.mock
async def test_nenhuma_disciplina(auth_client):
    mock_periods_2027_1()
    respx.get(URL).mock(return_value=suap_page())
    body = (await auth_client.get("/disciplines")).json()
    assert body["total_disciplinas"] == 0
    assert body["disciplinas"] == []
    assert body["frequencia_geral"] is None


@respx.mock
async def test_nenhum_periodo_retornado_pelo_suap_gera_503(auth_client):
    respx.get(PERIODS_URL).mock(return_value=suap_periods_page())
    response = await auth_client.get("/disciplines")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SUAP_UNAVAILABLE"


@respx.mock
async def test_detalhe_da_disciplina(auth_client):
    mock_periods_2027_1()
    respx.get(URL).mock(return_value=suap_page(*TRES))

    response = await auth_client.get("/disciplines/GRAD.0001")

    assert response.status_code == 200
    body = response.json()
    assert body["nome"] == "Lógica de programação"
    assert body["total_aulas"] == 72
    assert body["aulas_cumpridas"] == 36
    assert body["faltas"] == 4
    assert body["limite_faltas"] == 18
    assert body["faltas_restantes"] == 14


@respx.mock
async def test_detalhe_de_disciplina_inexistente(auth_client):
    mock_periods_2027_1()
    respx.get(URL).mock(return_value=suap_page(*TRES))

    response = await auth_client.get("/disciplines/NAO.EXISTE")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "DISCIPLINE_NOT_FOUND"


@respx.mock
async def test_suap_fora_do_ar(auth_client):
    mock_periods_2027_1()
    respx.get(URL).mock(side_effect=httpx.ConnectError("fora"))

    response = await auth_client.get("/disciplines")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SUAP_UNAVAILABLE"
    assert "consulta acadêmica" in response.json()["error"]["message"]


@respx.mock
async def test_suap_recusa_o_token_e_a_sessao_e_encerrada(auth_client, store):
    respx.get(PERIODS_URL).mock(return_value=httpx.Response(401))

    response = await auth_client.get("/disciplines")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert await store.get(SESSION_SID) is None  # sessão removida do Redis


@respx.mock
async def test_cors_expoe_a_resposta_ao_frontend(auth_client):
    mock_periods_2027_1()
    respx.get(URL).mock(return_value=suap_page(*TRES))

    response = await auth_client.get("/disciplines", headers={"Origin": "http://localhost:5500"})

    assert response.headers["access-control-allow-origin"] == "http://localhost:5500"
    assert response.headers["access-control-allow-credentials"] == "true"


@respx.mock
async def test_segunda_consulta_e_detalhe_usam_cache_redis_sem_rechamar_suap(auth_client, redis):
    periods_route = mock_periods_2027_1()
    disciplines_route = respx.get(URL).mock(return_value=suap_page(*TRES))

    first = await auth_client.get("/disciplines")
    second = await auth_client.get("/disciplines")
    detail = await auth_client.get("/disciplines/GRAD.0001")

    assert first.status_code == 200
    assert second.status_code == 200
    assert detail.status_code == 200
    assert periods_route.call_count == 1
    assert disciplines_route.call_count == 1
    assert await redis.exists(f"alume:academic:{SESSION_MATRICULA}") == 1


@respx.mock
async def test_sync_forca_nova_consulta_ao_suap_e_atualiza_cache(auth_client):
    periods_route = mock_periods_2027_1()
    disciplines_route = respx.get(URL).mock(
        side_effect=[
            suap_page(*TRES),
            suap_page(item("GRAD.0001", "Lógica de programação", 72, 10, 72)),
        ]
    )

    first = await auth_client.get("/disciplines")
    assert first.json()["disciplinas"][2]["faltas"] == 4

    synced = await auth_client.post("/disciplines/sync", headers={"Origin": ORIGIN})
    assert synced.status_code == 200
    assert periods_route.call_count == 2
    assert disciplines_route.call_count == 2
    assert synced.json()["disciplinas"][0]["faltas"] == 10

    # Próxima leitura já vem com o dado atualizado do cache
    cached = await auth_client.get("/disciplines")
    assert cached.json()["disciplinas"][0]["faltas"] == 10
    assert disciplines_route.call_count == 2


async def test_sync_exige_sessao_e_origin_valido(client, auth_client):
    assert (await client.post("/disciplines/sync", headers={"Origin": ORIGIN})).status_code == 401
    assert (await auth_client.post("/disciplines/sync")).status_code == 403
