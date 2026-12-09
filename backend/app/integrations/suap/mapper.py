"""Conversão dos DTOs do SUAP para modelos internos do Alume."""

from dataclasses import dataclass

from app.integrations.suap.schemas import (
    SuapDiario,
    SuapDisciplina,
    SuapPeriodo,
    SuapTokenPairResponse,
)


@dataclass(frozen=True)
class SuapAuthResult:
    """Resultado da autenticação no SUAP, já sem o refresh token."""

    access_token: str
    username: str | None = None


def to_auth_result(dto: SuapTokenPairResponse) -> SuapAuthResult:
    return SuapAuthResult(access_token=dto.access, username=dto.username)


@dataclass(frozen=True)
class Periodo:
    """Período letivo retornado por GET /api/ensino/periodos/."""

    id: int
    semestre: str  # ex.: "2026.2"


def to_periodo(dto: SuapPeriodo) -> Periodo:
    return Periodo(id=dto.id, semestre=dto.semestre.strip())


@dataclass(frozen=True)
class Disciplina:
    """Disciplina do período letivo, já normalizada para o vocabulário do Alume."""

    sigla: str
    nome: str
    total_aulas: int  # ch_total_aula (Q no cálculo do limite de faltas)
    aulas_cumpridas: int  # ch_cumprida_aula (base da frequência no SUAP e no simulador)
    faltas: int  # qtd_faltas (F)
    frequencia: float | None  # percentual informado pelo SUAP, sem recálculo


def to_disciplina(dto: SuapDisciplina) -> Disciplina:
    return Disciplina(
        sigla=dto.sigla.strip(),
        nome=dto.descricao.strip(),
        total_aulas=max(dto.ch_total_aula or 0, 0),
        aulas_cumpridas=max(dto.ch_cumprida_aula or 0, 0),
        faltas=max(dto.qtd_faltas or 0, 0),
        frequencia=dto.frequencia,
    )


@dataclass(frozen=True)
class HorarioAula:
    """Faixa de horário e dia da semana de uma aula no diário."""

    dia: str
    horario: str


@dataclass(frozen=True)
class DiarioDisciplina:
    """Diário normalizado para montagem da grade semanal (sem campos de frequência)."""

    sigla: str
    nome: str
    professores: tuple[str, ...]
    horarios: tuple[HorarioAula, ...]
    sala: str | None = None


def to_diario(dto: SuapDiario) -> DiarioDisciplina:
    sala = dto.local.sala.strip() if dto.local and dto.local.sala else None
    return DiarioDisciplina(
        sigla=dto.disciplina.sigla.strip(),
        nome=dto.disciplina.descricao.strip(),
        professores=tuple(p.nome.strip() for p in dto.professores if p.nome.strip()),
        horarios=tuple(
            HorarioAula(dia=h.dia.strip(), horario=h.horario.strip())
            for h in dto.horarios
            if h.dia.strip() and h.horario.strip()
        ),
        sala=sala or None,
    )
