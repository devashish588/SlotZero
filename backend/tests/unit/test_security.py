from app.core.security import (
    UNUSABLE_PASSWORD,
    hash_password,
    hash_token,
    new_token,
    verify_password,
)


def test_hash_round_trip() -> None:
    stored = hash_password("correct horse battery")
    assert stored.startswith("scrypt$")
    assert verify_password("correct horse battery", stored)


def test_wrong_password_rejected() -> None:
    assert not verify_password("nope-nope-nope", hash_password("correct horse battery"))


def test_same_password_gets_different_salts() -> None:
    assert hash_password("same-password-1") != hash_password("same-password-1")


def test_unusable_marker_never_verifies() -> None:
    assert not verify_password("", UNUSABLE_PASSWORD)
    assert not verify_password("!", UNUSABLE_PASSWORD)


def test_garbage_hash_is_false_not_error() -> None:
    assert not verify_password("x", "not-a-hash")


def test_tokens_are_long_and_hashing_is_stable() -> None:
    token = new_token()
    assert len(token) >= 40
    assert hash_token(token) == hash_token(token)
    assert hash_token(token) != token
