import json
from datetime import UTC, datetime

import httpx
import respx

from app.disciplines.cache import AcademicCacheEntry, AcademicCacheStore
from app.disciplines.calculator import Risco
from app.disciplines.schemas import DisciplineOut, PeriodOut
from tests.conftest import ORIGIN, SESSION_MATRICULA

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-lite-latest:generateContent"
GEMINI_MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/models"
GEMINI_FALLBACK_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
SAMPLE_KEY = "AIzaSyD-ChaveSecretaGeminiExemplo123456789"


async def _seed_cache(redis) -> None:
    store = AcademicCacheStore(redis)
    await store.set(
        SESSION_MATRICULA,
        AcademicCacheEntry(
            periodo=PeriodOut(ano=2026, periodo=2, codigo="2026.2"),
            frequencia_geral=89.0,
            total_disciplinas=1,
            disciplinas=[
                DisciplineOut(
                    sigla="GRAD.0001",
                    nome="Lógica de programação",
                    frequencia=89.0,
                    total_aulas=72,
                    aulas_cumpridas=36,
                    faltas=4,
                    limite_faltas=18,
                    faltas_restantes=14,
                    percentual_limite_consumido=22.22,
                    risco=Risco.ESTAVEL,
                    acima_do_limite=False,
                )
            ],
            synced_at=datetime.now(UTC),
        ),
    )


async def test_chat_exige_sessao(client):
    resp = await client.post("/assistant/chat", json={"message": "oi"}, headers={"Origin": ORIGIN})
    assert resp.status_code == 401


async def test_chat_exige_origin(auth_client):
    resp = await auth_client.post("/assistant/chat", json={"message": "oi"})
    assert resp.status_code == 403


async def test_chat_exige_chave_api_configurada(auth_client):
    resp = await auth_client.post(
        "/assistant/chat",
        json={"message": "Quantas faltas eu tenho?"},
        headers={"Origin": ORIGIN},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "API_KEY_NOT_CONFIGURED"


@respx.mock
async def test_chat_executa_tool_calling_loop_e_nao_vaza_chave(auth_client, redis):
    await _seed_cache(redis)
    await auth_client.put("/api-key", json={"api_key": SAMPLE_KEY}, headers={"Origin": ORIGIN})

    route = respx.post(GEMINI_URL).mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": "simular_ausencias",
                                            "args": {
                                                "nome_ou_sigla": "Lógica",
                                                "faltas_simuladas": 4,
                                            },
                                        }
                                    }
                                ],
                            }
                        }
                    ]
                },
            ),
            httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "text": "Se você faltar mais 4 aulas em Lógica de programação, sua frequência cairá para 80% e ainda restarão 10 faltas."
                                    }
                                ],
                            }
                        }
                    ]
                },
            ),
        ]
    )

    resp = await auth_client.post(
        "/assistant/chat",
        json={
            "message": "E se eu faltar mais 4 aulas em Lógica?",
            "history": [{"role": "user", "content": "Oi"}],
        },
        headers={"Origin": ORIGIN},
    )

    assert resp.status_code == 200
    assert resp.headers["cache-control"] == "no-store"
    assert SAMPLE_KEY not in resp.text

    body = resp.json()
    assert "80%" in body["reply"]
    assert body["tools_used"] == ["simular_ausencias"]
    assert route.call_count == 2

    # Verifica que a chave vai no header (não na URL) e que o functionResponse levou o cálculo real
    first_req = route.calls[0].request
    assert first_req.headers["x-goog-api-key"] == SAMPLE_KEY
    assert SAMPLE_KEY not in str(first_req.url)

    second_payload = json.loads(route.calls[1].request.content)
    last_parts = second_payload["contents"][-1]["parts"]
    fn_result = last_parts[0]["functionResponse"]["response"]["result"]
    assert fn_result["simulacao"]["frequencia_projetada"] == 80.0
    assert fn_result["simulacao"]["faltas_restantes"] == 10


