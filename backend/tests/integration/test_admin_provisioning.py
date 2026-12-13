import pytest

from app.core.security import hash_password, verify_password, verify_access_token
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.services import auth_service


def test_provision_single_admin_creates_admin_with_hashed_password(db_session):
    """Owner provisioning creates admin@gmail.com with Admin role and hashed password."""
    result = auth_service.provision_single_admin(
        db_session,
        password="OwnerTempPassword1",
    )

    assert result.status == "created"
    assert result.user.email == "admin@gmail.com"
    assert result.user.role == UserRole.ADMIN
    assert result.user.hashed_password != "OwnerTempPassword1"
    assert verify_password("OwnerTempPassword1", result.user.hashed_password)
    assert db_session.query(User).filter(User.role == UserRole.ADMIN).count() == 1


def test_provision_single_admin_rejects_non_main_admin_email(db_session):
    """Provisioning rejects any email other than the fixed main Admin email."""
    with pytest.raises(auth_service.AdminProvisioningError):
        auth_service.provision_single_admin(
            db_session,
            email="other.eventis@gmail.com",
            password="OwnerTempPassword1",
        )

    assert db_session.query(User).filter(User.role == UserRole.ADMIN).count() == 0


def test_cannot_create_second_admin_in_repository_or_provisioning(db_session):
    """Repository and provisioning enforce the single-Admin invariant."""
    auth_service.provision_single_admin(
        db_session,
        password="OwnerTempPassword1",
    )

    with pytest.raises(user_repository.SingleAdminViolationError):
        user_repository.create_user(
            db_session,
            name="Second Admin",
            email="second@example.com",
            hashed_password=hash_password("AnotherPass123"),
            role=UserRole.ADMIN,
        )

    assert db_session.query(User).filter(User.role == UserRole.ADMIN).count() == 1


def test_provision_existing_admin_does_not_overwrite_password_by_default(db_session):
    """Re-running provisioning for existing Admin keeps existing password unless reset requested."""
    auth_service.provision_single_admin(
        db_session,
        password="OriginalPassword1",
    )

    repeat = auth_service.provision_single_admin(
        db_session,
        password="DifferentPassword2",
    )
    assert repeat.status == "unchanged"
    assert verify_password("OriginalPassword1", repeat.user.hashed_password)
    assert not verify_password("DifferentPassword2", repeat.user.hashed_password)

    reset = auth_service.provision_single_admin(
        db_session,
        password="UpdatedPassword3",
        reset_password=True,
    )
    assert reset.status == "password_updated"
    assert verify_password("UpdatedPassword3", reset.user.hashed_password)


def test_promote_existing_admin_gmail_user_preserves_password_and_data(client, db_session):
    """Existing registered User admin@gmail.com requires explicit promote and keeps password."""
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Existing Owner",
            "email": "admin@gmail.com",
            "password": "ExistingUserPass1",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["role"] == "User"
    original_id = reg.json()["id"]

    # Without explicit promote_existing=True, refuse silent modification
    with pytest.raises(auth_service.AdminPromotionRequiredError):
        auth_service.provision_single_admin(db_session)

    still_user = user_repository.get_user_by_email(db_session, "admin@gmail.com")
    assert still_user.role == UserRole.USER

    # Explicit promotion upgrades role to Admin while preserving password and user record
    promoted = auth_service.provision_single_admin(
        db_session,
        promote_existing=True,
    )
    assert promoted.status == "promoted"
    assert promoted.user.id == original_id
    assert promoted.user.name == "Existing Owner"
    assert promoted.user.role == UserRole.ADMIN
    assert verify_password("ExistingUserPass1", promoted.user.hashed_password)

    # Login now issues Admin JWT
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "admin@gmail.com", "password": "ExistingUserPass1"},
    )
    assert login_resp.status_code == 200
    claims = verify_access_token(login_resp.json()["access_token"])
    assert claims["sub"] == "admin@gmail.com"
    assert claims["role"] == "Admin"


def test_public_registration_never_grants_or_overwrites_admin_by_email_or_payload(
    client, db_session
):
    """Public registration with .eventis or admin@gmail.com cannot grant Admin or overwrite Admin."""
    # Registering with .eventis email yields User role and 403 on Admin routes
    eventis_reg = client.post(
        "/api/auth/register",
        json={
            "name": "Regular Member",
            "email": "member.eventis@gmail.com",
            "password": "MemberPassword1",
            "role": "Admin",
        },
    )
    assert eventis_reg.status_code == 201
    assert eventis_reg.json()["role"] == "User"

    member_login = client.post(
        "/api/auth/login",
        json={"email": "member.eventis@gmail.com", "password": "MemberPassword1"},
    )
    member_token = member_login.json()["access_token"]
    assert verify_access_token(member_token)["role"] == "User"

    forbidden_resp = client.post(
        "/api/events",
        json={
            "event_code": "EVT-SEC-1",
            "name": "Unauthorized Event",
            "venue": "Hall",
            "category": "Tech",
            "event_date": "2099-06-15T19:00:00Z",
            "ticket_price": "20.00",
            "total_seats": 10,
            "available_seats": 10,
        },
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert forbidden_resp.status_code == 403

    # Existing Admin account cannot be overwritten via POST /api/auth/register
    auth_service.provision_single_admin(db_session, password="OwnerAdminPass1")
    dup_resp = client.post(
        "/api/auth/register",
        json={
            "name": "Attacker",
            "email": "admin@gmail.com",
            "password": "AttackerPassword1",
            "role": "Admin",
        },
    )
    assert dup_resp.status_code == 409

    admin_user = user_repository.get_user_by_email(db_session, "admin@gmail.com")
    assert admin_user.role == UserRole.ADMIN
    assert verify_password("OwnerAdminPass1", admin_user.hashed_password)
    assert not verify_password("AttackerPassword1", admin_user.hashed_password)


def test_create_admin_cli_script_promotes_and_provisions(db_session, monkeypatch):
    """CLI script run_cli() promotes safely and creates from EVENTIS_ADMIN_PASSWORD."""
    from scripts.create_admin import run_cli

    # Create user first and verify CLI refuses silent promotion without --promote
    user_repository.create_user(
        db_session,
        name="Owner",
        email="admin@gmail.com",
        hashed_password=hash_password("InitialDevPass1"),
        role=UserRole.USER,
    )
    assert run_cli([], db=db_session) == 1
    assert user_repository.get_user_by_email(db_session, "admin@gmail.com").role == UserRole.USER

    exit_code = run_cli(["--promote"], db=db_session)
    assert exit_code == 0

    admin = user_repository.get_user_by_email(db_session, "admin@gmail.com")
    assert admin.role == UserRole.ADMIN
    assert verify_password("InitialDevPass1", admin.hashed_password)

    # Re-running without --reset-password keeps password even if env var differs
    monkeypatch.setenv("EVENTIS_ADMIN_PASSWORD", "DifferentEnvPass2")
    assert run_cli([], db=db_session) == 0
    assert verify_password("InitialDevPass1", admin.hashed_password)

    # Fresh provisioning from EVENTIS_ADMIN_PASSWORD works when no Admin exists
    db_session.delete(admin)
    db_session.commit()
    assert run_cli([], db=db_session) == 0
    recreated = user_repository.get_user_by_email(db_session, "admin@gmail.com")
    assert recreated is not None
    assert recreated.role == UserRole.ADMIN
    assert verify_password("DifferentEnvPass2", recreated.hashed_password)
