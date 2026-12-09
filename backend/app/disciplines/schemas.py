"""Modelos de saída do Alume para disciplinas e frequência."""

from datetime import datetime

from pydantic import BaseModel

from app.disciplines.calculator import Risco


class PeriodOut(BaseModel):
    ano: int
    periodo: int
    codigo: str  # ex.: "2027.1"


class DisciplineOut(BaseModel):
    sigla: str
    nome: str
    frequencia: float | None  # percentual informado pelo SUAP, sem recálculo
    total_aulas: int
    aulas_cumpridas: int
    faltas: int
    limite_faltas: int
    faltas_restantes: int
    percentual_limite_consumido: float
    risco: Risco
    acima_do_limite: bool


class DisciplinesResponse(BaseModel):
    periodo: PeriodOut
    frequencia_geral: float | None
    total_disciplinas: int
    disciplinas: list[DisciplineOut]  # ordenadas do maior para o menor risco
    synced_at: datetime
