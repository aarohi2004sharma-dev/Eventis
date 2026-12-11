from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.schemas.user import UserLogin, UserRegister


class EmailAlreadyExistsError(Exception):
    """Raised when attempting to register with an email already in use."""

    def __init__(self, message: str = "A user with this email already exists") -> None:
        super().__init__(message)


class InvalidCredentialsError(Exception):
    """Raised when login credentials are invalid without revealing account existence."""

    def __init__(self, message: str = "Invalid email or password") -> None:
        super().__init__(message)


def register_user(db: Session, user_data: UserRegister) -> User:
    """Register a new public user with a hashed password and default User role."""
    normalized_email = str(user_data.email).strip().lower()

    if user_repository.get_user_by_email(db, normalized_email) is not None:
        raise EmailAlreadyExistsError()

    hashed_password = hash_password(user_data.password)

    try:
        return user_repository.create_user(
            db,
            name=user_data.name,
            email=normalized_email,
            hashed_password=hashed_password,
            role=UserRole.USER,
        )
    except IntegrityError as exc:
        raise EmailAlreadyExistsError() from exc


def login_user(db: Session, login_data: UserLogin) -> str:
    """Authenticate user credentials and return a signed JWT access token."""
    normalized_email = str(login_data.email).strip().lower()
    user = user_repository.get_user_by_email(db, normalized_email)

    if user is None or not verify_password(login_data.password, user.hashed_password):
        raise InvalidCredentialsError()

    role_value = user.role.value if hasattr(user.role, "value") else str(user.role)
    return create_access_token(data={"sub": user.email, "role": role_value})
