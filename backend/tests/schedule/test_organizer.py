import pytest

from app.disciplines.cache import CachedDiario, CachedHorario
from app.schedule.organizer import normalize_weekday, organize_schedule


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Segunda", "segunda"),
        ("segunda-feira", "segunda"),
        ("Terça", "terca"),
        ("Terca-Feira", "terca"),
        ("Quarta", "quarta"),
        ("Quinta", "quinta"),
        ("Sexta", "sexta"),
        ("Sábado", "sabado"),
        ("Sab", "sabado"),
        ("Domingo", "domingo"),
        ("Desconhecido", None),
    ],
)
def test_normalize_weekday(raw, expected):
    assert normalize_weekday(raw) == expected


def test_organize_schedule_agrupa_e_ordena_por_horario():
    diarios = [
        CachedDiario(
            sigla="GRAD.0001",
            nome="Lógica",
            professores=["Prof. A"],
            horarios=[
                CachedHorario(dia="Terça", horario="19:30 - 20:20"),
                CachedHorario(dia="Terça", horario="18:40 - 19:30"),
            ],
            sala="Lab 10",
        ),
        CachedDiario(
            sigla="GRAD.0002",
            nome="Banco de dados",
            professores=["Prof. B"],
            horarios=[CachedHorario(dia="Segunda", horario="08:00 - 09:40")],
            sala="Sala 02",
        ),
    ]

    dias = organize_schedule(diarios)

    assert [d.chave for d in dias] == ["segunda", "terca", "quarta", "quinta", "sexta"]
    assert [a.sigla for a in dias[0].aulas] == ["GRAD.0002"]
    assert [a.horario for a in dias[1].aulas] == ["18:40 - 19:30", "19:30 - 20:20"]
    assert dias[2].aulas == []


def test_organize_schedule_inclui_sabado_apenas_quando_ha_aulas():
    diarios = [
        CachedDiario(
            sigla="GRAD.0003",
            nome="Projeto",
            horarios=[CachedHorario(dia="Sábado", horario="09:00 - 11:00")],
        )
    ]

    dias = organize_schedule(diarios)

    assert [d.chave for d in dias] == [
        "segunda",
        "terca",
        "quarta",
        "quinta",
        "sexta",
        "sabado",
    ]
    assert dias[-1].aulas[0].sigla == "GRAD.0003"
