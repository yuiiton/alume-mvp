"""Definição e validação das 10 perguntas do formulário de feedback do MVP."""

from dataclasses import dataclass
from typing import Any, Literal

from app.core.exceptions import InvalidFeedbackError

QuestionType = Literal["scale", "choice", "text"]


@dataclass(frozen=True)
class FeedbackQuestion:
    id: str
    number: int
    title: str
    prompt: str
    type: QuestionType
    required: bool = True
    options: tuple[str, ...] = ()
    scale_min: int | None = None
    scale_max: int | None = None
    max_length: int = 1000


FEEDBACK_QUESTIONS: tuple[FeedbackQuestion, ...] = (
    FeedbackQuestion(
        id="q1_nota_geral",
        number=1,
        title="Experiência geral",
        prompt="De 1 a 5, qual é a sua nota geral para a experiência usando o Alume?",
        type="scale",
        scale_min=1,
        scale_max=5,
    ),
    FeedbackQuestion(
        id="q2_clareza_dados",
        number=2,
        title="Clareza dos indicadores",
        prompt="De 1 a 5, quão fáceis de entender são as informações de limite de faltas, saldo restante e risco?",
        type="scale",
        scale_min=1,
        scale_max=5,
    ),
    FeedbackQuestion(
        id="q3_vs_suap",
        number=3,
        title="Comparação com o SUAP",
        prompt="Comparado ao SUAP ou app oficial do IFS, quanto o Alume facilita acompanhar suas faltas?",
        type="choice",
        options=(
            "Muito mais fácil",
            "Um pouco mais fácil",
            "Igual",
            "Mais difícil",
        ),
    ),
    FeedbackQuestion(
        id="q4_funcionalidade_util",
        number=4,
        title="Funcionalidade mais útil",
        prompt="Qual funcionalidade você achou mais útil até agora?",
        type="choice",
        options=(
            "Painel de risco e faltas restantes",
            "Minha agenda semanal",
            "Simulador de faltas",
            "Assistente de IA",
        ),
    ),
    FeedbackQuestion(
        id="q5_frequencia_uso",
        number=5,
        title="Frequência de uso pretendida",
        prompt="Com que frequência você usaria o Alume ao longo do período?",
        type="choice",
        options=(
            "Todos os dias",
            "Algumas vezes por semana",
            "De vez em quando",
            "Raramente ou não usaria",
        ),
    ),
    FeedbackQuestion(
        id="q6_precisao_suap",
        number=6,
        title="Confiabilidade dos dados",
        prompt="As informações exibidas (disciplinas, faltas e horários) conferem com o seu SUAP?",
        type="choice",
        options=(
            "Sim, totalmente",
            "Na maioria sim, com pequenas diferenças",
            "Ainda não conferi",
            "Encontrei dados incorretos",
        ),
    ),
    FeedbackQuestion(
        id="q7_assistente_ia",
        number=7,
        title="Experiência com o Assistente de IA",
        prompt="Você chegou a testar o Assistente Inteligente de Frequência?",
        type="choice",
        options=(
            "Sim, funcionou muito bem",
            "Sim, mas achei difícil configurar a chave",
            "Sim, mas tive algum problema",
            "Ainda não testei",
        ),
    ),
    FeedbackQuestion(
        id="q8_recomendacao",
        number=8,
        title="Recomendação",
        prompt="Você recomendaria o Alume para outros estudantes do IFS?",
        type="choice",
        options=(
            "Com certeza",
            "Provavelmente sim",
            "Talvez",
            "Provavelmente não",
        ),
    ),
    FeedbackQuestion(
        id="q9_dificuldades",
        number=9,
        title="Erros ou dificuldades",
        prompt="Encontrou algum erro, lentidão ou dificuldade em alguma tela?",
        type="text",
        required=False,
        max_length=1000,
    ),
    FeedbackQuestion(
        id="q10_sugestoes",
        number=10,
        title="Sugestões de melhoria",
        prompt="O que você melhoraria ou adicionaria no Alume?",
        type="text",
        required=False,
        max_length=1000,
    ),
)

_QUESTION_BY_ID: dict[str, FeedbackQuestion] = {q.id: q for q in FEEDBACK_QUESTIONS}


def validate_answers(raw_answers: dict[str, Any]) -> dict[str, int | str]:
    """Valida e normaliza as respostas enviadas pelo estudante contra as 10 perguntas."""
    if not isinstance(raw_answers, dict):
        raise InvalidFeedbackError("Formato de respostas inválido.")

    unknown_keys = set(raw_answers) - set(_QUESTION_BY_ID)
    if unknown_keys:
        raise InvalidFeedbackError("Foram enviadas perguntas não reconhecidas no formulário.")

    cleaned: dict[str, int | str] = {}
    for q in FEEDBACK_QUESTIONS:
        val = raw_answers.get(q.id)

        if q.type == "scale":
            if val is None or val == "":
                if q.required:
                    raise InvalidFeedbackError(f"Responda à pergunta {q.number}: {q.title}.")
                continue
            if isinstance(val, str) and val.strip().isdigit():
                val = int(val.strip())
            if isinstance(val, bool) or not isinstance(val, int):
                raise InvalidFeedbackError(f"A pergunta {q.number} exige uma nota numérica.")
            assert q.scale_min is not None and q.scale_max is not None
            if not (q.scale_min <= val <= q.scale_max):
                raise InvalidFeedbackError(
                    f"A nota da pergunta {q.number} deve estar entre {q.scale_min} e {q.scale_max}."
                )
            cleaned[q.id] = val

        elif q.type == "choice":
            if not isinstance(val, str) or not val.strip():
                if q.required:
                    raise InvalidFeedbackError(f"Selecione uma opção na pergunta {q.number}: {q.title}.")
                continue
            choice = val.strip()
            if choice not in q.options:
                raise InvalidFeedbackError(f"Opção inválida selecionada na pergunta {q.number}.")
            cleaned[q.id] = choice

        elif q.type == "text":
            if val is None:
                continue
            if not isinstance(val, str):
                raise InvalidFeedbackError(f"Texto inválido na pergunta {q.number}.")
            text = val.strip()
            if not text:
                if q.required:
                    raise InvalidFeedbackError(f"Preencha a pergunta {q.number}: {q.title}.")
                continue
            if len(text) > q.max_length:
                raise InvalidFeedbackError(
                    f"A resposta da pergunta {q.number} deve ter no máximo {q.max_length} caracteres."
                )
            cleaned[q.id] = text

    return cleaned
