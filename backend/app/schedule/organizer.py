"""Organização e normalização da grade semanal a partir dos diários do SUAP."""

import re
import unicodedata

from app.disciplines.cache import CachedDiario
from app.schedule.schemas import ScheduleClassOut, ScheduleDayOut

_WEEKDAYS: tuple[tuple[str, str, str, bool], ...] = (
    ("segunda", "Segunda-feira", "Seg", True),
    ("terca", "Terça-feira", "Ter", True),
    ("quarta", "Quarta-feira", "Qua", True),
    ("quinta", "Quinta-feira", "Qui", True),
    ("sexta", "Sexta-feira", "Sex", True),
    ("sabado", "Sábado", "Sáb", False),
    ("domingo", "Domingo", "Dom", False),
)

_ALIASES = {
    "segunda": "segunda",
    "seg": "segunda",
    "terca": "terca",
    "ter": "terca",
    "quarta": "quarta",
    "qua": "quarta",
    "quinta": "quinta",
    "qui": "quinta",
    "sexta": "sexta",
    "sex": "sexta",
    "sabado": "sabado",
    "sab": "sabado",
    "domingo": "domingo",
    "dom": "domingo",
}

_TIME_RE = re.compile(r"(\d{1,2})\s*[:h]\s*(\d{2})")


def _strip_accents(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_weekday(raw_day: str) -> str | None:
    """Converte nomes variados do SUAP (`"Terça"`, `"Terça-feira"`, `"Terca"`) para chave canônica."""
    cleaned = _strip_accents(raw_day).lower().strip()
    cleaned = cleaned.replace("-feira", "").replace(" feira", "").strip()
    return _ALIASES.get(cleaned)


def _start_time_sort_key(horario: str) -> tuple[int, int, str]:
    match = _TIME_RE.search(horario)
    if match:
        return (int(match.group(1)), int(match.group(2)), horario)
    return (99, 99, horario)


def organize_schedule(diarios: list[CachedDiario]) -> list[ScheduleDayOut]:
    """Agrupa e ordena os horários dos diários por dia da semana e faixa de horário."""
    by_day: dict[str, list[ScheduleClassOut]] = {key: [] for key, _, _, _ in _WEEKDAYS}

    for diario in diarios:
        for slot in diario.horarios:
            day_key = normalize_weekday(slot.dia)
            if day_key is None:
                continue
            by_day[day_key].append(
                ScheduleClassOut(
                    horario=slot.horario,
                    sigla=diario.sigla,
                    disciplina=diario.nome,
                    sala=diario.sala,
                    professores=list(diario.professores),
                )
            )

    days_out: list[ScheduleDayOut] = []
    for key, name, abbr, always_include in _WEEKDAYS:
        classes = sorted(
            by_day[key],
            key=lambda item: (_start_time_sort_key(item.horario), item.disciplina.lower()),
        )
        if always_include or classes:
            days_out.append(
                ScheduleDayOut(chave=key, nome=name, abreviacao=abbr, aulas=classes)
            )
    return days_out
