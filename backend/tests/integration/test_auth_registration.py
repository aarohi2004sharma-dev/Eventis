import pytest

from app.models.user import User

REGISTER_URL = "/api/auth/register"


def _valid_registration_payload(**overrides) -> dict:
    """Return a valid user registration payload with optional overrides."""
    payload = {
        "name": "Alice Johnson",
        "email": "alice@example.com",
        "password": "StrongPassword123",
    }
    payload.update(overrides)
    return payload


def test_register_user_success(client):
    """Valid name, email, and password should register a user and return 201."""
    response = client.post(REGISTER_URL, json=_valid_registration_payload())

    assert response.status_code == 201
    data = response.json()
    assert data["id"] is not None
    assert data["name"] == "Alice Johnson"
    assert data["email"] == "alice@example.com"
    assert "created_at" in data


def test_register_user_is_saved_in_database(client, db_session):
    """Successful registration should persist the user with a hashed password."""
    response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(
            name="Bob Smith",
            email="bob@example.com",
            password="MySecretPassword1",
        ),
    )

    assert response.status_code == 201

    db_user = db_session.query(User).filter(User.email == "bob@example.com").first()
    assert db_user is not None
    assert db_user.name == "Bob Smith"
    assert db_user.hashed_password != "MySecretPassword1"
    assert len(db_user.hashed_password) > 0


def test_register_user_default_role_is_user(client, db_session):
    """Newly registered users should always receive the default 'User' role."""
    response = client.post(REGISTER_URL, json=_valid_registration_payload())

    assert response.status_code == 201
    assert response.json()["role"] == "User"

    db_user = db_session.query(User).filter(User.email == "alice@example.com").first()
    assert db_user is not None
    assert db_user.role == "User"


def test_register_duplicate_email_is_rejected(client):
    """Registering a second user with an already registered email should fail."""
    first_response = client.post(REGISTER_URL, json=_valid_registration_payload())
    assert first_response.status_code == 201

    duplicate_response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(name="Another Alice"),
    )
    assert duplicate_response.status_code == 409


@pytest.mark.parametrize("bad_email", ["not-an-email", "missing-domain@", "@no-user.com"])
def test_register_invalid_email_is_rejected(client, bad_email):
    """Registration with an invalid email format should be rejected with 422."""
    response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(email=bad_email),
    )

    assert response.status_code == 422


@pytest.mark.parametrize("missing_field", ["name", "email", "password"])
def test_register_missing_required_fields_is_rejected(client, missing_field):
    """Registration missing any required field should be rejected with 422."""
    payload = _valid_registration_payload()
    del payload[missing_field]

    response = client.post(REGISTER_URL, json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize("empty_name", ["", "   "])
def test_register_empty_name_is_rejected(client, empty_name):
    """Registration with an empty or whitespace-only name should be rejected."""
    response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(name=empty_name),
    )

    assert response.status_code == 422


@pytest.mark.parametrize("short_password", ["123", "1234567"])
def test_register_short_password_is_rejected(client, short_password):
    """Passwords shorter than the 8-character minimum should be rejected."""
    response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(password=short_password),
    )

    assert response.status_code == 422


def test_register_password_never_returned_in_response(client):
    """Registration response must never expose password or hashed_password."""
    raw_password = "SuperSecretPassword99"
    response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(password=raw_password),
    )

    assert response.status_code == 201
    data = response.json()
    assert "password" not in data
    assert "hashed_password" not in data
    assert raw_password not in response.text


def test_register_cannot_self_assign_admin_role(client, db_session):
    """Supplying role='Admin' during public registration must not grant Admin role."""
    response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(
            email="sneaky@example.com",
            role="Admin",
        ),
    )

    assert response.status_code == 201
    assert response.json()["role"] == "User"

    db_user = db_session.query(User).filter(User.email == "sneaky@example.com").first()
    assert db_user is not None
    assert db_user.role == "User"


def test_failed_registration_does_not_create_db_record(client, db_session):
    """Validation or duplicate-email failures must not add extra records to users."""
    # Invalid inputs should create 0 records
    client.post(REGISTER_URL, json=_valid_registration_payload(email="invalid-email"))
    client.post(REGISTER_URL, json=_valid_registration_payload(name=""))
    client.post(REGISTER_URL, json=_valid_registration_payload(password="short"))
    assert db_session.query(User).count() == 0

    # Create one valid user, then attempt duplicate registration
    valid_response = client.post(REGISTER_URL, json=_valid_registration_payload())
    assert valid_response.status_code == 201
    assert db_session.query(User).count() == 1

    duplicate_response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(name="Duplicate User"),
    )
    assert duplicate_response.status_code == 409
    assert db_session.query(User).count() == 1


def test_register_normalizes_email_whitespace_and_case(client, db_session):
    """Leading/trailing whitespace should be stripped and email lowercased."""
    response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(email="  Alice.Normalized@Example.COM  "),
    )

    assert response.status_code == 201
    assert response.json()["email"] == "alice.normalized@example.com"

    db_user = (
        db_session.query(User)
        .filter(User.email == "alice.normalized@example.com")
        .first()
    )
    assert db_user is not None


def test_register_duplicate_case_variant_email_is_rejected(client, db_session):
    """Case variations of an existing email must be rejected as duplicates."""
    first_response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(email="casecheck@example.com"),
    )
    assert first_response.status_code == 201

    duplicate_response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(
            name="Case Variant User",
            email="CaseCheck@EXAMPLE.COM",
        ),
    )
    assert duplicate_response.status_code == 409
    assert db_session.query(User).count() == 1


def test_register_password_exceeding_max_length_is_rejected(client):
    """Passwords longer than 128 characters should be rejected with HTTP 422."""
    too_long_password = "a" * 129
    response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(password=too_long_password),
    )

    assert response.status_code == 422


def test_register_password_at_max_length_is_accepted(client):
    """Passwords up to 128 characters should be accepted."""
    max_length_password = "a" * 128
    response = client.post(
        REGISTER_URL,
        json=_valid_registration_payload(
            email="maxpass@example.com",
            password=max_length_password,
        ),
    )

    assert response.status_code == 201
