"""Contratos de entrada e saída do domínio de simulação de faltas."""

from pydantic import BaseModel, Field, field_validator

from app.disciplines.calculator import Risco


class SimulationRequest(BaseModel):
    sigla: str = Field(min_length=1, max_length=64)
    faltas_simuladas: int = Field(ge=0, le=1000)

    @field_validator("sigla")
    @classmethod
    def _limpar_sigla(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("sigla vazia")
        return cleaned


class SimulationResponse(BaseModel):
    sigla: str
    nome: str
    total_aulas: int
    aulas_cumpridas_atuais: int
    aulas_cumpridas_projetadas: int
    faltas_atuais: int
    faltas_simuladas: int
    faltas_acumuladas: int
    limite_faltas: int
    faltas_restantes: int
    ultrapassou_em: int
    percentual_limite_consumido: float
    frequencia_atual: float | None
    frequencia_projetada: float | None
    risco: Risco
    acima_do_limite: bool
