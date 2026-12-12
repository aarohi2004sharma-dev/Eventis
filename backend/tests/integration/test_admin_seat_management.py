import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import create_access_token, hash_password
from app.database.session import create_session_factory, get_db
from app.main import app
from app.models.booking import Booking, BookingStatus
from app.models.event import Event
from app.models.user import User, UserRole
from app.repositories import user_repository

EVENTS_URL = "/api/events"


def _add_seats_url(event_id: int) -> str:
    """Return the admin add-seats endpoint URL for the given event ID."""
    return f"/api/events/{event_id}/add-seats"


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


def _auth_headers(token: str) -> dict:
    """Return Bearer Authorization headers for a JWT token."""
    return {"Authorization": f"Bearer {token}"}


def _create_user_with_headers(
    client: TestClient,
    db_session,
    *,
    name: str = "Test User",
    email: str = "user@example.com",
    role: UserRole = UserRole.USER,
) -> tuple[User, dict]:
    """Create a user, log in, and return both the DB user and Bearer headers."""
    password = "StrongPassword123"
    user = _create_db_user(
        db_session,
        name=name,
        email=email,
        password=password,
        role=role,
    )
    token = _login_and_get_token(client, email, password)
    return user, _auth_headers(token)


def _create_admin_headers(
    client: TestClient,
    db_session,
    email: str = "admin@example.com",
) -> dict:
    """Create an Admin user, log in, and return Authorization headers."""
    _, headers = _create_user_with_headers(
        client,
        db_session,
        name="Seat Admin",
        email=email,
        role=UserRole.ADMIN,
    )
    return headers


def _create_db_event(db_session, **overrides) -> Event:
    """Persist an Event directly in the test database."""
    data = {
        "event_code": "EVT-SEAT-2099",
        "name": "Annual Tech Conference",
        "venue": "Metro Convention Center",
        "category": "Technology",
        "event_date": datetime(2099, 12, 20, 18, 0, tzinfo=timezone.utc),
        "ticket_price": Decimal("85.00"),
        "total_seats": 100,
        "available_seats": 100,
    }
    data.update(overrides)
    event = Event(**data)
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event


def _create_db_booking(
    db_session,
    *,
    user_id: int,
    event_id: int,
    tickets: int,
    ticket_price: Decimal = Decimal("85.00"),
    status: BookingStatus = BookingStatus.CONFIRMED,
) -> Booking:
    """Persist a Booking directly in the test database."""
    booking = Booking(
        user_id=user_id,
        event_id=event_id,
        tickets=tickets,
        total_price=ticket_price * tickets,
        status=status,
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)
    return booking


# ---------------------------------------------------------------------------
# A. Successful Seat Addition by Admin
# ---------------------------------------------------------------------------


def test_admin_can_add_seats_returns_200_with_updated_event(client, db_session):
    """Admin adding seats must return 200 with both total_seats and available_seats increased."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_code="EVT-ADD-001",
        name="Cloud Summit",
        venue="Hall A",
        category="Technology",
        ticket_price=Decimal("120.00"),
        total_seats=100,
        available_seats=100,
    )

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": 50},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == event.id
    assert data["event_code"] == "EVT-ADD-001"
    assert data["name"] == "Cloud Summit"
    assert data["venue"] == "Hall A"
    assert data["category"] == "Technology"
    assert Decimal(str(data["ticket_price"])) == Decimal("120.00")
    assert data["total_seats"] == 150
    assert data["available_seats"] == 150
    assert "event_date" in data
    assert "created_at" in data


def test_admin_can_add_minimum_one_seat(client, db_session):
    """Adding the minimum valid quantity of 1 seat must succeed."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=40, available_seats=12)

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": 1},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total_seats"] == 41
    assert data["available_seats"] == 13


def test_admin_can_add_seats_to_sold_out_event(client, db_session):
    """Adding seats to a sold-out event must restore availability without altering total booked."""
    headers = _create_admin_headers(client, db_session)
    customer = _create_db_user(
        db_session,
        name="Sold Out Buyer",
        email="soldout.buyer@example.com",
        role=UserRole.USER,
    )
    event = _create_db_event(
        db_session,
        event_code="EVT-SOLDOUT-ADD",
        total_seats=50,
        available_seats=0,
    )
    _create_db_booking(
        db_session,
        user_id=customer.id,
        event_id=event.id,
        tickets=50,
        ticket_price=event.ticket_price,
    )

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": 25},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total_seats"] == 75
    assert data["available_seats"] == 25
    assert data["total_seats"] - data["available_seats"] == 50


