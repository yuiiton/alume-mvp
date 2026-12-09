import pytest

from app.api_keys.crypto import (
    InvalidEncryptedApiKeyError,
    decrypt_api_key,
    encrypt_api_key,
    mask_api_key,
)
from app.core.config import Settings


def test_criptografa_e_decifra_chave_com_segredo_dedicado():
    settings = Settings(
        jwt_secret="a" * 32,
        api_key_encryption_secret="b" * 32,
    )
    plain = "AIzaSyD-ExemploChaveGemini1234567890"

    ciphertext = encrypt_api_key(plain, settings)

    assert plain not in ciphertext
    assert decrypt_api_key(ciphertext, settings) == plain


def test_criptografa_e_decifra_derivando_de_jwt_secret_quando_dedicado_ausente():
    settings = Settings(jwt_secret="a" * 32, api_key_encryption_secret=None)
    plain = "AIzaSyD-ExemploChaveGemini1234567890"

    ciphertext = encrypt_api_key(plain, settings)
    assert decrypt_api_key(ciphertext, settings) == plain


def test_decifrar_com_segredo_diferente_falha():
    s1 = Settings(jwt_secret="a" * 32, api_key_encryption_secret="b" * 32)
    s2 = Settings(jwt_secret="a" * 32, api_key_encryption_secret="c" * 32)
    ciphertext = encrypt_api_key("AIzaSyD-ExemploChaveGemini1234567890", s1)

    with pytest.raises(InvalidEncryptedApiKeyError):
        decrypt_api_key(ciphertext, s2)


def test_mask_api_key():
    assert mask_api_key("AIzaSyD-ExemploChaveGemini1234567890") == "AIza••••7890"
    assert mask_api_key("curta") == "••••••••"
