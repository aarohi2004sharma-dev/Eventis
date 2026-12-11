from datetime import datetime

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.user import User


def test_create_user_success(db_session):
    """A valid User should be persisted with an auto-generated primary key."""
    user = User(
        name="Alice Johnson",
        email="alice@example.com",
        hashed_password="hashed_secret_password",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert user.id is not None
    assert user.name == "Alice Johnson"
    assert user.email == "alice@example.com"
    assert user.hashed_password == "hashed_secret_password"


def test_retrieve_user_from_database(db_session):
    """A persisted User should be retrievable by query from the database."""
    user = User(
        name="Bob Smith",
        email="bob@example.com",
        hashed_password="hashed_bob_password",
    )
    db_session.add(user)
    db_session.commit()

    retrieved = db_session.query(User).filter(User.email == "bob@example.com").first()

    assert retrieved is not None
    assert retrieved.id == user.id
    assert retrieved.name == "Bob Smith"
    assert retrieved.email == "bob@example.com"


def test_user_email_must_be_unique(db_session):
    """Creating two Users with the same email should raise IntegrityError."""
    user_one = User(
        name="User One",
        email="duplicate@example.com",
        hashed_password="password_one",
    )
    user_two = User(
        name="User Two",
        email="duplicate@example.com",
        hashed_password="password_two",
    )
    db_session.add(user_one)
    db_session.commit()

    db_session.add(user_two)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_email_cannot_be_null(db_session):
    """Creating a User without an email should raise IntegrityError."""
    user = User(
        name="No Email",
        email=None,
        hashed_password="hashed_password",
    )
    db_session.add(user)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_name_cannot_be_null(db_session):
    """Creating a User without a name should raise IntegrityError."""
    user = User(
        name=None,
        email="noname@example.com",
        hashed_password="hashed_password",
    )
    db_session.add(user)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_hashed_password_cannot_be_null(db_session):
    """Creating a User without a hashed_password should raise IntegrityError."""
    user = User(
        name="No Password",
        email="nopass@example.com",
        hashed_password=None,
    )
    db_session.add(user)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_default_role_is_user(db_session):
    """User role should default to 'User' when not specified."""
    user = User(
        name="Default Role User",
        email="defaultrole@example.com",
        hashed_password="hashed_password",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert user.role == "User"


def test_user_admin_role_can_be_assigned(db_session):
    """User role should accept 'Admin' when explicitly provided."""
    admin = User(
        name="Admin User",
        email="admin@example.com",
        hashed_password="hashed_admin_password",
        role="Admin",
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)

    assert admin.role == "Admin"


def test_user_created_at_is_auto_generated(db_session):
    """created_at should be automatically populated upon User creation."""
    user = User(
        name="Timestamp User",
        email="timestamp@example.com",
        hashed_password="hashed_password",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert user.created_at is not None
    assert isinstance(user.created_at, datetime)
