import httpx
import respx

from tests.conftest import ORIGIN, SESSION_MATRICULA, SESSION_SID, SUAP_BASE_URL

PERIODS_URL = f"{SUAP_BASE_URL}/api/ensino/periodos/"
DISCIPLINES_URL = f"{SUAP_BASE_URL}/api/ensino/disciplinas/2026.2/"
DIARIES_URL = f"{SUAP_BASE_URL}/api/ensino/diarios/2026.2/"


def suap_page(*items):
    return httpx.Response(200, json={"results": list(items), "count": len(items), "next": None, "previous": None})


def mock_periods_2026_2():
    return respx.get(PERIODS_URL).mock(
        return_value=suap_page({"id": 267267, "semestre": "2026.2"}, {"id": 262572, "semestre": "2026.1"})
    )


def sample_diaries():
    return [
        {
            "id": 200001,
            "disciplina": {"id": 300001, "descricao": "Lógica de programação", "sigla": "GRAD.0001"},
            "professores": [{"nome": "Prof. A"}],
            "horarios": [
                {"dia": "Terça", "horario": "19:30 - 20:20"},
                {"dia": "Terça", "horario": "18:40 - 19:30"},
            ],
            "local": {"sala": "Lab 10"},
        },
        {
            "id": 200002,
            "disciplina": {"id": 300002, "descricao": "Administração", "sigla": "GRAD.0002"},
            "professores": [],
            "horarios": [{"dia": "Segunda", "horario": "18:00 - 18:40"}],
            "local": None,
        },
    ]


async def test_schedule_exige_sessao(client):
    response = await client.get("/schedule")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


@respx.mock
async def test_schedule_retorna_grade_ordenada_e_usa_cache_na_segunda_chamada(auth_client, redis):
    periods_route = mock_periods_2026_2()
    diaries_route = respx.get(DIARIES_URL).mock(return_value=suap_page(*sample_diaries()))

    first = await auth_client.get("/schedule")
    second = await auth_client.get("/schedule")

    assert first.status_code == 200
    assert first.headers["cache-control"] == "no-store"
    body = first.json()
    assert body["periodo"] == {"ano": 2026, "periodo": 2, "codigo": "2026.2"}
    assert [d["chave"] for d in body["dias"]] == ["segunda", "terca", "quarta", "quinta", "sexta"]
    assert body["dias"][0]["aulas"][0]["disciplina"] == "Administração"
    assert [a["horario"] for a in body["dias"][1]["aulas"]] == ["18:40 - 19:30", "19:30 - 20:20"]
    assert body["dias"][1]["aulas"][0]["sala"] == "Lab 10"
    assert body["dias"][1]["aulas"][0]["professores"] == ["Prof. A"]
    assert body["dias"][2]["aulas"] == []

    assert second.status_code == 200
    assert periods_route.call_count == 1
    assert diaries_route.call_count == 1
    assert await redis.exists(f"alume:academic:{SESSION_MATRICULA}") == 1


@respx.mock
async def test_schedule_reaproveita_periodo_e_preserva_disciplinas_no_cache(auth_client):
    periods_route = mock_periods_2026_2()
    respx.get(DISCIPLINES_URL).mock(
        return_value=suap_page(
            {"descricao": "Lógica de programação", "sigla": "GRAD.0001", "ch_total_aula": 72, "ch_cumprida_aula": 36, "qtd_faltas": 4, "frequencia": 89}
        )
    )
    diaries_route = respx.get(DIARIES_URL).mock(return_value=suap_page(*sample_diaries()))

    disc_resp = await auth_client.get("/disciplines")
    sched_resp = await auth_client.get("/schedule")
    disc_cached = await auth_client.get("/disciplines")

    assert disc_resp.status_code == 200
    assert sched_resp.status_code == 200
    assert disc_cached.status_code == 200
    assert periods_route.call_count == 1
    assert diaries_route.call_count == 1


@respx.mock
async def test_schedule_sync_atualiza_cache(auth_client):
    periods_route = mock_periods_2026_2()
    diaries_route = respx.get(DIARIES_URL).mock(
        side_effect=[
            suap_page(*sample_diaries()),
            suap_page(
                {
                    "disciplina": {"descricao": "Redes", "sigla": "GRAD.0009"},
                    "professores": [],
                    "horarios": [{"dia": "Quarta", "horario": "14:00 - 15:40"}],
                    "local": {"sala": "Lab 03"},
                }
            ),
        ]
    )

    await auth_client.get("/schedule")
    synced = await auth_client.post("/schedule/sync", headers={"Origin": ORIGIN})

    assert synced.status_code == 200
    assert periods_route.call_count == 2
    assert diaries_route.call_count == 2
    assert synced.json()["dias"][2]["aulas"][0]["sigla"] == "GRAD.0009"


async def test_schedule_sync_exige_sessao_e_origin(client, auth_client):
    assert (await client.post("/schedule/sync", headers={"Origin": ORIGIN})).status_code == 401
    assert (await auth_client.post("/schedule/sync")).status_code == 403


@respx.mock
async def test_schedule_suap_recusa_token_e_encerra_sessao(auth_client, store):
    mock_periods_2026_2()
    respx.get(DIARIES_URL).mock(return_value=httpx.Response(401))

    response = await auth_client.get("/schedule")

    assert response.status_code == 401
    assert await store.get(SESSION_SID) is None
