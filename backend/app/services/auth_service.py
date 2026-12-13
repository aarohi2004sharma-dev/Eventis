from dataclasses import dataclass
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.repositories.user_repository import SingleAdminViolationError
from app.schemas.user import UserLogin, UserRegister

MAIN_ADMIN_EMAIL = "admin@gmail.com"
DEFAULT_ADMIN_NAME = "Eventis Admin"
MIN_ADMIN_PASSWORD_LENGTH = 8


class EmailAlreadyExistsError(Exception):
    """Raised when attempting to register with an email already in use."""

    def __init__(self, message: str = "A user with this email already exists") -> None:
        super().__init__(message)


class InvalidCredentialsError(Exception):
    """Raised when login credentials are invalid without revealing account existence."""

    def __init__(self, message: str = "Invalid email or password") -> None:
        super().__init__(message)


class AdminProvisioningError(Exception):
    """Raised when owner-controlled Admin provisioning input or state is invalid."""


class AdminPromotionRequiredError(AdminProvisioningError):
    """Raised when the fixed Admin email exists as a User without explicit promotion."""


@dataclass(frozen=True)
class AdminProvisioningResult:
    """Outcome returned by owner-controlled single-Admin provisioning."""

    user: User
    status: str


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


def _validate_admin_password(password: Optional[str]) -> str:
    """Ensure an explicitly provided Admin password meets minimum length rules."""
    if not isinstance(password, str) or len(password) < MIN_ADMIN_PASSWORD_LENGTH:
        raise AdminProvisioningError(
            f"Admin password must be at least {MIN_ADMIN_PASSWORD_LENGTH} characters long"
        )
    return password


def provision_single_admin(
    db: Session,
    *,
    email: str = MAIN_ADMIN_EMAIL,
    password: Optional[str] = None,
    name: str = DEFAULT_ADMIN_NAME,
    promote_existing: bool = False,
    reset_password: bool = False,
) -> AdminProvisioningResult:
    """Provision or explicitly promote the single owner-controlled Admin account."""
    normalized_email = str(email).strip().lower()
    if normalized_email != MAIN_ADMIN_EMAIL:
        raise AdminProvisioningError(
            f"Only the designated main Admin email ({MAIN_ADMIN_EMAIL}) is allowed"
        )

    existing_admins = user_repository.get_admin_users(db)
    conflicting_admins = [
        admin for admin in existing_admins if admin.email != MAIN_ADMIN_EMAIL
    ]
    if conflicting_admins or len(existing_admins) > 1:
        raise SingleAdminViolationError()

    existing_user = user_repository.get_user_by_email(db, MAIN_ADMIN_EMAIL)

    if existing_user is None:
        validated_password = _validate_admin_password(password)
        cleaned_name = str(name).strip() or DEFAULT_ADMIN_NAME
        admin_user = user_repository.create_user(
            db,
            name=cleaned_name,
            email=MAIN_ADMIN_EMAIL,
            hashed_password=hash_password(validated_password),
            role=UserRole.ADMIN,
        )
        return AdminProvisioningResult(user=admin_user, status="created")

    new_hash = (
        hash_password(_validate_admin_password(password)) if reset_password else None
    )

    if existing_user.role == UserRole.ADMIN:
        if new_hash is None:
            return AdminProvisioningResult(user=existing_user, status="unchanged")
        updated = user_repository.update_admin_account(
            db,
            existing_user,
            role=UserRole.ADMIN,
            hashed_password=new_hash,
        )
        return AdminProvisioningResult(user=updated, status="password_updated")

    if not promote_existing:
        raise AdminPromotionRequiredError(
            f"Account '{MAIN_ADMIN_EMAIL}' already exists as a User. "
            "Re-run with --promote to promote it to Admin without altering its password."
        )

    promoted = user_repository.update_admin_account(
        db,
        existing_user,
        role=UserRole.ADMIN,
        hashed_password=new_hash,
    )
    return AdminProvisioningResult(user=promoted, status="promoted")
