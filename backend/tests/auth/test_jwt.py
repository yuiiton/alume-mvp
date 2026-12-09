import time

import jwt
import pytest

from app.auth.jwt import (
    InvalidAlumeTokenError,
    InvalidSuapTokenError,
    decode_alume_jwt,
    issue_alume_jwt,
    read_suap_token_expiration,
)
from tests.conftest import make_suap_access_token


def test_emite_e_decodifica_jwt_com_sid_e_exp(settings):
    exp = int(time.time()) + 600
    token = issue_alume_jwt("abc123", exp, settings)

    claims = decode_alume_jwt(token, settings)

    assert claims["sid"] == "abc123"
    assert claims["exp"] == exp


def test_rejeita_jwt_expirado(settings):
    token = issue_alume_jwt("abc123", int(time.time()) - 10, settings)
    with pytest.raises(InvalidAlumeTokenError):
        decode_alume_jwt(token, settings)


def test_rejeita_assinatura_invalida(settings):
    token = jwt.encode({"sid": "x", "exp": int(time.time()) + 600}, "outro-segredo-qualquer-com-32-chars!!", algorithm="HS256")
    with pytest.raises(InvalidAlumeTokenError):
        decode_alume_jwt(token, settings)


def test_rejeita_jwt_sem_sid(settings):
    token = jwt.encode({"exp": int(time.time()) + 600}, settings.jwt_secret, algorithm="HS256")
    with pytest.raises(InvalidAlumeTokenError):
        decode_alume_jwt(token, settings)


def test_rejeita_token_malformado(settings):
    with pytest.raises(InvalidAlumeTokenError):
        decode_alume_jwt("isto-nao-e-um-jwt", settings)


def test_le_expiracao_do_token_do_suap():
    token = make_suap_access_token(expires_in=1000)
    exp = read_suap_token_expiration(token)
    assert abs(exp - (int(time.time()) + 1000)) <= 2


def test_token_do_suap_sem_exp_e_rejeitado():
    token = jwt.encode({"user_id": 1}, "chave-fake-com-mais-de-32-caracteres!!", algorithm="HS256")
    with pytest.raises(InvalidSuapTokenError):
        read_suap_token_expiration(token)


def test_token_do_suap_ilegivel_e_rejeitado():
    with pytest.raises(InvalidSuapTokenError):
        read_suap_token_expiration("lixo")
