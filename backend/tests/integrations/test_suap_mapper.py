from app.integrations.suap.mapper import to_diario, to_disciplina, to_periodo
from app.integrations.suap.schemas import (
    SuapDiario,
    SuapDiariosPage,
    SuapDisciplina,
    SuapDisciplinasPage,
    SuapPeriodo,
)


def test_mapeia_apenas_os_campos_usados_e_ignora_o_resto():
    page = SuapDisciplinasPage.model_validate(
        {
            "results": [
                {
                    "id": 100001,
                    "descricao": "  DISCIPLINA EXEMPLO A ",
                    "sigla": "GRAD.0001",
                    "situacao": {"rotulo": "Aprovado", "status": "success"},
                    "ch_total_aula": 72,
                    "ch_total_relogio": 60,
                    "ch_cumprida_aula": 36,
                    "qtd_faltas": 4,
                    "frequencia": 89,
                    "notas": [{"tipo": "N1", "nota": "7,0"}],
                }
            ],
            "count": 1,
            "next": None,
            "previous": None,
        }
    )

    disciplina = to_disciplina(page.results[0])

    assert disciplina.sigla == "GRAD.0001"
    assert disciplina.nome == "DISCIPLINA EXEMPLO A"
    assert disciplina.total_aulas == 72
    assert disciplina.aulas_cumpridas == 36
    assert disciplina.faltas == 4
    assert disciplina.frequencia == 89.0


def test_valores_nulos_viram_zero_e_frequencia_continua_nula():
    dto = SuapDisciplina(
        descricao="X",
        sigla="Y",
        ch_total_aula=None,
        ch_cumprida_aula=None,
        qtd_faltas=None,
        frequencia=None,
    )
    disciplina = to_disciplina(dto)
    assert disciplina.total_aulas == 0
    assert disciplina.aulas_cumpridas == 0
    assert disciplina.faltas == 0
    assert disciplina.frequencia is None


def test_mapeia_periodo_do_suap():
    periodo = to_periodo(SuapPeriodo(id=267267, semestre=" 2026.2 "))
    assert periodo.id == 267267
    assert periodo.semestre == "2026.2"


def test_mapeia_diario_e_ignora_frequencia():
    page = SuapDiariosPage.model_validate(
        {
            "results": [
                {
                    "id": 200001,
                    "disciplina": {
                        "id": 300001,
                        "descricao": "  DISCIPLINA EXEMPLO A ",
                        "sigla": "GRAD.0001",
                        "ch_total_aula": 0,
                        "qtd_faltas": 0,
                        "frequencia": 0,
                    },
                    "professores": [{"id": 1, "nome": " Prof. A ", "matricula": "1"}],
                    "horarios": [{"dia": " Terça ", "horario": " 18:40 - 19:30 "}],
                    "local": {"id": 10, "sala": " Sala 01 "},
                }
            ],
            "next": None,
        }
    )

    diario = to_diario(page.results[0])

    assert diario.sigla == "GRAD.0001"
    assert diario.nome == "DISCIPLINA EXEMPLO A"
    assert diario.professores == ("Prof. A",)
    assert len(diario.horarios) == 1
    assert diario.horarios[0].dia == "Terça"
    assert diario.horarios[0].horario == "18:40 - 19:30"
    assert diario.sala == "Sala 01"


def test_mapeia_diario_sem_local_ou_professores():
    diario = to_diario(
        SuapDiario.model_validate(
            {
                "disciplina": {"descricao": "X", "sigla": "Y"},
                "professores": [],
                "horarios": [],
                "local": None,
            }
        )
    )
    assert diario.professores == ()
    assert diario.horarios == ()
    assert diario.sala is None
