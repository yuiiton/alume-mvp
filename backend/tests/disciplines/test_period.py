import pytest

from app.disciplines.period import Period, parse_period, select_current_period
from app.integrations.suap.mapper import Periodo


def test_parse_period_extrai_ano_numero_e_formatos():
    p = parse_period("2026.2", period_id=267267)
    assert p == Period(year=2026, number=2, id=267267)
    assert p.code == "2026.2"
    assert p.disciplines_code == "2026.2"
    assert p.diaries_code == "2026.2"


@pytest.mark.parametrize("invalido", ["", "2026", "2026.2.1", "abc.1", "2026.x"])
def test_parse_period_rejeita_formato_invalido(invalido):
    with pytest.raises(ValueError):
        parse_period(invalido)


def test_select_current_period_escolhe_o_periodo_vigente():
    periodos = [
        Periodo(id=267267, semestre="2026.2"),
        Periodo(id=262572, semestre="2026.1"),
    ]
    vigente = select_current_period(periodos)
    assert vigente == Period(year=2026, number=2, id=267267)


def test_select_current_period_funciona_mesmo_se_paginas_vierem_em_ordem_crescente():
    periodos = [
        Periodo(id=250001, semestre="2025.2"),
        Periodo(id=262572, semestre="2026.1"),
        Periodo(id=267267, semestre="2026.2"),
    ]
    vigente = select_current_period(periodos)
    assert vigente is not None
    assert vigente.code == "2026.2"


def test_select_current_period_retorna_none_quando_vazio_ou_invalido():
    assert select_current_period([]) is None
    assert select_current_period([Periodo(id=1, semestre="invalido")]) is None