def test_admin_can_add_seats_multiple_times_cumulatively(client, db_session):
    """Sequential seat additions must accumulate cleanly on both seat counters."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=80, available_seats=60)

    first_resp = client.post(
        _add_seats_url(event.id),
        json={"seats": 20},
        headers=headers,
    )
    assert first_resp.status_code == 200
    assert first_resp.json()["total_seats"] == 100
    assert first_resp.json()["available_seats"] == 80

    second_resp = client.post(
        _add_seats_url(event.id),
        json={"seats": 30},
        headers=headers,
    )
    assert second_resp.status_code == 200
    assert second_resp.json()["total_seats"] == 130
    assert second_resp.json()["available_seats"] == 110


# ---------------------------------------------------------------------------
# B. Seat Accounting with Existing Bookings & Database Persistence
# ---------------------------------------------------------------------------


def test_add_seats_with_existing_bookings_preserves_bookings_and_booked_count(
    client, db_session
):
    """Adding seats must leave existing bookings and booked seat count completely unchanged."""
    headers = _create_admin_headers(client, db_session)
    buyer_one = _create_db_user(
        db_session,
        name="Buyer One",
        email="buyer.one@example.com",
        role=UserRole.USER,
    )
    buyer_two = _create_db_user(
        db_session,
        name="Buyer Two",
        email="buyer.two@example.com",
        role=UserRole.USER,
    )
    event = _create_db_event(
        db_session,
        event_code="EVT-BOOKED-SEATS",
        ticket_price=Decimal("75.00"),
        total_seats=100,
        available_seats=65,
    )
    booking_one = _create_db_booking(
        db_session,
        user_id=buyer_one.id,
        event_id=event.id,
        tickets=20,
        ticket_price=Decimal("75.00"),
        status=BookingStatus.CONFIRMED,
    )
    booking_two = _create_db_booking(
        db_session,
        user_id=buyer_two.id,
        event_id=event.id,
        tickets=15,
        ticket_price=Decimal("75.00"),
        status=BookingStatus.CONFIRMED,
    )
    cancelled_booking = _create_db_booking(
        db_session,
        user_id=buyer_one.id,
        event_id=event.id,
        tickets=10,
        ticket_price=Decimal("75.00"),
        status=BookingStatus.CANCELLED,
    )

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": 50},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total_seats"] == 150
    assert data["available_seats"] == 115

    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 150
    assert persisted_event.available_seats == 115
    assert persisted_event.total_seats - persisted_event.available_seats == 35

    persisted_bookings = (
        db_session.query(Booking)
        .filter(Booking.event_id == event.id)
        .order_by(Booking.id.asc())
        .all()
    )
    assert len(persisted_bookings) == 3

    persisted_b1 = db_session.get(Booking, booking_one.id)
    persisted_b2 = db_session.get(Booking, booking_two.id)
    persisted_b3 = db_session.get(Booking, cancelled_booking.id)
    assert persisted_b1.tickets == 20
    assert persisted_b1.total_price == Decimal("1500.00")
    assert persisted_b1.status == BookingStatus.CONFIRMED
    assert persisted_b2.tickets == 15
    assert persisted_b2.total_price == Decimal("1125.00")
    assert persisted_b2.status == BookingStatus.CONFIRMED
    assert persisted_b3.tickets == 10
    assert persisted_b3.total_price == Decimal("750.00")
    assert persisted_b3.status == BookingStatus.CANCELLED

    confirmed_booked_seats = sum(
        b.tickets for b in persisted_bookings if b.status == BookingStatus.CONFIRMED
    )
    assert confirmed_booked_seats == 35


def test_add_seats_persists_changes_in_database(test_engine, client, db_session):
    """Seat additions must be committed to SQLite and visible from a fresh session and GET API."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_code="EVT-PERSIST-SEATS",
        total_seats=120,
        available_seats=95,
    )

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": 45},
        headers=headers,
    )
    assert response.status_code == 200

    TestingSessionLocal = create_session_factory(test_engine)
    verify_session = TestingSessionLocal()
    try:
        persisted_event = verify_session.get(Event, event.id)
        assert persisted_event is not None
        assert persisted_event.total_seats == 165
        assert persisted_event.available_seats == 140
    finally:
        verify_session.close()

    list_response = client.get(EVENTS_URL)
    assert list_response.status_code == 200
    listed_events = list_response.json()
    assert len(listed_events) == 1
    assert listed_events[0]["id"] == event.id
    assert listed_events[0]["total_seats"] == 165
    assert listed_events[0]["available_seats"] == 140


