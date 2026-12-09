"""Cálculo dos indicadores de faltas. Funções puras: sem HTTP, sem Redis, sem relógio."""

from dataclasses import dataclass
from enum import Enum


class Risco(str, Enum):
    ESTAVEL = "estavel"
    EM_RISCO = "em_risco"
    CRITICO = "critico"


# Faixas oficiais do percentual do limite consumido (P_c):
#   P_c < 50       -> estável
#   50 <= P_c < 80 -> em risco
#   P_c >= 80      -> crítico
EM_RISCO_A_PARTIR_DE = 50.0
CRITICO_A_PARTIR_DE = 80.0


@dataclass(frozen=True)
class IndicadorFalta:
    limite_faltas: int  # L
    faltas_restantes: int  # F_r (nunca negativo)
    percentual_limite_consumido: float  # P_c (pode passar de 100)
    risco: Risco
    acima_do_limite: bool  # F > L: reprovado por falta


def calcular_limite_faltas(total_aulas: int) -> int:
    """L = ⌊Q × 0,25⌋. Em inteiros, ⌊Q × 0,25⌋ é exatamente Q // 4 (sem erro de ponto flutuante)."""
    return max(total_aulas, 0) // 4


def classificar_risco(percentual_limite_consumido: float) -> Risco:
    if percentual_limite_consumido >= CRITICO_A_PARTIR_DE:
        return Risco.CRITICO
    if percentual_limite_consumido >= EM_RISCO_A_PARTIR_DE:
        return Risco.EM_RISCO
    return Risco.ESTAVEL


def calcular_indicador(total_aulas: int, faltas: int) -> IndicadorFalta:
    limite = calcular_limite_faltas(total_aulas)
    faltas = max(faltas, 0)

    if limite == 0:
        # Sem margem alguma (menos de 4 aulas): evita divisão por zero.
        # Qualquer falta consome todo o limite; sem faltas, nada foi consumido.
        percentual = 100.0 if faltas > 0 else 0.0
    else:
        percentual = faltas / limite * 100  # P_c = F / L × 100

    return IndicadorFalta(
        limite_faltas=limite,
        faltas_restantes=max(limite - faltas, 0),  # F_r = L − F, sem valores negativos
        percentual_limite_consumido=percentual,
        risco=classificar_risco(percentual),
        acima_do_limite=faltas > limite,  # F > L
    )


def calcular_frequencia_geral(frequencias: list[float | None]) -> float | None:
    """Média simples dos percentuais de frequência informados pelo SUAP (1 casa decimal).

    Disciplinas sem percentual (None) ficam de fora. Sem nenhum valor, devolve None.
    """
    valores = [f for f in frequencias if f is not None]
    if not valores:
        return None
    return round(sum(valores) / len(valores), 1)


@dataclass(frozen=True)
class SimulacaoFalta:
    aulas_cumpridas_projetadas: int
    faltas_acumuladas: int
    faltas_simuladas: int
    limite_faltas: int
    faltas_restantes: int
    ultrapassou_em: int
    percentual_limite_consumido: float
    frequencia_projetada: float | None
    risco: Risco
    acima_do_limite: bool


def simular_faltas(
    *,
    total_aulas: int,
    aulas_cumpridas: int,
    faltas_atuais: int,
    faltas_simuladas: int,
    frequencia_atual: float | None = None,
) -> SimulacaoFalta:
    """Projeta a situação da disciplina ao adicionar `faltas_simuladas` ausências futuras.

    As ausências simuladas incrementam tanto as faltas quanto `ch_cumprida_aula`,
    preservando o número de presenças já obtidas até o momento.
    """
    extras = max(faltas_simuladas, 0)
    atuais = max(faltas_atuais, 0)
    cumpridas = max(aulas_cumpridas, 0)

    faltas_acumuladas = atuais + extras
    cumpridas_projetadas = cumpridas + extras
    indicador = calcular_indicador(total_aulas, faltas_acumuladas)

    if cumpridas_projetadas > 0:
        presencas = max(cumpridas - atuais, 0)
        frequencia_projetada: float | None = round(presencas / cumpridas_projetadas * 100, 1)
    else:
        frequencia_projetada = frequencia_atual

    return SimulacaoFalta(
        aulas_cumpridas_projetadas=cumpridas_projetadas,
        faltas_acumuladas=faltas_acumuladas,
        faltas_simuladas=extras,
        limite_faltas=indicador.limite_faltas,
        faltas_restantes=indicador.faltas_restantes,
        ultrapassou_em=max(faltas_acumuladas - indicador.limite_faltas, 0),
        percentual_limite_consumido=indicador.percentual_limite_consumido,
        frequencia_projetada=frequencia_projetada,
        risco=indicador.risco,
        acima_do_limite=indicador.acima_do_limite,
    )
