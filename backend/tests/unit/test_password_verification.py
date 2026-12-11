import pytest

from app.core import security
from app.core.security import hash_password


def _require_verify_password():
    verify_fn = getattr(security, "verify_password", None)
    assert callable(verify_fn), "verify_password is not implemented in app.core.security"
    return verify_fn


def test_verify_password_matches_correct_password():
    """verify_password should return True when plain password matches stored hash."""
    verify_password = _require_verify_password()
    stored_hash = hash_password("StrongPassword123")

    assert verify_password("StrongPassword123", stored_hash) is True


def test_verify_password_rejects_incorrect_password():
    """verify_password should return False when plain password does not match hash."""
    verify_password = _require_verify_password()
    stored_hash = hash_password("StrongPassword123")

    assert verify_password("WrongPassword123", stored_hash) is False


def test_verify_password_rejects_empty_password():
    """verify_password should safely return False for an empty password."""
    verify_password = _require_verify_password()
    stored_hash = hash_password("StrongPassword123")

    assert verify_password("", stored_hash) is False


@pytest.mark.parametrize(
    "malformed_hash",
    [
        "",
        "not-a-valid-hash",
        "pbkdf2_sha256$not_an_int$00112233$44556677",
        "pbkdf2_sha256$600000$not_hex!$also_not_hex!",
        "bcrypt$12$incomplete",
    ],
)
def test_verify_password_handles_malformed_hash_safely(malformed_hash):
    """verify_password should safely return False for invalid or malformed hashes."""
    verify_password = _require_verify_password()

    assert verify_password("StrongPassword123", malformed_hash) is False