# ---------------------------------------------------------------------------
# C. Authentication and Authorization
# ---------------------------------------------------------------------------


def test_unauthenticated_request_cannot_add_seats(client, db_session):
    """Unauthenticated POST /api/events/{event_id}/add-seats must return 401 and leave DB unchanged."""
    event = _create_db_event(db_session, total_seats=100, available_seats=80)

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": 50},
    )

    assert response.status_code == 401
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 100
    assert persisted_event.available_seats == 80


@pytest.mark.parametrize("token_mode", ["invalid", "expired", "nonexistent_user"])
def test_add_seats_rejects_invalid_or_expired_token(
    client, db_session, token_mode
):
    """POST /api/events/{event_id}/add-seats must reject invalid, expired, or orphan tokens with 401."""
    admin = _create_db_user(
        db_session,
        name="Token Admin",
        email="token.admin@example.com",
        role=UserRole.ADMIN,
    )
    event = _create_db_event(db_session, total_seats=60, available_seats=40)

    if token_mode == "invalid":
        token = "not.a.valid.jwt"
    elif token_mode == "expired":
        token = create_access_token(
            data={"sub": admin.email, "role": "Admin"},
            expires_delta=timedelta(seconds=-10),
        )
    else:
        token = create_access_token(
            data={"sub": "ghost.admin@example.com", "role": "Admin"}
        )

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": 25},
        headers=_auth_headers(token),
    )

    assert response.status_code == 401
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 60
    assert persisted_event.available_seats == 40


def test_normal_user_cannot_add_seats(client, db_session):
    """Authenticated normal users must receive 403 Forbidden and leave DB unchanged."""
    _, user_headers = _create_user_with_headers(
        client,
        db_session,
        name="Normal User",
        email="normal.user@example.com",
        role=UserRole.USER,
    )
    event = _create_db_event(db_session, total_seats=100, available_seats=75)

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": 50},
        headers=user_headers,
    )

    assert response.status_code == 403
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 100
    assert persisted_event.available_seats == 75


def test_user_with_admin_jwt_claim_but_user_db_role_cannot_add_seats(
    client, db_session
):
    """Authorization must trust DB role over JWT claims and return 403 for a regular user."""
    user = _create_db_user(
        db_session,
        name="Claim Escalation User",
        email="spoof.admin@example.com",
        role=UserRole.USER,
    )
    event = _create_db_event(db_session, total_seats=90, available_seats=90)
    spoofed_token = create_access_token(
        data={"sub": user.email, "role": "Admin"},
    )

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": 20},
        headers=_auth_headers(spoofed_token),
    )

    assert response.status_code == 403
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 90
    assert persisted_event.available_seats == 90


# ---------------------------------------------------------------------------
# D. Nonexistent Event
# ---------------------------------------------------------------------------


def test_add_seats_nonexistent_event_returns_404(client, db_session):
    """Adding seats to a non-existent event ID must return 404 with event detail."""
    headers = _create_admin_headers(client, db_session)

    response = client.post(
        _add_seats_url(99999),
        json={"seats": 50},
        headers=headers,
    )

    assert response.status_code == 404
    detail = response.json().get("detail", "")
    assert "event" in detail.lower()
    assert db_session.query(Event).count() == 0


# ---------------------------------------------------------------------------
# E. Invalid Seat Values & Unchanged Database State
# ---------------------------------------------------------------------------


def test_add_seats_zero_is_rejected(client, db_session):
    """Zero seats must be rejected with 422 and leave the database unchanged."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=30)

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": 0},
        headers=headers,
    )

    assert response.status_code == 422
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 50
    assert persisted_event.available_seats == 30


@pytest.mark.parametrize("negative_seats", [-1, -10, -50])
def test_add_seats_negative_is_rejected(client, db_session, negative_seats):
    """Negative seat counts must be rejected with 422 and leave the database unchanged."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=30)

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": negative_seats},
        headers=headers,
    )

    assert response.status_code == 422
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 50
    assert persisted_event.available_seats == 30


@pytest.mark.parametrize("float_seats", [0.5, 1.5, 10.0, 25.75])
def test_add_seats_float_is_rejected(client, db_session, float_seats):
    """Floating-point seat counts must be rejected with 422 and leave the database unchanged."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=30)

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": float_seats},
        headers=headers,
    )

    assert response.status_code == 422
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 50
    assert persisted_event.available_seats == 30


@pytest.mark.parametrize("bool_seats", [True, False])
def test_add_seats_boolean_is_rejected(client, db_session, bool_seats):
    """Boolean seat values must be rejected with 422 and leave the database unchanged."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=30)

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": bool_seats},
        headers=headers,
    )

    assert response.status_code == 422
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 50
    assert persisted_event.available_seats == 30


