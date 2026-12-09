import time

from app.auth.jwt import issue_alume_jwt
from tests.conftest import ORIGIN, SESSION_MATRICULA

VALID_ANSWERS = {
    "q1_nota_geral": 5,
    "q2_clareza_dados": 4,
    "q3_vs_suap": "Muito mais fácil",
    "q4_funcionalidade_util": "Painel de risco e faltas restantes",
    "q5_frequencia_uso": "Algumas vezes por semana",
    "q6_precisao_suap": "Sim, totalmente",
    "q7_assistente_ia": "Sim, funcionou muito bem",
    "q8_recomendacao": "Com certeza",
    "q9_dificuldades": "Nenhum problema.",
    "q10_sugestoes": "Notificações no celular seriam ótimas.",
}


async def _login_as(client, store, settings, sid: str, matricula: str) -> None:
    await store.create(sid, matricula, "token-suap-fake", 3600)
    token = issue_alume_jwt(sid, int(time.time()) + 3600, settings)
    client.cookies.set(settings.cookie_name, token)


async def test_feedback_exige_autenticacao(client):
    assert (await client.get("/feedback/me")).status_code == 401
    assert (await client.get("/feedback/insights")).status_code == 401


async def test_feedback_exige_origin(auth_client):
    no_origin = await auth_client.put("/feedback/me", json={"answers": VALID_ANSWERS})
    assert no_origin.status_code == 403


async def test_feedback_salva_sem_ttl_e_atualiza_sem_duplicar(auth_client, redis):
    initial = await auth_client.get("/feedback/me")
    assert initial.status_code == 200
    initial_body = initial.json()
    assert len(initial_body["questions"]) == 10
    assert initial_body["submitted"] is False
    assert initial_body["can_view_insights"] is False

    create_resp = await auth_client.put(
        "/feedback/me", json={"answers": VALID_ANSWERS}, headers={"Origin": ORIGIN}
    )
    assert create_resp.status_code == 200
    created = create_resp.json()
    assert created["submitted"] is True
    assert created["updated"] is False
    assert created["answers"]["q1_nota_geral"] == 5

    # Chave armazenada no Redis com a matrícula e sem expiração (TTL == -1)
    redis_key = f"alume:feedback:{SESSION_MATRICULA}"
    assert await redis.ttl(redis_key) == -1

    updated_payload = {
        **VALID_ANSWERS,
        "q1_nota_geral": 4,
        "q10_sugestoes": "Texto atualizado pelo usuário.",
    }
    update_resp = await auth_client.put(
        "/feedback/me", json={"answers": updated_payload}, headers={"Origin": ORIGIN}
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["updated"] is True
    assert updated["created_at"] == created["created_at"]
    assert updated["answers"]["q1_nota_geral"] == 4
    assert await redis.keys("alume:feedback:*") == [redis_key]

    reloaded = await auth_client.get("/feedback/me")
    assert reloaded.json()["submitted"] is True
    assert reloaded.json()["answers"]["q10_sugestoes"] == "Texto atualizado pelo usuário."


async def test_feedback_valida_respostas_obrigatorias_e_valores(auth_client):
    incomplete = {"q1_nota_geral": 5}
    resp = await auth_client.put(
        "/feedback/me", json={"answers": incomplete}, headers={"Origin": ORIGIN}
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "INVALID_FEEDBACK"

    out_of_range = {**VALID_ANSWERS, "q1_nota_geral": 6}
    resp2 = await auth_client.put(
        "/feedback/me", json={"answers": out_of_range}, headers={"Origin": ORIGIN}
    )
    assert resp2.status_code == 422


async def test_insights_restrito_a_matricula_administradora(client, store, settings):
    # Usuário comum envia feedback e tenta acessar /feedback/insights
    await _login_as(client, store, settings, "sid-aluno-1", "202610030099")
    await client.put("/feedback/me", json={"answers": VALID_ANSWERS}, headers={"Origin": ORIGIN})

    forbidden = await client.get("/feedback/insights")
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "FEEDBACK_FORBIDDEN"

    # Segundo usuário comum envia feedback com notas diferentes
    await _login_as(client, store, settings, "sid-aluno-2", "202610030088")
    await client.put(
        "/feedback/me",
        json={
            "answers": {
                **VALID_ANSWERS,
                "q1_nota_geral": 3,
                "q2_clareza_dados": 4,
                "q3_vs_suap": "Igual",
                "q4_funcionalidade_util": "Simulador de faltas",
                "q8_recomendacao": "Talvez",
                "q9_dificuldades": "",
                "q10_sugestoes": "",
            }
        },
        headers={"Origin": ORIGIN},
    )

    # Matrícula administradora (202610030024) acessa insights
    await _login_as(client, store, settings, "sid-admin", "202610030024")
    me_admin = await client.get("/feedback/me")
    assert me_admin.json()["can_view_insights"] is True

    insights_resp = await client.get("/feedback/insights")
    assert insights_resp.status_code == 200
    body = insights_resp.json()

    assert body["total_responses"] == 2
    assert body["highlights"]["average_rating"] == 4.0  # (5 + 3) / 2
    assert body["highlights"]["average_clarity"] == 4.0
    assert body["highlights"]["recommendation_rate"] == 50.0
    assert body["highlights"]["suap_improvement_rate"] == 50.0
    assert len(body["questions"]) == 10

    q9 = next(q for q in body["questions"] if q["id"] == "q9_dificuldades")
    assert q9["total_answers"] == 1
    assert q9["comments"][0]["text"] == "Nenhum problema."
