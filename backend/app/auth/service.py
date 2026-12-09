"""Orquestração dos fluxos de autenticação (F01 e F05)."""

import logging
import time
from dataclasses import dataclass

from app.auth.jwt import (
    InvalidAlumeTokenError,
    InvalidSuapTokenError,
    decode_alume_jwt,
    issue_alume_jwt,
    read_suap_token_expiration,
)
from app.auth.session import SessionStore, generate_sid
from app.core.config import Settings
from app.core.exceptions import SessionServiceUnavailableError, SuapUnavailableError
from app.disciplines.cache import AcademicCacheStore
from app.integrations.suap.client import SuapClient

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LoginResult:
    jwt: str
    ttl_seconds: int


class AuthService:
    def __init__(
        self,
        suap: SuapClient,
        sessions: SessionStore,
        settings: Settings,
        academic_cache: AcademicCacheStore | None = None,
    ) -> None:
        self._suap = suap
        self._sessions = sessions
        self._settings = settings
        self._academic_cache = academic_cache

    async def login(
        self,
        username: str,
        password: str,
        *,
        previous_token: str | None = None,
    ) -> LoginResult:
        """F01 — Autentica o estudante no SUAP e abre a sessão no Alume.

        A senha só existe nesta função e na chamada ao SUAP; não é armazenada nem registrada.
        Se já houver um cookie de sessão anterior válido, a sessão antiga é revogada.
        """
        # 1-3. SUAP valida as credenciais. O refresh token já é descartado no mapper.
        auth = await self._suap.authenticate(username, password)
        matricula = (auth.username or username).strip()

        # 4-5. Expiração do token do SUAP define o TTL da sessão e o exp do JWT do Alume.
        try:
            exp = read_suap_token_expiration(auth.access_token)
        except InvalidSuapTokenError:
            logger.warning("Access token do SUAP sem expiração utilizável.")
            raise SuapUnavailableError() from None

        ttl_seconds = exp - int(time.time())
        if ttl_seconds <= 0:
            logger.warning("SUAP devolveu um access token já expirado.")
            raise SuapUnavailableError()

        # 6. Sessão no Redis. Se falhar, levanta SessionServiceUnavailableError e
        #    nenhum JWT é emitido.
        sid = generate_sid()
        await self._sessions.create(sid, matricula, auth.access_token, ttl_seconds)

        # Garante renovação dos dados acadêmicos a cada novo login.
        if self._academic_cache is not None:
            await self._academic_cache.delete(matricula)

        # Se o usuário já tinha uma sessão ativa no navegador, evita deixar sessão órfã no Redis.
        if previous_token:
            await self._drop_previous_session(previous_token)

        # 7. Só agora, com a sessão confirmada, o JWT do Alume é emitido.
        token = issue_alume_jwt(sid, exp, self._settings)
        return LoginResult(jwt=token, ttl_seconds=ttl_seconds)

    async def _drop_previous_session(self, previous_token: str) -> None:
        try:
            claims = decode_alume_jwt(previous_token, self._settings)
        except InvalidAlumeTokenError:
            return
        try:
            await self._sessions.delete(claims["sid"])
        except SessionServiceUnavailableError:
            logger.warning("Não foi possível remover a sessão anterior durante o re-login.")

    async def logout(self, token: str | None) -> None:
        """F05 — Encerra a sessão.

        JWT ausente, inválido ou expirado é tratado como sessão já encerrada (FA01).
        Se o Redis estiver indisponível, SessionServiceUnavailableError é propagado (FA02).
        """
        if not token:
            return

        try:
            claims = decode_alume_jwt(token, self._settings)
        except InvalidAlumeTokenError:
            return

        matricula: str | None = None
        if self._academic_cache is not None:
            session = await self._sessions.get(claims["sid"])
            if session is not None:
                matricula = session.matricula

        await self._sessions.delete(claims["sid"])

        if self._academic_cache is not None and matricula is not None:
            await self._academic_cache.delete(matricula)
