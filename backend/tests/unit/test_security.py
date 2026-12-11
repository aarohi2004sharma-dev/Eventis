import pytest

from app.core.security import hash_password


def test_hash_password_empty_string_raises_value_error():
    """Calling hash_password with an empty string should raise ValueError."""
    with pytest.raises(ValueError):
        hash_password("")


def test_hash_password_produces_salted_hash():
    """hash_password should return a non-plaintext, uniquely salted hash."""
    first_hash = hash_password("StrongPassword123")
    second_hash = hash_password("StrongPassword123")

    assert first_hash != "StrongPassword123"
    assert first_hash.startswith("pbkdf2_sha256$")
    assert first_hash != second_hash