@respx.mock
async def test_chat_mapeia_erros_do_gemini(auth_client):
    await auth_client.put("/api-key", json={"api_key": SAMPLE_KEY}, headers={"Origin": ORIGIN})

    respx.post(GEMINI_URL).mock(
        return_value=httpx.Response(400, json={"error": {"message": "API key not valid."}})
    )
    bad_key = await auth_client.post(
        "/assistant/chat", json={"message": "Oi"}, headers={"Origin": ORIGIN}
    )
    assert bad_key.status_code == 400
    assert bad_key.json()["error"]["code"] == "INVALID_GEMINI_API_KEY"

    respx.post(GEMINI_URL).mock(return_value=httpx.Response(429))
    rate = await auth_client.post(
        "/assistant/chat", json={"message": "Oi"}, headers={"Origin": ORIGIN}
    )
    assert rate.status_code == 429
    assert rate.json()["error"]["code"] == "GEMINI_RATE_LIMIT"

    respx.post(GEMINI_URL).mock(side_effect=httpx.ConnectTimeout("timeout"))
    respx.get(GEMINI_MODELS_URL).mock(return_value=httpx.Response(200, json={"models": []}))
    down = await auth_client.post(
        "/assistant/chat", json={"message": "Oi"}, headers={"Origin": ORIGIN}
    )
    assert down.status_code == 504
    assert down.json()["error"]["code"] == "GEMINI_TIMEOUT"


@respx.mock
async def test_chat_faz_fallback_de_modelo_quando_padrao_retorna_404(auth_client):
    await auth_client.put("/api-key", json={"api_key": SAMPLE_KEY}, headers={"Origin": ORIGIN})

    respx.post(GEMINI_URL).mock(return_value=httpx.Response(404))
    respx.get(GEMINI_MODELS_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "models": [
                    {
                        "name": "models/gemini-3.5-flash-lite",
                        "supportedGenerationMethods": ["generateContent"],
                    }
                ]
            },
        )
    )
    respx.post(GEMINI_FALLBACK_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"role": "model", "parts": [{"text": "Resposta via fallback"}]}}
                ]
            },
        )
    )

    resp = await auth_client.post(
        "/assistant/chat", json={"message": "Oi"}, headers={"Origin": ORIGIN}
    )
    assert resp.status_code == 200
    assert resp.json()["reply"] == "Resposta via fallback"


@respx.mock
async def test_chat_faz_retry_e_fallback_em_503_do_gemini(auth_client):
    await auth_client.put("/api-key", json={"api_key": SAMPLE_KEY}, headers={"Origin": ORIGIN})

    primary_route = respx.post(GEMINI_URL).mock(return_value=httpx.Response(503))
    respx.get(GEMINI_MODELS_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "models": [
                    {
                        "name": "models/gemini-3.5-flash-lite",
                        "supportedGenerationMethods": ["generateContent"],
                    }
                ]
            },
        )
    )
    respx.post(GEMINI_FALLBACK_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"role": "model", "parts": [{"text": "Ok após 503"}]}}
                ]
            },
        )
    )

    resp = await auth_client.post(
        "/assistant/chat", json={"message": "Oi"}, headers={"Origin": ORIGIN}
    )
    assert resp.status_code == 200
    assert resp.json()["reply"] == "Ok após 503"
    assert primary_route.call_count == 2


@respx.mock
async def test_chat_aceita_historico_longo_acima_de_4000_chars(auth_client):
    await auth_client.put("/api-key", json={"api_key": SAMPLE_KEY}, headers={"Origin": ORIGIN})
    respx.post(GEMINI_URL).mock(
        return_value=httpx.Response(
            200,
            json={"candidates": [{"content": {"role": "model", "parts": [{"text": "Certo!"}]}}]},
        )
    )

    resp = await auth_client.post(
        "/assistant/chat",
        json={
            "message": "Resuma em uma frase.",
            "history": [{"role": "assistant", "content": "A" * 5500}],
        },
        headers={"Origin": ORIGIN},
    )
    assert resp.status_code == 200
    assert resp.json()["reply"] == "Certo!"
