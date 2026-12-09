"""DTOs dos payloads do SUAP. Isolam o formato bruto da API externa."""

from pydantic import BaseModel


class SuapTokenPairResponse(BaseModel):
    """Resposta de POST /api/token/pair.

    O campo `refresh` também vem na resposta, mas é descartado pelo Alume e
    por isso nem é declarado aqui: o Pydantic o ignora na validação.
    """

    username: str | None = None
    access: str


class SuapPeriodo(BaseModel):
    """Um item de `results` em GET /api/ensino/periodos/."""

    id: int
    semestre: str


class SuapPeriodosPage(BaseModel):
    """Uma página da resposta paginada de períodos letivos."""

    results: list[SuapPeriodo]
    next: str | None = None


class SuapDisciplina(BaseModel):
    """Um item de `results` em GET /api/ensino/disciplinas/{semestre}/.

    Só os campos que o Alume usa são declarados; `situacao`, `notas`, `medias` e demais
    são ignorados. Os números são opcionais porque o SUAP pode devolver `null`.
    """

    descricao: str
    sigla: str
    ch_total_aula: int | None = None
    ch_cumprida_aula: int | None = None
    qtd_faltas: int | None = None
    frequencia: float | None = None


class SuapDisciplinasPage(BaseModel):
    """Uma página da resposta paginada de disciplinas."""

    results: list[SuapDisciplina]
    next: str | None = None


class SuapDiarioDisciplina(BaseModel):
    """Resumo da disciplina dentro de um diário. Campos de frequência são ignorados."""

    descricao: str
    sigla: str


class SuapDiarioProfessor(BaseModel):
    nome: str


class SuapDiarioHorario(BaseModel):
    dia: str
    horario: str


class SuapDiarioLocal(BaseModel):
    sala: str | None = None


class SuapDiario(BaseModel):
    """Um item de `results` em GET /api/ensino/diarios/{semestre}/."""

    disciplina: SuapDiarioDisciplina
    professores: list[SuapDiarioProfessor] = []
    horarios: list[SuapDiarioHorario] = []
    local: SuapDiarioLocal | None = None


class SuapDiariosPage(BaseModel):
    """Uma página da resposta paginada de diários."""

    results: list[SuapDiario]
    next: str | None = None
