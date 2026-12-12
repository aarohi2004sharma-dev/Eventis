from datetime import timedelta

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
import pytest

from app.core.security import create_access_token, hash_password
from app.database.session import get_db
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.schemas.user import UserResponse


def _load_get_current_user():
    """Load get_current_user lazily so pytest collection succeeds during RED."""
    try:
        from app.core import dependencies
    except ImportError as exc:
        pytest.fail(f"Authorization dependencies module not implemented yet: {exc}")

    get_current_user = getattr(dependencies, "get_current_user", None)
    assert callable(get_current_user), (
        "get_current_user is not implemented in app.core.dependencies"
    )
    return get_current_user


def _create_dependency_test_client(db_session) -> TestClient:
    """Build a test-only FastAPI client with a route protected by get_current_user."""
    get_current_user = _load_get_current_user()
    test_app = FastAPI()

    @test_app.get("/_test/me", response_model=UserResponse)
    def read_me(current_user: User = Depends(get_current_user)) -> UserResponse:
        return UserResponse.model_validate(current_user)

    def _override_get_db():
        yield db_session

    test_app.dependency_overrides[get_db] = _override_get_db
    return TestClient(test_app)


def _seed_user(
    db_session,
    *,
    email: str = "alice@example.com",
    name: str = "Alice Johnson",
    role: UserRole = UserRole.USER,
) -> User:
    """Create a user directly in the test database."""
    return user_repository.create_user(
        db_session,
        name=name,
        email=email,
        hashed_password=hash_password("StrongPassword123"),
        role=role,
    )


def test_get_current_user_loads_user_from_database(db_session):
    """Valid JWT should load the current user record from the database."""
    client = _create_dependency_test_client(db_session)
    user = _seed_user(db_session, name="Original Name")
    token = create_access_token(data={"sub": user.email, "role": "User"})

    # Update DB record after token creation to verify DB lookup is authoritative
    user.name = "Updated DB Name"
    db_session.commit()

    response = client.get("/_test/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == user.id
    assert data["email"] == "alice@example.com"
    assert data["name"] == "Updated DB Name"
    assert data["role"] == "User"


def test_get_current_user_rejects_missing_authorization_header(db_session):
    """Missing Authorization header must be rejected with HTTP 401."""
    client = _create_dependency_test_client(db_session)

    response = client.get("/_test/me")

    assert response.status_code == 401


def test_get_current_user_rejects_non_bearer_scheme(db_session):
    """Non-Bearer Authorization schemes must be rejected with HTTP 401."""
    client = _create_dependency_test_client(db_session)

    response = client.get("/_test/me", headers={"Authorization": "Basic dXNlcjpwYXNz"})

    assert response.status_code == 401


def test_get_current_user_rejects_invalid_signature_token(db_session):
    """JWT with tampered signature must be rejected with HTTP 401."""
    client = _create_dependency_test_client(db_session)
    user = _seed_user(db_session)
    token = create_access_token(data={"sub": user.email, "role": "User"})
    header, payload, sig = token.split(".")
    tampered_sig = ("B" if sig[0] != "B" else "A") + sig[1:]
    tampered_token = f"{header}.{payload}.{tampered_sig}"

    response = client.get(
        "/_test/me",
        headers={"Authorization": f"Bearer {tampered_token}"},
    )

    assert response.status_code == 401


def test_get_current_user_rejects_expired_token(db_session):
    """Expired JWT must be rejected with HTTP 401."""
    client = _create_dependency_test_client(db_session)
    user = _seed_user(db_session)
    expired_token = create_access_token(
        data={"sub": user.email, "role": "User"},
        expires_delta=timedelta(seconds=-10),
    )

    response = client.get(
        "/_test/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "bad_header",
    [
        "Bearer ",
        "Bearer not-a-jwt",
        "Bearer only.two",
    ],
)
def test_get_current_user_rejects_malformed_token(db_session, bad_header):
    """Malformed or empty Bearer tokens must be rejected with HTTP 401."""
    client = _create_dependency_test_client(db_session)

    response = client.get("/_test/me", headers={"Authorization": bad_header})

    assert response.status_code == 401


def test_get_current_user_rejects_deleted_or_nonexistent_user(db_session):
    """Valid JWT for a user missing from the database must be rejected with HTTP 401."""
    client = _create_dependency_test_client(db_session)
    user = _seed_user(db_session, email="ghost@example.com")
    token = create_access_token(data={"sub": user.email, "role": "User"})

    db_session.delete(user)
    db_session.commit()

    response = client.get("/_test/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_get_current_user_uses_database_role_as_authoritative(db_session):
    """Database user's role must override a manipulated role claim inside the JWT."""
    client = _create_dependency_test_client(db_session)
    user = _seed_user(db_session, email="normal@example.com", role=UserRole.USER)
    token_claiming_admin = create_access_token(data={"sub": user.email, "role": "Admin"})

    response = client.get(
        "/_test/me",
        headers={"Authorization": f"Bearer {token_claiming_admin}"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "User"
