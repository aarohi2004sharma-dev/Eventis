from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any, Dict, Optional

import jwt

from app.core.config import settings
from app.models.user import UserRole

PBKDF2_ALGORITHM = "sha256"
PBKDF2_ITERATIONS = 600_000
SALT_BYTES = 16
ALLOWED_USER_ROLES = {role.value for role in UserRole}


def hash_password(password: str) -> str:
    """Hash a plaintext password with a random per-user salt using PBKDF2-HMAC-SHA256."""
    if not password:
        raise ValueError("Password must not be empty")

    salt = secrets.token_bytes(SALT_BYTES)
    derived_key = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_{PBKDF2_ALGORITHM}${PBKDF2_ITERATIONS}${salt.hex()}${derived_key.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Safely verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    if (
        not plain_password
        or not stored_hash
        or not isinstance(plain_password, str)
        or not isinstance(stored_hash, str)
    ):
        return False

    parts = stored_hash.split("$")
    if len(parts) != 4:
        return False

    scheme, iterations_str, salt_hex, expected_hash_hex = parts
    if scheme != f"pbkdf2_{PBKDF2_ALGORITHM}":
        return False

    try:
        iterations = int(iterations_str)
        if iterations <= 0:
            return False
        salt = bytes.fromhex(salt_hex)
        expected_hash = bytes.fromhex(expected_hash_hex)
    except ValueError:
        return False

    if not salt or not expected_hash:
        return False

    computed_hash = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM,
        plain_password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(computed_hash, expected_hash)


def create_access_token(
    data: Dict[str, Any], expires_delta: Optional[timedelta] = None
) -> str:
    """Create a signed JWT access token containing claims and an expiration time."""
    to_encode = data.copy()
    expire_at = datetime.now(timezone.utc) + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    to_encode["exp"] = int(expire_at.timestamp())

    return jwt.encode(
        to_encode,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def verify_access_token(token: str) -> Dict[str, Any]:
    """Verify JWT signature, algorithm, expiration, and required identity/role claims."""
    if not token or not isinstance(token, str):
        raise ValueError("Invalid authentication token")

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub", "role"], "verify_signature": True},
        )
    except jwt.InvalidTokenError as exc:
        raise ValueError("Invalid or expired authentication token") from exc

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("Token missing required subject claim")

    role = payload.get("role")
    if not isinstance(role, str) or role not in ALLOWED_USER_ROLES:
        raise ValueError("Token missing or invalid role claim")

    return payload