@pytest.mark.parametrize("string_seats", ["50", "10", "fifty", "", "1.5"])
def test_add_seats_string_is_rejected(client, db_session, string_seats):
    """String seat values must be rejected with 422 and leave the database unchanged."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=30)

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": string_seats},
        headers=headers,
    )

    assert response.status_code == 422
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 50
    assert persisted_event.available_seats == 30


def test_add_seats_missing_field_is_rejected(client, db_session):
    """Payloads omitting the seats field must be rejected with 422 and leave DB unchanged."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=30)

    response = client.post(
        _add_seats_url(event.id),
        json={},
        headers=headers,
    )

    assert response.status_code == 422
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 50
    assert persisted_event.available_seats == 30


def test_add_seats_null_is_rejected(client, db_session):
    """Payloads with null seats must be rejected with 422 and leave DB unchanged."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=30)

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": None},
        headers=headers,
    )

    assert response.status_code == 422
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 50
    assert persisted_event.available_seats == 30


@pytest.mark.parametrize("huge_seats", [2**63 - 49, 2**63 - 1, 10**30])
def test_add_seats_overflow_quantity_is_rejected_safely(
    client, db_session, huge_seats
):
    """Out-of-range seat additions must return 422 rather than overflowing or failing with 500."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=30)

    response = client.post(
        _add_seats_url(event.id),
        json={"seats": huge_seats},
        headers=headers,
    )

    assert response.status_code == 422
    db_session.expire_all()
    persisted_event = db_session.get(Event, event.id)
    assert persisted_event.total_seats == 50
    assert persisted_event.available_seats == 30


def test_rejected_requests_leave_event_and_bookings_completely_unchanged(
    test_engine, client, db_session
):
    """Rejected auth, authorization, 404, and validation requests must not alter DB state."""
    admin_headers = _create_admin_headers(
        client, db_session, email="audit.admin@example.com"
    )
    buyer, user_headers = _create_user_with_headers(
        client,
        db_session,
        name="Audit Buyer",
        email="audit.buyer@example.com",
        role=UserRole.USER,
    )
    event = _create_db_event(
        db_session,
        event_code="EVT-AUDIT-UNCHANGED",
        name="Immutable Event",
        venue="Main Hall",
        category="Music",
        ticket_price=Decimal("90.00"),
        total_seats=100,
        available_seats=75,
    )
    booking = _create_db_booking(
        db_session,
        user_id=buyer.id,
        event_id=event.id,
        tickets=25,
        ticket_price=Decimal("90.00"),
        status=BookingStatus.CONFIRMED,
    )

    # Unauthenticated, unauthorized, nonexistent event, and invalid payloads
    assert client.post(_add_seats_url(event.id), json={"seats": 10}).status_code == 401
    assert (
        client.post(
            _add_seats_url(event.id),
            json={"seats": 10},
            headers=_auth_headers("bad.jwt.token"),
        ).status_code
        == 401
    )
    assert (
        client.post(
            _add_seats_url(event.id),
            json={"seats": 10},
            headers=user_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            _add_seats_url(999999),
            json={"seats": 10},
            headers=admin_headers,
        ).status_code
        == 404
    )
    for bad_payload in (
        {"seats": 0},
        {"seats": -5},
        {"seats": 2.5},
        {"seats": True},
        {"seats": "10"},
        {"seats": None},
        {},
    ):
        assert (
            client.post(
                _add_seats_url(event.id),
                json=bad_payload,
                headers=admin_headers,
            ).status_code
            == 422
        )

    TestingSessionLocal = create_session_factory(test_engine)
    verify_session = TestingSessionLocal()
    try:
        assert verify_session.query(Event).count() == 1
        assert verify_session.query(Booking).count() == 1

        persisted_event = verify_session.get(Event, event.id)
        assert persisted_event.event_code == "EVT-AUDIT-UNCHANGED"
        assert persisted_event.name == "Immutable Event"
        assert persisted_event.venue == "Main Hall"
        assert persisted_event.category == "Music"
        assert persisted_event.ticket_price == Decimal("90.00")
        assert persisted_event.total_seats == 100
        assert persisted_event.available_seats == 75

        persisted_booking = verify_session.get(Booking, booking.id)
        assert persisted_booking.tickets == 25
        assert persisted_booking.total_price == Decimal("2250.00")
        assert persisted_booking.status == BookingStatus.CONFIRMED
    finally:
        verify_session.close()


