"""Cliente HTTP assíncrono do SUAP."""

import asyncio
import logging

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.core.exceptions import (
    InvalidCredentialsError,
    SuapTokenRejectedError,
    SuapUnavailableError,
)
from app.integrations.suap.mapper import (
    DiarioDisciplina,
    Disciplina,
    Periodo,
    SuapAuthResult,
    to_auth_result,
    to_diario,
    to_disciplina,
    to_periodo,
)
from app.integrations.suap.schemas import (
    SuapDiariosPage,
    SuapDisciplinasPage,
    SuapPeriodosPage,
    SuapTokenPairResponse,
)

logger = logging.getLogger(__name__)

# O SUAP responde 401 (e, em alguns casos, 400) quando as credenciais são rejeitadas.
_CREDENTIAL_REJECTION_STATUSES = {400, 401}

_ACADEMIC_UNAVAILABLE_MESSAGE = "O serviço de consulta acadêmica está temporariamente indisponível."

# Trava de segurança contra paginação infinita (50 páginas é muito acima do realista).
_MAX_PAGES = 50


class SuapClient:
    def __init__(self, settings: Settings, http_client: httpx.AsyncClient | None = None) -> None:
        self._base_url = settings.suap_base_url
        self._timeout = settings.suap_timeout_seconds
        self._max_retries = settings.suap_max_retries
        self._http_client = http_client

    async def authenticate(self, username: str, password: str) -> SuapAuthResult:
        """Autentica no SUAP (POST /api/token/pair).

        Raises:
            InvalidCredentialsError: o SUAP rejeitou a matrícula ou a senha.
            SuapUnavailableError: falha de comunicação ou resposta inesperada do SUAP.
        """
        response = await self._request_with_retry(
            "POST",
            "/api/token/pair",
            json={"username": username, "password": password},
        )

        if response.status_code in _CREDENTIAL_REJECTION_STATUSES:
            raise InvalidCredentialsError()

        if response.status_code != 200:
            # Nunca registramos corpo da resposta nem credenciais, apenas o status.
            logger.warning("SUAP respondeu status inesperado na autenticação: %s", response.status_code)
            raise SuapUnavailableError()

        try:
            dto = SuapTokenPairResponse.model_validate(response.json())
        except (ValueError, ValidationError):
            logger.warning("Resposta de autenticação do SUAP fora do formato esperado.")
            raise SuapUnavailableError() from None

        return to_auth_result(dto)

    async def list_periods(self, access_token: str) -> list[Periodo]:
        """Lista os períodos letivos (GET /api/ensino/periodos/).

        Percorre todas as páginas (`page + 1`) enquanto `next` não for nulo para garantir
        a lista mais atualizada e identificar corretamente o período vigente.
        """
        periods: list[Periodo] = []

        for page in range(1, _MAX_PAGES + 1):
            response = await self._request_with_retry(
                "GET",
                "/api/ensino/periodos/",
                params={"page": page},
                headers={"Authorization": f"Bearer {access_token}"},
                unavailable_message=_ACADEMIC_UNAVAILABLE_MESSAGE,
            )

            if response.status_code == 401:
                raise SuapTokenRejectedError()

            if response.status_code != 200:
                logger.warning("SUAP respondeu status inesperado em períodos: %s", response.status_code)
                raise SuapUnavailableError(_ACADEMIC_UNAVAILABLE_MESSAGE)

            try:
                dto = SuapPeriodosPage.model_validate(response.json())
            except (ValueError, ValidationError):
                logger.warning("Resposta de períodos do SUAP fora do formato esperado.")
                raise SuapUnavailableError(_ACADEMIC_UNAVAILABLE_MESSAGE) from None

            periods.extend(to_periodo(item) for item in dto.results)

            if dto.next is None:
                return periods

        logger.warning("Paginação de períodos interrompida após %s páginas.", _MAX_PAGES)
        return periods

    async def list_disciplines(self, access_token: str, semester: str) -> list[Disciplina]:
        """Lista as disciplinas do período (GET /api/ensino/disciplinas/{semestre}/).

        Percorre todas as páginas até `next` ser nulo.

        Args:
            access_token: access token do SUAP guardado na sessão.
            semester: período no formato `AAAA.P` (ex.: `2027.1`).

        Raises:
            SuapTokenRejectedError: o SUAP recusou o token (a sessão precisa ser encerrada).
            SuapUnavailableError: falha de comunicação ou resposta inesperada do SUAP.
        """
        disciplines: list[Disciplina] = []

        for page in range(1, _MAX_PAGES + 1):
            response = await self._request_with_retry(
                "GET",
                f"/api/ensino/disciplinas/{semester}/",
                params={"page": page},
                headers={"Authorization": f"Bearer {access_token}"},
                unavailable_message=_ACADEMIC_UNAVAILABLE_MESSAGE,
            )

            if response.status_code == 401:
                raise SuapTokenRejectedError()

            if response.status_code != 200:
                logger.warning("SUAP respondeu status inesperado em disciplinas: %s", response.status_code)
                raise SuapUnavailableError(_ACADEMIC_UNAVAILABLE_MESSAGE)

            try:
                dto = SuapDisciplinasPage.model_validate(response.json())
            except (ValueError, ValidationError):
                logger.warning("Resposta de disciplinas do SUAP fora do formato esperado.")
                raise SuapUnavailableError(_ACADEMIC_UNAVAILABLE_MESSAGE) from None

            disciplines.extend(to_disciplina(item) for item in dto.results)

            if dto.next is None:
                return disciplines

        logger.warning("Paginação de disciplinas interrompida após %s páginas.", _MAX_PAGES)
        return disciplines

    async def list_diaries(self, access_token: str, semester: str) -> list[DiarioDisciplina]:
        """Lista os diários do período (GET /api/ensino/diarios/{semestre}/).

        Percorre todas as páginas até `next` ser nulo. Usa `semester` no formato `AAAA.P`.
        """
        diaries: list[DiarioDisciplina] = []

        for page in range(1, _MAX_PAGES + 1):
            response = await self._request_with_retry(
                "GET",
                f"/api/ensino/diarios/{semester}/",
                params={"page": page},
                headers={"Authorization": f"Bearer {access_token}"},
                unavailable_message=_ACADEMIC_UNAVAILABLE_MESSAGE,
            )

            if response.status_code == 401:
                raise SuapTokenRejectedError()

            if response.status_code != 200:
                logger.warning("SUAP respondeu status inesperado em diários: %s", response.status_code)
                raise SuapUnavailableError(_ACADEMIC_UNAVAILABLE_MESSAGE)

            try:
                dto = SuapDiariosPage.model_validate(response.json())
            except (ValueError, ValidationError):
                logger.warning("Resposta de diários do SUAP fora do formato esperado.")
                raise SuapUnavailableError(_ACADEMIC_UNAVAILABLE_MESSAGE) from None

            diaries.extend(to_diario(item) for item in dto.results)

            if dto.next is None:
                return diaries

        logger.warning("Paginação de diários interrompida após %s páginas.", _MAX_PAGES)
        return diaries

    async def _request_with_retry(
        self,
        method: str,
        path: str,
        *,
        unavailable_message: str | None = None,
        **kwargs,
    ) -> httpx.Response:
        """Requisição com timeout e retry apenas para falhas de rede (não para respostas HTTP)."""
        attempts = self._max_retries + 1
        last_error: Exception | None = None

        for attempt in range(attempts):
            try:
                if self._http_client is not None:
                    return await self._http_client.request(method, path, **kwargs)
                async with httpx.AsyncClient(base_url=self._base_url, timeout=self._timeout) as client:
                    return await client.request(method, path, **kwargs)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                logger.warning(
                    "Falha de comunicação com o SUAP (tentativa %s de %s): %s",
                    attempt + 1,
                    attempts,
                    type(exc).__name__,
                )
                if attempt < attempts - 1:
                    await asyncio.sleep(0.3 * (attempt + 1))

        raise SuapUnavailableError(unavailable_message) from last_error
