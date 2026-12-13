from typing import List, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User, UserRole


class SingleAdminViolationError(ValueError):
    """Raised when an operation would create or leave more than one Admin user."""

    def __init__(self, message: str = "Only one Admin account is permitted") -> None:
        super().__init__(message)


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Return the user matching the given email, or None if not found."""
    return db.query(User).filter(User.email == email).first()


def get_admin_users(db: Session) -> List[User]:
    """Return all users currently assigned the Admin role."""
    return db.query(User).filter(User.role == UserRole.ADMIN).all()


def create_user(
    db: Session,
    *,
    name: str,
    email: str,
    hashed_password: str,
    role: UserRole = UserRole.USER,
) -> User:
    """Create and persist a new User record, enforcing the single-Admin invariant."""
    if role == UserRole.ADMIN and get_admin_users(db):
        raise SingleAdminViolationError()

    user = User(
        name=name,
        email=email,
        hashed_password=hashed_password,
        role=role,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise
    db.refresh(user)
    return user


def update_admin_account(
    db: Session,
    user: User,
    *,
    role: UserRole = UserRole.ADMIN,
    hashed_password: Optional[str] = None,
) -> User:
    """Update a user's role and/or password hash while enforcing the single-Admin invariant."""
    if role == UserRole.ADMIN:
        other_admins = [admin for admin in get_admin_users(db) if admin.id != user.id]
        if other_admins:
            raise SingleAdminViolationError()

    user.role = role
    if hashed_password is not None:
        user.hashed_password = hashed_password

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise
    db.refresh(user)
    return user
