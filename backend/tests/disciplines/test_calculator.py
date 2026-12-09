import pytest

from app.disciplines.calculator import (
    Risco,
    calcular_frequencia_geral,
    calcular_indicador,
    calcular_limite_faltas,
    classificar_risco,
    simular_faltas,
)


@pytest.mark.parametrize("total, limite", [(54, 13), (72, 18), (55, 13), (56, 14), (4, 1), (3, 0), (0, 0)])
def test_limite_e_25_por_cento_arredondado_para_baixo(total, limite):
    assert calcular_limite_faltas(total) == limite


def test_exemplo_da_arquitetura_disciplina_b():
    # L = ⌊54 × 0,25⌋ = 13; F_r = 13 − 5 = 8; P_c = 5 ÷ 13 × 100 ≈ 38%
    ind = calcular_indicador(total_aulas=54, faltas=5)
    assert ind.limite_faltas == 13
    assert ind.faltas_restantes == 8
    assert round(ind.percentual_limite_consumido) == 38
    assert ind.risco == Risco.ESTAVEL
    assert ind.acima_do_limite is False


def test_exemplo_da_tela_de_detalhamento():
    # Protótipo: 72 aulas, 8 faltas -> 10 faltas restantes
    ind = calcular_indicador(total_aulas=72, faltas=8)
    assert ind.limite_faltas == 18
    assert ind.faltas_restantes == 10


def test_exatamente_no_limite_ainda_nao_e_reprovacao():
    ind = calcular_indicador(total_aulas=54, faltas=13)
    assert ind.faltas_restantes == 0
    assert ind.acima_do_limite is False  # F > L é a regra; 13 > 13 é falso
    assert ind.risco == Risco.CRITICO


def test_acima_do_limite_zera_restantes_sem_ficar_negativo():
    ind = calcular_indicador(total_aulas=54, faltas=14)
    assert ind.faltas_restantes == 0
    assert ind.acima_do_limite is True
    assert ind.percentual_limite_consumido > 100
    assert ind.risco == Risco.CRITICO


@pytest.mark.parametrize(
    "percentual, risco",
    [
        (0, Risco.ESTAVEL),
        (49.99, Risco.ESTAVEL),
        (50, Risco.EM_RISCO),
        (79.99, Risco.EM_RISCO),
        (80, Risco.CRITICO),
        (150, Risco.CRITICO),
    ],
)
def test_faixas_de_risco_provisorias(percentual, risco):
    assert classificar_risco(percentual) == risco


def test_limite_zero_nao_divide_por_zero():
    sem_faltas = calcular_indicador(total_aulas=3, faltas=0)
    assert sem_faltas.limite_faltas == 0
    assert sem_faltas.percentual_limite_consumido == 0.0
    assert sem_faltas.risco == Risco.ESTAVEL

    com_falta = calcular_indicador(total_aulas=3, faltas=1)
    assert com_falta.percentual_limite_consumido == 100.0
    assert com_falta.acima_do_limite is True


def test_faltas_negativas_sao_tratadas_como_zero():
    assert calcular_indicador(54, -3).faltas_restantes == 13


def test_frequencia_geral_e_a_media_simples():
    assert calcular_frequencia_geral([92, 85, 76]) == 84.3


def test_frequencia_geral_ignora_disciplinas_sem_percentual():
    assert calcular_frequencia_geral([90, None, 80]) == 85.0
    assert calcular_frequencia_geral([None, None]) is None
    assert calcular_frequencia_geral([]) is None


def test_simular_faltas_incrementa_ch_cumprida_e_recalcula_frequencia():
    # 36 aulas cumpridas, 4 faltas -> 32 presenças. +4 faltas -> 40 cumpridas, 8 faltas -> 32/40 = 80.0%
    sim = simular_faltas(
        total_aulas=72,
        aulas_cumpridas=36,
        faltas_atuais=4,
        faltas_simuladas=4,
        frequencia_atual=89.0,
    )
    assert sim.aulas_cumpridas_projetadas == 40
    assert sim.faltas_acumuladas == 8
    assert sim.limite_faltas == 18
    assert sim.faltas_restantes == 10
    assert sim.frequencia_projetada == 80.0
    assert sim.risco == Risco.ESTAVEL  # 8/18 = 44.4%
    assert sim.acima_do_limite is False
    assert sim.ultrapassou_em == 0


def test_simular_zero_faltas_preserva_frequencia_proporcional_do_suap():
    sim = simular_faltas(
        total_aulas=72,
        aulas_cumpridas=36,
        faltas_atuais=4,
        faltas_simuladas=0,
        frequencia_atual=89.0,
    )
    assert sim.aulas_cumpridas_projetadas == 36
    assert sim.faltas_acumuladas == 4
    assert sim.frequencia_projetada == 88.9


def test_simular_faltas_ate_ultrapassar_limite():
    sim = simular_faltas(
        total_aulas=54,
        aulas_cumpridas=30,
        faltas_atuais=10,
        faltas_simuladas=5,
    )
    # L=13, acumuladas=15 -> ultrapassou em 2
    assert sim.limite_faltas == 13
    assert sim.faltas_restantes == 0
    assert sim.acima_do_limite is True
    assert sim.ultrapassou_em == 2
    assert sim.risco == Risco.CRITICO
    assert sim.frequencia_projetada == 57.1


def test_simular_com_aulas_cumpridas_zeradas():
    sim_zero = simular_faltas(
        total_aulas=72,
        aulas_cumpridas=0,
        faltas_atuais=0,
        faltas_simuladas=0,
        frequencia_atual=None,
    )
    assert sim_zero.frequencia_projetada is None

    sim_futura = simular_faltas(
        total_aulas=72,
        aulas_cumpridas=0,
        faltas_atuais=0,
        faltas_simuladas=2,
        frequencia_atual=None,
    )
    assert sim_futura.aulas_cumpridas_projetadas == 2
    assert sim_futura.frequencia_projetada == 0.0
