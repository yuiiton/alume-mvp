"""Ferramentas (tool calling) disponíveis para o Assistente de Frequência."""

import unicodedata
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.auth.schemas import SessionUsuario
from app.core.exceptions import DisciplineNotFoundError, SuapUnavailableError
from app.disciplines.calculator import Risco
from app.disciplines.schemas import DisciplineOut
from app.disciplines.service import DisciplinesService
from app.schedule.organizer import normalize_weekday
from app.schedule.service import ScheduleService
from app.simulator.service import SimulatorService

_PY_WEEKDAY_TO_KEY = (
    "segunda",
    "terca",
    "quarta",
    "quinta",
    "sexta",
    "sabado",
    "domingo",
)

TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "name": "consultar_situacao_geral",
        "description": (
            "Consulta o período letivo vigente, a frequência geral e o resumo completo "
            "de todas as disciplinas do estudante (faltas, limite, faltas restantes e risco)."
        ),
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "consultar_disciplina",
        "description": (
            "Consulta os indicadores detalhados de uma disciplina específica pelo nome "
            "(total ou parcial) ou pela sigla."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "nome_ou_sigla": {
                    "type": "STRING",
                    "description": "Nome completo/parcial ou sigla da disciplina (ex.: 'Lógica', 'GRAD.0001').",
                }
            },
            "required": ["nome_ou_sigla"],
        },
    },
    {
        "name": "consultar_alertas_frequencia",
        "description": (
            "Lista as disciplinas que estão em alerta de frequência (risco crítico, em risco ou com limite ultrapassado)."
        ),
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "consultar_proximas_aulas",
        "description": (
            "Consulta a grade semanal de aulas do estudante. Pode filtrar por um dia específico "
            "('hoje', 'amanha', 'segunda', 'terca', etc.) ou retornar os próximos dias com aula a partir de hoje."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "dia_semana": {
                    "type": "STRING",
                    "description": "Opcional. Dia desejado: 'hoje', 'amanha', ou nome do dia da semana.",
                }
            },
        },
    },
    {
        "name": "simular_ausencias",
        "description": (
            "Simula o impacto de faltar a uma quantidade futura de aulas em uma disciplina específica, "
            "sem alterar os registros oficiais."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "nome_ou_sigla": {
                    "type": "STRING",
                    "description": "Nome completo/parcial ou sigla da disciplina.",
                },
                "faltas_simuladas": {
                    "type": "INTEGER",
                    "description": "Quantidade de ausências futuras a simular (inteiro >= 0).",
                },
            },
            "required": ["nome_ou_sigla", "faltas_simuladas"],
        },
    },
]


def _normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(without_accents.lower().split())


def _match_disciplines(disciplines: list[DisciplineOut], query: str) -> list[DisciplineOut]:
    needle = _normalize_text(query)
    if not needle:
        return []

    exact_sigla = [d for d in disciplines if _normalize_text(d.sigla) == needle]
    if exact_sigla:
        return exact_sigla

    exact_name = [d for d in disciplines if _normalize_text(d.nome) == needle]
    if exact_name:
        return exact_name

    return [
        d
        for d in disciplines
        if needle in _normalize_text(d.nome) or needle in _normalize_text(d.sigla)
    ]