# ---------------------------------------------------------------------------
# F. Transaction Rollback / Atomicity & Concurrency
# ---------------------------------------------------------------------------


def test_failed_available_seats_update_rolls_back_total_seats_update(
    test_engine, client, db_session
):
    """If updating available_seats fails, total_seats must also roll back atomically."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=100, available_seats=80)
    TestingSessionLocal = create_session_factory(test_engine)

    with test_engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TRIGGER abort_event_available_seats_update
                BEFORE UPDATE OF available_seats ON events
                BEGIN
                    SELECT RAISE(ABORT, 'Simulated available_seats update failure');
                END;
                """
            )
        )

    try:
        with TestClient(app, raise_server_exceptions=False) as non_raising_client:
            response = non_raising_client.post(
                _add_seats_url(event.id),
                json={"seats": 50},
                headers=headers,
            )
        assert response.status_code in (409, 500)
    finally:
        with test_engine.begin() as conn:
            conn.execute(
                text("DROP TRIGGER IF EXISTS abort_event_available_seats_update;")
            )

    verify_session = TestingSessionLocal()
    try:
        persisted_event = verify_session.get(Event, event.id)
        assert persisted_event.total_seats == 100
        assert persisted_event.available_seats == 80
    finally:
        verify_session.close()


def test_failed_total_seats_update_rolls_back_available_seats_update(
    test_engine, client, db_session
):
    """If updating total_seats fails, available_seats must also roll back atomically."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=100, available_seats=80)
    TestingSessionLocal = create_session_factory(test_engine)

    with test_engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TRIGGER abort_event_total_seats_update
                BEFORE UPDATE OF total_seats ON events
                BEGIN
                    SELECT RAISE(ABORT, 'Simulated total_seats update failure');
                END;
                """
            )
        )

    try:
        with TestClient(app, raise_server_exceptions=False) as non_raising_client:
            response = non_raising_client.post(
                _add_seats_url(event.id),
                json={"seats": 50},
                headers=headers,
            )
        assert response.status_code in (409, 500)
    finally:
        with test_engine.begin() as conn:
            conn.execute(
                text("DROP TRIGGER IF EXISTS abort_event_total_seats_update;")
            )

    verify_session = TestingSessionLocal()
    try:
        persisted_event = verify_session.get(Event, event.id)
        assert persisted_event.total_seats == 100
        assert persisted_event.available_seats == 80
    finally:
        verify_session.close()


def test_concurrent_seat_additions_do_not_lose_updates(test_engine, db_session):
    """Concurrent seat addition requests using separate DB sessions must not lose updates."""
    TestingSessionLocal = create_session_factory(test_engine)

    def _thread_safe_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    buyer = _create_db_user(
        db_session,
        name="Concurrent Event Buyer",
        email="concurrent.event.buyer@example.com",
        role=UserRole.USER,
    )
    event = _create_db_event(
        db_session,
        event_code="EVT-CONC-SEATS",
        total_seats=100,
        available_seats=60,
    )
    booking = _create_db_booking(
        db_session,
        user_id=buyer.id,
        event_id=event.id,
        tickets=40,
        ticket_price=event.ticket_price,
        status=BookingStatus.CONFIRMED,
    )
    seat_increments = [10, 15, 20, 25, 30]

    app.dependency_overrides[get_db] = _thread_safe_get_db
    try:
        with TestClient(app) as setup_client:
            admin_headers = _create_admin_headers(
                setup_client,
                db_session,
                email="concurrent.seat.admin@example.com",
            )

        async def _dispatch_concurrent_additions() -> list[int]:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver"
            ) as async_client:
                responses = await asyncio.gather(
                    *(
                        async_client.post(
                            _add_seats_url(event.id),
                            json={"seats": seats},
                            headers=admin_headers,
                        )
                        for seats in seat_increments
                    )
                )
            return [resp.status_code for resp in responses]

        statuses = asyncio.run(_dispatch_concurrent_additions())
    finally:
        app.dependency_overrides.clear()

    assert statuses == [200] * len(seat_increments)

    verify_session = TestingSessionLocal()
    try:
        persisted_event = verify_session.get(Event, event.id)
        persisted_booking = verify_session.get(Booking, booking.id)
        assert persisted_event.total_seats == 100 + sum(seat_increments)
        assert persisted_event.available_seats == 60 + sum(seat_increments)
        assert persisted_event.total_seats - persisted_event.available_seats == 40
        assert persisted_booking.tickets == 40
        assert persisted_booking.status == BookingStatus.CONFIRMED
    finally:
        verify_session.close()
