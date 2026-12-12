"""FastAPI dependencies for authentication and role-based authorization.

Database user records are always treated as the single source of truth for
user existence and role permissions rather than trusting JWT role claims.
"""

from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import verify_access_token
from app.database.session import get_db
from app.models.user import User, UserRole
from app.repositories import user_repository

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized_exception() -> HTTPException:
    """Build a standard HTTP 401 exception for invalid or missing bearer auth."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate the Bearer JWT and return the authoritative database User."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials.strip()
    ):
        raise _unauthorized_exception()

    try:
        payload = verify_access_token(credentials.credentials)
    except ValueError as exc:
        raise _unauthorized_exception() from exc

    email = str(payload["sub"]).strip().lower()
    user = user_repository.get_user_by_email(db, email)
    if user is None:
        raise _unauthorized_exception()

    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated database user holds the Admin role."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user
