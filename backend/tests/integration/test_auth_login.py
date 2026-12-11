import pytest

REGISTER_URL = "/api/auth/register"
LOGIN_URL = "/api/auth/login"


def _register_user(
    client,
    *,
    name: str = "Alice Johnson",
    email: str = "alice@example.com",
    password: str = "StrongPassword123",
) -> None:
    """Register a user via the public registration endpoint."""
    response = client.post(
        REGISTER_URL,
        json={"name": name, "email": email, "password": password},
    )
    assert response.status_code == 201


def test_login_with_valid_credentials_succeeds(client):
    """Valid email and password should return 200 and a bearer access token."""
    _register_user(client)

    response = client.post(
        LOGIN_URL,
        json={"email": "alice@example.com", "password": "StrongPassword123"},
    )

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data.get("access_token"), str)
    assert len(data["access_token"]) > 0
    assert data.get("token_type") == "bearer"


def test_login_with_incorrect_password_returns_401_generic_error(client):
    """Incorrect password should return 401 with a generic error message."""
    _register_user(client)

    response = client.post(
        LOGIN_URL,
        json={"email": "alice@example.com", "password": "WrongPassword999"},
    )

    assert response.status_code == 401
    detail = response.json().get("detail", "")
    assert detail == "Invalid email or password"


def test_login_with_unregistered_email_returns_401_generic_error(client):
    """Unregistered email should return 401 with the same generic error message."""
    response = client.post(
        LOGIN_URL,
        json={"email": "nobody@example.com", "password": "StrongPassword123"},
    )

    assert response.status_code == 401
    detail = response.json().get("detail", "")
    assert detail == "Invalid email or password"


def test_login_with_uppercase_email_succeeds(client):
    """Login should normalize uppercase email characters and succeed."""
    _register_user(client, email="alice@example.com")

    response = client.post(
        LOGIN_URL,
        json={"email": "ALICE@EXAMPLE.COM", "password": "StrongPassword123"},
    )

    assert response.status_code == 200
    assert isinstance(response.json().get("access_token"), str)


def test_login_with_email_leading_and_trailing_spaces_succeeds(client):
    """Login should trim leading and trailing whitespace around the email."""
    _register_user(client, email="alice@example.com")

    response = client.post(
        LOGIN_URL,
        json={"email": "  alice@example.com  ", "password": "StrongPassword123"},
    )

    assert response.status_code == 200
    assert isinstance(response.json().get("access_token"), str)


def test_login_missing_email_is_rejected(client):
    """Login request without email should be rejected with 422."""
    response = client.post(LOGIN_URL, json={"password": "StrongPassword123"})

    assert response.status_code == 422


def test_login_missing_password_is_rejected(client):
    """Login request without password should be rejected with 422."""
    response = client.post(LOGIN_URL, json={"email": "alice@example.com"})

    assert response.status_code == 422


@pytest.mark.parametrize("bad_email", ["not-an-email", "missing-domain@", "@no-user.com"])
def test_login_invalid_email_format_is_rejected(client, bad_email):
    """Login request with an invalid email format should be rejected with 422."""
    response = client.post(
        LOGIN_URL,
        json={"email": bad_email, "password": "StrongPassword123"},
    )

    assert response.status_code == 422


def test_login_response_includes_jwt_token(client):
    """Login response access_token should be formatted as a 3-segment JWT."""
    _register_user(client)

    response = client.post(
        LOGIN_URL,
        json={"email": "alice@example.com", "password": "StrongPassword123"},
    )

    assert response.status_code == 200
    token = response.json()["access_token"]
    assert len(token.split(".")) == 3


def test_login_response_never_exposes_password_or_hash(client):
    """Login response must never contain the raw password or hashed_password."""
    raw_password = "StrongPassword123"
    _register_user(client, password=raw_password)

    response = client.post(
        LOGIN_URL,
        json={"email": "alice@example.com", "password": raw_password},
    )

    assert response.status_code == 200
    data = response.json()
    assert "password" not in data
    assert "hashed_password" not in data
    assert raw_password not in response.text