class AssistantToolbox:
    """Executa ferramentas de consulta e simulação sempre no escopo do usuário autenticado."""

    def __init__(
        self,
        disciplines: DisciplinesService,
        schedule: ScheduleService,
        simulator: SimulatorService,
        timezone_name: str = "America/Maceio",
    ) -> None:
        self._disciplines = disciplines
        self._schedule = schedule
        self._simulator = simulator
        self._tz = ZoneInfo(timezone_name)

    async def execute(
        self, session: SessionUsuario, name: str, args: dict[str, Any]
    ) -> dict[str, Any]:
        handlers = {
            "consultar_situacao_geral": self._situacao_geral,
            "consultar_disciplina": self._consultar_disciplina,
            "consultar_alertas_frequencia": self._alertas_frequencia,
            "consultar_proximas_aulas": self._proximas_aulas,
            "simular_ausencias": self._simular_ausencias,
        }
        handler = handlers.get(name)
        if handler is None:
            return {"erro": f"Ferramenta desconhecida: {name}"}

        try:
            return await handler(session, args or {})
        except SuapUnavailableError as exc:
            return {"erro": exc.message}

    async def _situacao_geral(self, session: SessionUsuario, _: dict[str, Any]) -> dict[str, Any]:
        overview = await self._disciplines.get_overview(session)
        return overview.model_dump(mode="json")

    async def _consultar_disciplina(
        self, session: SessionUsuario, args: dict[str, Any]
    ) -> dict[str, Any]:
        query = str(args.get("nome_ou_sigla", "")).strip()
        if not query:
            return {"erro": "Informe o nome ou a sigla da disciplina."}

        overview = await self._disciplines.get_overview(session)
        matches = _match_disciplines(overview.disciplinas, query)
        if not matches:
            return {
                "erro": f"Nenhuma disciplina encontrada para '{query}'.",
                "disciplinas_disponiveis": [
                    {"sigla": d.sigla, "nome": d.nome} for d in overview.disciplinas
                ],
            }
        if len(matches) == 1:
            return {"disciplina": matches[0].model_dump(mode="json")}
        return {
            "correspondencias": [m.model_dump(mode="json") for m in matches],
            "observacao": "Mais de uma disciplina correspondeu à busca.",
        }

    async def _alertas_frequencia(
        self, session: SessionUsuario, _: dict[str, Any]
    ) -> dict[str, Any]:
        overview = await self._disciplines.get_overview(session)
        em_alerta = [
            d.model_dump(mode="json")
            for d in overview.disciplinas
            if d.risco in (Risco.CRITICO, Risco.EM_RISCO) or d.acima_do_limite
        ]
        estaveis = sum(1 for d in overview.disciplinas if d.risco == Risco.ESTAVEL)
        return {
            "periodo": overview.periodo.codigo,
            "total_em_alerta": len(em_alerta),
            "total_estaveis": estaveis,
            "disciplinas_em_alerta": em_alerta,
        }

    async def _proximas_aulas(
        self, session: SessionUsuario, args: dict[str, Any]
    ) -> dict[str, Any]:
        schedule = await self._schedule.get_schedule(session)
        now = datetime.now(self._tz)
        today_key = _PY_WEEKDAY_TO_KEY[now.weekday()]
        tomorrow_key = _PY_WEEKDAY_TO_KEY[(now + timedelta(days=1)).weekday()]

        raw_day = args.get("dia_semana")
        if raw_day is not None and str(raw_day).strip():
            norm = _normalize_text(str(raw_day))
            if norm == "hoje":
                target_key = today_key
            elif norm in ("amanha", "amanhã"):
                target_key = tomorrow_key
            else:
                target_key = normalize_weekday(str(raw_day))

            if target_key is None:
                return {"erro": f"Dia da semana não reconhecido: {raw_day}"}

            day_entry = next((d for d in schedule.dias if d.chave == target_key), None)
            if day_entry is None:
                return {
                    "dia_consultado": target_key,
                    "aulas": [],
                    "observacao": "Não há aulas programadas para este dia.",
                }
            return {
                "hoje": today_key,
                "dia_consultado": day_entry.model_dump(mode="json"),
            }

        # Sem filtro: retorna a agenda completa da semana indicando qual é o dia de hoje
        ordered_from_today = []
        day_map = {d.chave: d for d in schedule.dias}
        for offset in range(7):
            key = _PY_WEEKDAY_TO_KEY[(now.weekday() + offset) % 7]
            if key in day_map:
                ordered_from_today.append(day_map[key].model_dump(mode="json"))

        return {
            "periodo": schedule.periodo.codigo,
            "hoje": today_key,
            "dias_a_partir_de_hoje": ordered_from_today,
        }

    async def _simular_ausencias(
        self, session: SessionUsuario, args: dict[str, Any]
    ) -> dict[str, Any]:
        query = str(args.get("nome_ou_sigla", "")).strip()
        raw_faltas = args.get("faltas_simuladas")

        if not query:
            return {"erro": "Informe o nome ou a sigla da disciplina."}
        if isinstance(raw_faltas, str) and raw_faltas.strip().isdigit():
            raw_faltas = int(raw_faltas.strip())
        elif isinstance(raw_faltas, float) and raw_faltas.is_integer():
            raw_faltas = int(raw_faltas)
        if isinstance(raw_faltas, bool) or not isinstance(raw_faltas, int) or raw_faltas < 0:
            return {"erro": "Informe uma quantidade inteira de faltas maior ou igual a zero."}
        if raw_faltas > 1000:
            return {"erro": "A quantidade simulada não pode ultrapassar 1000 aulas."}

        # Garante cache populado caso o usuário ainda não tenha aberto o Dashboard.
        overview = await self._disciplines.get_overview(session)
        matches = _match_disciplines(overview.disciplinas, query)
        if not matches:
            return {
                "erro": f"Nenhuma disciplina encontrada para '{query}'.",
                "disciplinas_disponiveis": [
                    {"sigla": d.sigla, "nome": d.nome} for d in overview.disciplinas
                ],
            }
        if len(matches) > 1:
            return {
                "erro": "Mais de uma disciplina correspondeu à busca. Especifique melhor qual disciplina deseja simular.",
                "correspondencias": [{"sigla": m.sigla, "nome": m.nome} for m in matches],
            }

        try:
            sim = await self._simulator.simulate(session, matches[0].sigla, raw_faltas)
        except DisciplineNotFoundError:
            return {"erro": f"Disciplina '{matches[0].sigla}' não encontrada no cache."}

        return {"simulacao": sim.model_dump(mode="json")}
