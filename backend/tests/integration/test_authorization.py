from datetime import timedelta

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
import pytest

from app.core.security import create_access_token, hash_password
from app.database.session import get_db
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.routes.auth import router as auth_router
from app.schemas.user import UserResponse


def _load_auth_dependencies():
    """Load get_current_user and require_admin lazily for clean RED collection."""
    try:
        from app.core import dependencies
    except ImportError as exc:
        pytest.fail(f"Authorization dependencies module not implemented yet: {exc}")

    get_current_user = getattr(dependencies, "get_current_user", None)
    require_admin = getattr(dependencies, "require_admin", None)
    assert callable(get_current_user), (
        "get_current_user is not implemented in app.core.dependencies"
    )
    assert callable(require_admin), (
        "require_admin is not implemented in app.core.dependencies"
    )
    return get_current_user, require_admin


def _create_authorization_test_client(db_session) -> TestClient:
    """Build a test-only FastAPI client combining auth routes with test protected routes."""
    get_current_user, require_admin = _load_auth_dependencies()
    test_app = FastAPI()
    test_app.include_router(auth_router)

    @test_app.get("/_test/protected", response_model=UserResponse)
    def protected_endpoint(
        current_user: User = Depends(get_current_user),
    ) -> UserResponse:
        return UserResponse.model_validate(current_user)

    @test_app.get("/_test/admin", response_model=UserResponse)
    def admin_endpoint(
        admin_user: User = Depends(require_admin),
    ) -> UserResponse:
        return UserResponse.model_validate(admin_user)

    def _override_get_db():
        yield db_session

    test_app.dependency_overrides[get_db] = _override_get_db
    return TestClient(test_app)


def _create_db_user(
    db_session,
    *,
    name: str,
    email: str,
    password: str = "StrongPassword123",
    role: UserRole = UserRole.USER,
) -> User:
    """Create a User or Admin directly in the test database."""
    return user_repository.create_user(
        db_session,
        name=name,
        email=email,
        hashed_password=hash_password(password),
        role=role,
    )


def _login_and_get_token(client: TestClient, email: str, password: str) -> str:
    """Authenticate via POST /api/auth/login and return the issued JWT."""
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


# ---------------------------------------------------------------------------
# Protected Routes
# ---------------------------------------------------------------------------


def test_protected_route_allows_valid_token_and_returns_safe_user_info(db_session):
    """A valid login JWT should grant access and return safe user info without secrets."""
    client = _create_authorization_test_client(db_session)
    raw_password = "StrongPassword123"
    user = _create_db_user(
        db_session,
        name="Alice User",
        email="alice@example.com",
        password=raw_password,
        role=UserRole.USER,
    )
    token = _login_and_get_token(client, user.email, raw_password)

    response = client.get(
        "/_test/protected",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == user.id
    assert data["name"] == "Alice User"
    assert data["email"] == "alice@example.com"
    assert data["role"] == "User"
    assert "password" not in data
    assert "hashed_password" not in data
    assert raw_password not in response.text
    assert user.hashed_password not in response.text


def test_protected_route_rejects_request_without_token(db_session):
    """A protected route must reject unauthenticated requests with HTTP 401."""
    client = _create_authorization_test_client(db_session)

    response = client.get("/_test/protected")

    assert response.status_code == 401


@pytest.mark.parametrize("token_mode", ["invalid", "expired"])
def test_protected_route_rejects_invalid_or_expired_token(db_session, token_mode):
    """A protected route must reject invalid or expired tokens with HTTP 401."""
    client = _create_authorization_test_client(db_session)
    user = _create_db_user(db_session, name="Alice User", email="alice@example.com")

    if token_mode == "invalid":
        token = "invalid.jwt.token"
    else:
        token = create_access_token(
            data={"sub": user.email, "role": "User"},
            expires_delta=timedelta(seconds=-5),
        )

    response = client.get(
        "/_test/protected",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Admin Authorization
# ---------------------------------------------------------------------------


def test_admin_route_allows_authenticated_admin(db_session):
    """An authenticated Admin user created in DB should access an Admin-only route."""
    client = _create_authorization_test_client(db_session)
    raw_password = "AdminPassword123"
    admin = _create_db_user(
        db_session,
        name="Site Admin",
        email="admin@example.com",
        password=raw_password,
        role=UserRole.ADMIN,
    )
    token = _login_and_get_token(client, admin.email, raw_password)

    response = client.get(
        "/_test/admin",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == admin.id
    assert data["email"] == "admin@example.com"
    assert data["role"] == "Admin"
    assert "password" not in data
    assert "hashed_password" not in data


def test_admin_route_forbids_normal_user(db_session):
    """An authenticated normal User must receive HTTP 403 on an Admin-only route."""
    client = _create_authorization_test_client(db_session)
    raw_password = "UserPassword123"
    user = _create_db_user(
        db_session,
        name="Regular User",
        email="user@example.com",
        password=raw_password,
        role=UserRole.USER,
    )
    token = _login_and_get_token(client, user.email, raw_password)

    response = client.get(
        "/_test/admin",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


def test_admin_route_rejects_unauthenticated_request(db_session):
    """An unauthenticated request to an Admin-only route must receive HTTP 401."""
    client = _create_authorization_test_client(db_session)

    response = client.get("/_test/admin")

    assert response.status_code == 401


def test_admin_route_rejects_invalid_token(db_session):
    """An invalid token on an Admin-only route must receive HTTP 401."""
    client = _create_authorization_test_client(db_session)

    response = client.get(
        "/_test/admin",
        headers={"Authorization": "Bearer not.a.valid.token"},
    )

    assert response.status_code == 401


def test_normal_user_cannot_gain_admin_by_manipulating_jwt_role_claim(db_session):
    """A normal User whose JWT claims role='Admin' must still receive HTTP 403."""
    client = _create_authorization_test_client(db_session)
    user = _create_db_user(
        db_session,
        name="Regular User",
        email="regular@example.com",
        role=UserRole.USER,
    )
    forged_role_token = create_access_token(data={"sub": user.email, "role": "Admin"})

    response = client.get(
        "/_test/admin",
        headers={"Authorization": f"Bearer {forged_role_token}"},
    )

    assert response.status_code == 403


def test_demoted_admin_loses_admin_access_despite_stale_jwt_role(db_session):
    """Demoting an Admin to User in DB must immediately revoke Admin access."""
    client = _create_authorization_test_client(db_session)
    raw_password = "AdminPassword123"
    admin = _create_db_user(
        db_session,
        name="Demoted Admin",
        email="demoted@example.com",
        password=raw_password,
        role=UserRole.ADMIN,
    )
    stale_admin_token = _login_and_get_token(client, admin.email, raw_password)

    admin.role = UserRole.USER
    db_session.commit()

    response = client.get(
        "/_test/admin",
        headers={"Authorization": f"Bearer {stale_admin_token}"},
    )

    assert response.status_code == 403


def test_promoted_user_gains_admin_access_from_database_role(db_session):
    """Promoting a User to Admin in DB should grant Admin access using DB role."""
    client = _create_authorization_test_client(db_session)
    raw_password = "UserPassword123"
    user = _create_db_user(
        db_session,
        name="Promoted User",
        email="promoted@example.com",
        password=raw_password,
        role=UserRole.USER,
    )
    stale_user_token = _login_and_get_token(client, user.email, raw_password)

    user.role = UserRole.ADMIN
    db_session.commit()

    response = client.get(
        "/_test/admin",
        headers={"Authorization": f"Bearer {stale_user_token}"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "Admin"
