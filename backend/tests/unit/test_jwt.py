import base64
from datetime import datetime, timedelta, timezone
import json

import pytest

from app.core import security


def _require_jwt_helpers():
    create_fn = getattr(security, "create_access_token", None)
    verify_fn = getattr(security, "verify_access_token", None)
    assert callable(create_fn), "create_access_token is not implemented in app.core.security"
    assert callable(verify_fn), "verify_access_token is not implemented in app.core.security"
    return create_fn, verify_fn


def _decode_jwt_payload_segment(token: str) -> dict:
    """Decode the middle base64url JWT payload segment without signature verification."""
    parts = token.split(".")
    assert len(parts) == 3
    payload_b64 = parts[1]
    padded = payload_b64 + "=" * (-len(payload_b64) % 4)
    return json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))


def test_generate_valid_jwt_token():
    """create_access_token should produce a 3-part dot-separated JWT string."""
    create_access_token, _ = _require_jwt_helpers()

    token = create_access_token(data={"sub": "alice@example.com", "role": "User"})

    assert isinstance(token, str)
    parts = token.split(".")
    assert len(parts) == 3
    assert all(len(part) > 0 for part in parts)


def test_jwt_contains_correct_user_identity():
    """Generated JWT should embed the expected user identity and role claims."""
    create_access_token, verify_access_token = _require_jwt_helpers()

    token = create_access_token(data={"sub": "alice@example.com", "role": "User"})
    payload = verify_access_token(token)

    assert payload["sub"] == "alice@example.com"
    assert payload["role"] == "User"


def test_jwt_has_expiration_time():
    """Generated JWT should include an expiration timestamp in the future."""
    create_access_token, _ = _require_jwt_helpers()

    now_ts = int(datetime.now(timezone.utc).timestamp())
    token = create_access_token(data={"sub": "alice@example.com", "role": "User"})
    raw_payload = _decode_jwt_payload_segment(token)

    assert "exp" in raw_payload
    assert isinstance(raw_payload["exp"], (int, float))
    assert raw_payload["exp"] > now_ts


def test_verify_valid_jwt_token_succeeds():
    """verify_access_token should return decoded claims for a valid token."""
    create_access_token, verify_access_token = _require_jwt_helpers()

    token = create_access_token(data={"sub": "bob@example.com", "role": "Admin"})
    payload = verify_access_token(token)

    assert payload["sub"] == "bob@example.com"
    assert payload["role"] == "Admin"


def test_reject_expired_jwt_token():
    """verify_access_token should reject tokens whose expiration time is in the past."""
    create_access_token, verify_access_token = _require_jwt_helpers()

    expired_token = create_access_token(
        data={"sub": "alice@example.com", "role": "User"},
        expires_delta=timedelta(seconds=-10),
    )

    with pytest.raises(ValueError):
        verify_access_token(expired_token)


def test_reject_jwt_with_invalid_signature():
    """verify_access_token should reject a token whose signature was tampered with."""
    create_access_token, verify_access_token = _require_jwt_helpers()

    token = create_access_token(data={"sub": "alice@example.com", "role": "User"})
    header, payload_part, signature = token.split(".")
    flipped_char = "B" if signature[0] != "B" else "A"
    tampered_token = f"{header}.{payload_part}.{flipped_char}{signature[1:]}"

    with pytest.raises(ValueError):
        verify_access_token(tampered_token)


@pytest.mark.parametrize(
    "malformed_token",
    [
        "",
        "not-a-jwt",
        "only.two",
        "too.many.parts.here",
        "invalid!.base64!.sig!",
    ],
)
def test_reject_malformed_jwt_token(malformed_token):
    """verify_access_token should reject malformed or non-JWT strings."""
    _, verify_access_token = _require_jwt_helpers()

    with pytest.raises(ValueError):
        verify_access_token(malformed_token)


@pytest.mark.parametrize(
    "claims",
    [
        {"role": "User"},
        {"sub": "", "role": "User"},
    ],
)
def test_reject_jwt_missing_required_identity_claims(claims):
    """verify_access_token should reject tokens lacking a non-empty 'sub' claim."""
    create_access_token, verify_access_token = _require_jwt_helpers()

    token = create_access_token(data=claims)

    with pytest.raises(ValueError):
        verify_access_token(token)


@pytest.mark.parametrize(
    "claims",
    [
        {"sub": "alice@example.com"},
        {"sub": "alice@example.com", "role": "SuperAdmin"},
        {"sub": "alice@example.com", "role": ""},
        {"sub": "alice@example.com", "role": None},
    ],
)
def test_reject_jwt_missing_or_invalid_role_claim(claims):
    """verify_access_token should reject tokens without an allowed UserRole claim."""
    create_access_token, verify_access_token = _require_jwt_helpers()

    token = create_access_token(data=claims)

    with pytest.raises(ValueError):
        verify_access_token(token)


def test_reject_unsigned_alg_none_jwt_token():
    """verify_access_token must reject unsigned tokens using alg='none'."""
    _, verify_access_token = _require_jwt_helpers()

    header = base64.urlsafe_b64encode(
        json.dumps({"alg": "none", "typ": "JWT"}).encode("utf-8")
    ).rstrip(b"=").decode("utf-8")
    payload = base64.urlsafe_b64encode(
        json.dumps(
            {
                "sub": "alice@example.com",
                "role": "Admin",
                "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
            }
        ).encode("utf-8")
    ).rstrip(b"=").decode("utf-8")
    unsigned_token = f"{header}.{payload}."

    with pytest.raises(ValueError):
        verify_access_token(unsigned_token)
