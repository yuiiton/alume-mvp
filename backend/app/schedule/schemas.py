"""Modelos de saída do domínio de grade semanal (F02)."""

from datetime import datetime

from pydantic import BaseModel

from app.disciplines.schemas import PeriodOut


class ScheduleClassOut(BaseModel):
    horario: str
    sigla: str
    disciplina: str
    sala: str | None = None
    professores: list[str] = []


class ScheduleDayOut(BaseModel):
    chave: str
    nome: str
    abreviacao: str
    aulas: list[ScheduleClassOut]


class ScheduleResponse(BaseModel):
    periodo: PeriodOut
    dias: list[ScheduleDayOut]
    synced_at: datetime
