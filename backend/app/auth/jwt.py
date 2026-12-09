"""Emissão e validação do JWT do Alume, e leitura da expiração do token do SUAP."""

import jwt

from app.core.config import Settings


class InvalidAlumeTokenError(Exception):
    """JWT do Alume inválido, malformado, com assinatura errada ou expirado."""


class InvalidSuapTokenError(Exception):
    """Access token do SUAP sem claim `exp` utilizável."""


def read_suap_token_expiration(access_token: str) -> int:
    """Lê o claim `exp` (epoch, em segundos) do access token do SUAP.

    A assinatura não é verificada: o token acabou de ser recebido do SUAP por uma
    conexão HTTPS iniciada pelo backend, e o Alume só precisa saber quando ele expira.
    """
    try:
        claims = jwt.decode(
            access_token,
            options={"verify_signature": False, "verify_exp": False},
        )
    except jwt.PyJWTError as exc:
        raise InvalidSuapTokenError("Access token do SUAP ilegível.") from exc

    exp = claims.get("exp")
    if isinstance(exp, bool) or not isinstance(exp, (int, float)):
        raise InvalidSuapTokenError("Access token do SUAP sem claim exp.")
    return int(exp)


def issue_alume_jwt(sid: str, exp: int, settings: Settings) -> str:
    """Emite o JWT do Alume com os claims `sid` e `exp`."""
    return jwt.encode(
        {"sid": sid, "exp": exp},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_alume_jwt(token: str, settings: Settings) -> dict:
    """Valida assinatura e expiração do JWT do Alume e devolve os claims."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sid"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidAlumeTokenError("JWT do Alume inválido ou expirado.") from exc

    if not isinstance(claims.get("sid"), str) or not claims["sid"]:
        raise InvalidAlumeTokenError("JWT do Alume com sid inválido.")
    return claims
