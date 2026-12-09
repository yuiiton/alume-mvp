"""Exceções de domínio da aplicação e handlers globais.

Todas as respostas de erro seguem o formato:
    {"error": {"code": "CODIGO_DO_ERRO", "message": "Mensagem para o usuário."}}
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AlumeError(Exception):
    """Erro base. Cada subclasse define o status HTTP, o código e a mensagem padrão."""

    status_code = 500
    code = "INTERNAL_ERROR"
    message = "Ocorreu um erro inesperado."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.message
        super().__init__(self.message)


class InvalidCredentialsError(AlumeError):
    status_code = 401
    code = "INVALID_CREDENTIALS"
    message = "Matrícula ou senha inválidas."


class SuapUnavailableError(AlumeError):
    status_code = 503
    code = "SUAP_UNAVAILABLE"
    message = "O serviço de autenticação está temporariamente indisponível."


class SessionServiceUnavailableError(AlumeError):
    status_code = 503
    code = "SESSION_SERVICE_UNAVAILABLE"
    message = "O serviço de sessão está temporariamente indisponível."


class UnauthorizedError(AlumeError):
    status_code = 401
    code = "UNAUTHORIZED"
    message = "Sessão inválida ou expirada."


class SuapTokenRejectedError(UnauthorizedError):
    """O SUAP recusou o access token guardado na sessão antes do prazo esperado."""


class DisciplineNotFoundError(AlumeError):
    status_code = 404
    code = "DISCIPLINE_NOT_FOUND"
    message = "Disciplina não encontrada no período letivo atual."


class AcademicCacheEmptyError(AlumeError):
    status_code = 409
    code = "ACADEMIC_DATA_NOT_CACHED"
    message = "Os dados acadêmicos ainda não estão em cache. Acesse o Dashboard ou sincronize seus dados primeiro."


class ForbiddenOriginError(AlumeError):
    status_code = 403
    code = "FORBIDDEN_ORIGIN"
    message = "Origem da requisição não autorizada."


class RateLimitExceededError(AlumeError):
    status_code = 429
    code = "RATE_LIMIT_EXCEEDED"
    message = "Muitas tentativas de login. Aguarde um minuto e tente novamente."


class ApiKeyNotConfiguredError(AlumeError):
    status_code = 400
    code = "API_KEY_NOT_CONFIGURED"
    message = "Configure sua chave de API do Gemini antes de usar o assistente."


class InvalidGeminiApiKeyError(AlumeError):
    status_code = 400
    code = "INVALID_GEMINI_API_KEY"
    message = "A chave de API do Gemini configurada é inválida ou não possui permissão."


class GeminiRateLimitError(AlumeError):
    status_code = 429
    code = "GEMINI_RATE_LIMIT"
    message = "Limite de requisições da sua chave do Gemini atingido. Tente novamente em instantes."


class GeminiUnavailableError(AlumeError):
    status_code = 503
    code = "GEMINI_UNAVAILABLE"
    message = "O assistente está temporariamente indisponível. Tente novamente em instantes."


class GeminiTimeoutError(AlumeError):
    status_code = 504
    code = "GEMINI_TIMEOUT"
    message = "O assistente demorou mais que o esperado para responder. Tente novamente."


class FeedbackForbiddenError(AlumeError):
    status_code = 403
    code = "FEEDBACK_FORBIDDEN"
    message = "Acesso restrito: apenas a matrícula administradora pode visualizar os insights."


class InvalidFeedbackError(AlumeError):
    status_code = 422
    code = "INVALID_FEEDBACK"
    message = "Revise as respostas do formulário de feedback."


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AlumeError)
    async def _alume_error_handler(_: Request, exc: AlumeError) -> JSONResponse:
        return _error_response(exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def _validation_error_handler(_: Request, __: RequestValidationError) -> JSONResponse:
        # Não devolvemos o "input" do erro padrão do FastAPI, pois ele pode conter dados sensíveis (ex.: senha ou API key).
        return _error_response(422, "VALIDATION_ERROR", "Dados inválidos na requisição.")
