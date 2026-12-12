import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import sys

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


def _book_url(event_id: int) -> str:
    """Return the ticket booking endpoint URL for the given event ID."""
    return f"/api/events/{event_id}/book"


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
    name: str = "Booking Customer",
    email: str = "buyer@example.com",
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


def _create_db_event(db_session, **overrides) -> Event:
    """Persist an Event directly in the test database."""
    data = {
        "event_code": "EVT-BOOK-2099",
        "name": "Future Symphony Night",
        "venue": "Grand Concert Hall",
        "category": "Music",
        "event_date": datetime(2099, 12, 20, 19, 30, tzinfo=timezone.utc),
        "ticket_price": Decimal("50.00"),
        "total_seats": 100,
        "available_seats": 100,
    }
    data.update(overrides)
    event = Event(**data)
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event


def _freeze_app_datetime(monkeypatch, frozen_now: datetime) -> None:
    """Freeze datetime.now() across loaded app route, service, and repository modules."""

    class _FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return frozen_now.replace(tzinfo=None)
            return frozen_now.astimezone(tz)

    target_prefixes = ("app.routes.", "app.services.", "app.repositories.")
    for module_name, module in list(sys.modules.items()):
        if module is None or not module_name.startswith(target_prefixes):
            continue
        if getattr(module, "datetime", None) is datetime:
            monkeypatch.setattr(module, "datetime", _FrozenDateTime)


# ---------------------------------------------------------------------------
# A. Authentication and Access
# ---------------------------------------------------------------------------


def test_unauthenticated_user_cannot_book_tickets(client, db_session):
    """Unauthenticated POST /api/events/{event_id}/book must return 401 and leave DB unchanged."""
    event = _create_db_event(db_session, available_seats=50, total_seats=50)

    response = client.post(
        _book_url(event.id),
        json={"tickets": 2},
    )

    assert response.status_code == 401
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 50


@pytest.mark.parametrize("token_mode", ["invalid", "expired"])
def test_booking_rejects_invalid_or_expired_token(client, db_session, token_mode):
    """POST /api/events/{event_id}/book must reject invalid or expired tokens with 401."""
    user = _create_db_user(
        db_session,
        name="Token Tester",
        email="tokentester@example.com",
        role=UserRole.USER,
    )
    event = _create_db_event(db_session, available_seats=25, total_seats=25)

    if token_mode == "invalid":
        token = "not.a.valid.jwt"
    else:
        token = create_access_token(
            data={"sub": user.email, "role": "User"},
            expires_delta=timedelta(seconds=-10),
        )

    response = client.post(
        _book_url(event.id),
        json={"tickets": 1},
        headers=_auth_headers(token),
    )

    assert response.status_code == 401
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 25


def test_authenticated_regular_user_can_book_tickets(client, db_session):
    """Authenticated regular User should be able to access POST /api/events/{event_id}/book."""
    user, headers = _create_user_with_headers(
        client,
        db_session,
        name="Regular Buyer",
        email="regular.buyer@example.com",
        role=UserRole.USER,
    )
    event = _create_db_event(db_session)

    response = client.post(
        _book_url(event.id),
        json={"tickets": 2},
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["user_id"] == user.id


def test_authenticated_admin_can_book_tickets(client, db_session):
    """Authenticated Admin user should also be allowed to book tickets."""
    admin, headers = _create_user_with_headers(
        client,
        db_session,
        name="Admin Buyer",
        email="admin.buyer@example.com",
        role=UserRole.ADMIN,
    )
    event = _create_db_event(db_session)

    response = client.post(
        _book_url(event.id),
        json={"tickets": 2},
        headers=headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["user_id"] == admin.id
    assert data["event_id"] == event.id
    assert data["status"] == BookingStatus.CONFIRMED.value


# ---------------------------------------------------------------------------
# B. Successful Booking
# ---------------------------------------------------------------------------


def test_create_booking_returns_201_with_expected_fields(client, db_session):
    """A valid booking must return 201 and all required BookingResponse fields."""
    user, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        ticket_price=Decimal("45.00"),
        total_seats=50,
        available_seats=50,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": 3},
        headers=headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert isinstance(data.get("id"), int)
    assert data["id"] > 0
    assert data["user_id"] == user.id
    assert data["event_id"] == event.id
    assert data["tickets"] == 3
    assert Decimal(str(data["total_price"])) == Decimal("135.00")
    assert data["status"] == "Confirmed"
    assert isinstance(data.get("booking_date"), str)
    parsed_timestamp = datetime.fromisoformat(
        data["booking_date"].replace("Z", "+00:00")
    )
    assert isinstance(parsed_timestamp, datetime)


def test_booking_is_persisted_in_database(client, db_session):
    """Successful booking must persist a matching Booking record in SQLite."""
    user, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        ticket_price=Decimal("80.00"),
        total_seats=40,
        available_seats=40,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": 4},
        headers=headers,
    )

    assert response.status_code == 201
    booking_id = response.json()["id"]

    db_booking = db_session.get(Booking, booking_id)
    assert db_booking is not None
    assert db_booking.user_id == user.id
    assert db_booking.event_id == event.id
    assert db_booking.tickets == 4
    assert db_booking.total_price == Decimal("320.00")
    assert db_booking.status == BookingStatus.CONFIRMED
    assert db_booking.booking_date is not None


def test_booking_decreases_available_seats_by_booked_tickets(client, db_session):
    """Booking tickets must deduct the exact booked quantity from available_seats."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        total_seats=100,
        available_seats=75,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": 7},
        headers=headers,
    )

    assert response.status_code == 201
    db_session.refresh(event)
    assert event.available_seats == 68
    assert event.total_seats == 100


def test_booking_single_ticket_succeeds(client, db_session):
    """Booking the minimum valid quantity of 1 ticket should succeed."""
    user, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        ticket_price=Decimal("65.50"),
        total_seats=20,
        available_seats=20,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": 1},
        headers=headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["user_id"] == user.id
    assert data["tickets"] == 1
    assert Decimal(str(data["total_price"])) == Decimal("65.50")

    db_session.refresh(event)
    assert event.available_seats == 19


def test_booking_all_remaining_available_seats_succeeds(client, db_session):
    """Booking all remaining available seats must succeed and reduce seats to zero."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        ticket_price=Decimal("30.00"),
        total_seats=50,
        available_seats=6,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": 6},
        headers=headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["tickets"] == 6
    assert Decimal(str(data["total_price"])) == Decimal("180.00")

    db_session.refresh(event)
    assert event.available_seats == 0


def test_booking_response_does_not_expose_sensitive_user_info(client, db_session):
    """Booking response must never expose passwords, hashes, or unrelated user secrets."""
    raw_password = "TopSecretBookingPass99!"
    user = _create_db_user(
        db_session,
        name="Private Buyer",
        email="private.buyer@example.com",
        password=raw_password,
        role=UserRole.USER,
    )
    token = _login_and_get_token(client, user.email, raw_password)
    event = _create_db_event(db_session)

    response = client.post(
        _book_url(event.id),
        json={"tickets": 2},
        headers=_auth_headers(token),
    )

    assert response.status_code == 201
    data = response.json()
    assert set(data.keys()) == {
        "id",
        "user_id",
        "event_id",
        "tickets",
        "total_price",
        "booking_date",
        "status",
    }
    assert "password" not in data
    assert "hashed_password" not in data
    assert "email" not in data
    assert raw_password not in response.text
    assert user.hashed_password not in response.text
    assert user.email not in response.text


# ---------------------------------------------------------------------------
# C. Ticket Quantity Validation
# ---------------------------------------------------------------------------


def test_booking_zero_tickets_is_rejected(client, db_session):
    """Requesting 0 tickets must be rejected without changing seats or creating records."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=30, available_seats=30)

    response = client.post(
        _book_url(event.id),
        json={"tickets": 0},
        headers=headers,
    )

    assert response.status_code == 422
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 30


@pytest.mark.parametrize("negative_tickets", [-1, -5, -100])
def test_booking_negative_tickets_is_rejected(client, db_session, negative_tickets):
    """Negative ticket quantities must be rejected with 422 and leave DB unchanged."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=30, available_seats=30)

    response = client.post(
        _book_url(event.id),
        json={"tickets": negative_tickets},
        headers=headers,
    )

    assert response.status_code == 422
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 30


@pytest.mark.parametrize("decimal_tickets", [0.5, 1.5, 2.75])
def test_booking_decimal_tickets_is_rejected(client, db_session, decimal_tickets):
    """Non-integer decimal ticket quantities must be rejected with 422."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=30, available_seats=30)

    response = client.post(
        _book_url(event.id),
        json={"tickets": decimal_tickets},
        headers=headers,
    )

    assert response.status_code == 422
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 30


@pytest.mark.parametrize("string_tickets", ["two", "abc", "", "1.5"])
def test_booking_string_tickets_is_rejected(client, db_session, string_tickets):
    """String ticket quantities must be rejected with 422 and leave DB unchanged."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=30, available_seats=30)

    response = client.post(
        _book_url(event.id),
        json={"tickets": string_tickets},
        headers=headers,
    )

    assert response.status_code == 422
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 30


def test_booking_missing_tickets_is_rejected(client, db_session):
    """Payloads omitting the tickets field must be rejected with 422."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=30, available_seats=30)

    response = client.post(
        _book_url(event.id),
        json={},
        headers=headers,
    )

    assert response.status_code == 422
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 30


def test_booking_null_tickets_is_rejected(client, db_session):
    """Payloads with null tickets must be rejected with 422."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=30, available_seats=30)

    response = client.post(
        _book_url(event.id),
        json={"tickets": None},
        headers=headers,
    )

    assert response.status_code == 422
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 30


@pytest.mark.parametrize("huge_quantity", [10**9, 10**18, 10**30])
def test_booking_extremely_large_quantity_is_rejected_safely(
    client, db_session, huge_quantity
):
    """Extremely large ticket quantities must return a 4xx rejection, never a 500 error."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=100, available_seats=100)

    response = client.post(
        _book_url(event.id),
        json={"tickets": huge_quantity},
        headers=headers,
    )

    assert response.status_code in (400, 409, 422)
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 100


# ---------------------------------------------------------------------------
# D. Seat Availability
# ---------------------------------------------------------------------------


def test_booking_more_tickets_than_available_seats_is_rejected(client, db_session):
    """Requesting more tickets than available_seats must fail without modifying DB."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=4)

    response = client.post(
        _book_url(event.id),
        json={"tickets": 5},
        headers=headers,
    )

    assert response.status_code in (400, 409)
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 4


def test_booking_when_no_seats_available_is_rejected(client, db_session):
    """Booking a sold-out event (available_seats == 0) must be rejected cleanly."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=0)

    response = client.post(
        _book_url(event.id),
        json={"tickets": 1},
        headers=headers,
    )

    assert response.status_code in (400, 409)
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 0


def test_booking_exact_remaining_seats_succeeds_and_blocks_next_booking(
    client, db_session
):
    """Booking exact remaining seats succeeds; any subsequent booking is then rejected."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=25, available_seats=3)

    success_response = client.post(
        _book_url(event.id),
        json={"tickets": 3},
        headers=headers,
    )
    assert success_response.status_code == 201
    db_session.refresh(event)
    assert event.available_seats == 0
    assert db_session.query(Booking).count() == 1

    sold_out_response = client.post(
        _book_url(event.id),
        json={"tickets": 1},
        headers=headers,
    )
    assert sold_out_response.status_code in (400, 409)
    db_session.refresh(event)
    assert event.available_seats == 0
    assert db_session.query(Booking).count() == 1


# ---------------------------------------------------------------------------
# E. Event Validation
# ---------------------------------------------------------------------------


def test_booking_nonexistent_event_returns_404(client, db_session):
    """Booking an event ID that does not exist must return 404 with event detail."""
    _, headers = _create_user_with_headers(client, db_session)

    response = client.post(
        _book_url(99999),
        json={"tickets": 1},
        headers=headers,
    )

    assert response.status_code == 404
    detail = response.json().get("detail", "")
    assert "event" in detail.lower()
    assert db_session.query(Booking).count() == 0


@pytest.mark.parametrize(
    "past_offset",
    [timedelta(days=365), timedelta(minutes=5), timedelta(seconds=1)],
)
def test_booking_past_event_is_rejected(client, db_session, past_offset):
    """Booking an event in the past must be rejected without altering DB state."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_date=datetime.now(timezone.utc) - past_offset,
        total_seats=40,
        available_seats=40,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": 2},
        headers=headers,
    )

    assert response.status_code in (400, 409, 422)
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 40


def test_booking_event_starting_exactly_at_current_time_is_rejected(
    client, db_session, monkeypatch
):
    """An event starting at the exact frozen UTC current time must be rejected."""
    _, headers = _create_user_with_headers(client, db_session)
    frozen_now = datetime(2099, 6, 15, 12, 0, 0, tzinfo=timezone.utc)
    event = _create_db_event(
        db_session,
        event_date=frozen_now,
        total_seats=40,
        available_seats=40,
    )

    _freeze_app_datetime(monkeypatch, frozen_now)

    response = client.post(
        _book_url(event.id),
        json={"tickets": 1},
        headers=headers,
    )

    assert response.status_code in (400, 409, 422)
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 40


def test_booking_future_event_succeeds(client, db_session):
    """An event strictly in the future UTC time must be bookable."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_date=datetime.now(timezone.utc) + timedelta(minutes=10),
        total_seats=40,
        available_seats=40,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": 2},
        headers=headers,
    )

    assert response.status_code == 201
    db_session.refresh(event)
    assert event.available_seats == 38


def test_booking_rejects_past_utc_event_expressed_with_positive_timezone_offset(
    client, db_session
):
    """Non-UTC offset datetimes must be compared in UTC so past events cannot be booked."""
    _, admin_headers = _create_user_with_headers(
        client,
        db_session,
        name="Offset Admin",
        email="offset.admin@example.com",
        role=UserRole.ADMIN,
    )
    _, buyer_headers = _create_user_with_headers(
        client,
        db_session,
        name="Offset Buyer",
        email="offset.buyer@example.com",
        role=UserRole.USER,
    )
    ist = timezone(timedelta(hours=5, minutes=30))
    past_in_utc_with_positive_offset = (
        datetime.now(timezone.utc) - timedelta(minutes=10)
    ).astimezone(ist)

    create_resp = client.post(
        EVENTS_URL,
        json={
            "event_code": "EVT-TZ-PAST-BOOK",
            "name": "Past IST Event",
            "venue": "Main Hall",
            "category": "Music",
            "event_date": past_in_utc_with_positive_offset.isoformat(),
            "ticket_price": "40.00",
            "total_seats": 20,
            "available_seats": 20,
        },
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    event_id = create_resp.json()["id"]

    response = client.post(
        _book_url(event_id),
        json={"tickets": 1},
        headers=buyer_headers,
    )

    assert response.status_code in (400, 409, 422)
    assert db_session.query(Booking).count() == 0
    db_event = db_session.get(Event, event_id)
    assert db_event.available_seats == 20


def test_booking_accepts_future_utc_event_expressed_with_negative_timezone_offset(
    client, db_session
):
    """A future UTC event expressed with a negative offset must still be bookable."""
    _, admin_headers = _create_user_with_headers(
        client,
        db_session,
        name="Neg Offset Admin",
        email="neg.offset.admin@example.com",
        role=UserRole.ADMIN,
    )
    _, buyer_headers = _create_user_with_headers(
        client,
        db_session,
        name="Neg Offset Buyer",
        email="neg.offset.buyer@example.com",
        role=UserRole.USER,
    )
    est = timezone(timedelta(hours=-5))
    future_in_utc_with_negative_offset = (
        datetime.now(timezone.utc) + timedelta(minutes=15)
    ).astimezone(est)

    create_resp = client.post(
        EVENTS_URL,
        json={
            "event_code": "EVT-TZ-FUT-BOOK",
            "name": "Future EST Event",
            "venue": "Main Hall",
            "category": "Music",
            "event_date": future_in_utc_with_negative_offset.isoformat(),
            "ticket_price": "40.00",
            "total_seats": 20,
            "available_seats": 20,
        },
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    event_id = create_resp.json()["id"]

    response = client.post(
        _book_url(event_id),
        json={"tickets": 2},
        headers=buyer_headers,
    )

    assert response.status_code == 201
    db_event = db_session.get(Event, event_id)
    assert db_event.available_seats == 18


# ---------------------------------------------------------------------------
# F. Price Calculation and Booking Snapshot
# ---------------------------------------------------------------------------


def test_booking_total_price_equals_ticket_price_times_quantity(client, db_session):
    """total_price must be computed server-side as ticket_price * tickets."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        ticket_price=Decimal("42.50"),
        total_seats=50,
        available_seats=50,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": 5},
        headers=headers,
    )

    assert response.status_code == 201
    assert Decimal(str(response.json()["total_price"])) == Decimal("212.50")


@pytest.mark.parametrize(
    ("ticket_price", "tickets", "expected_total"),
    [
        ("0.00", 4, "0.00"),
        ("12.34", 3, "37.02"),
        ("149.99", 2, "299.98"),
        ("0.01", 7, "0.07"),
    ],
)
def test_booking_decimal_currency_calculation_accuracy(
    client, db_session, ticket_price, tickets, expected_total
):
    """Decimal currency multiplication must remain exact across fractional prices."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_code=f"EVT-DEC-{ticket_price}-{tickets}",
        ticket_price=Decimal(ticket_price),
        total_seats=50,
        available_seats=50,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": tickets},
        headers=headers,
    )

    assert response.status_code == 201
    assert Decimal(str(response.json()["total_price"])) == Decimal(expected_total)
    db_booking = db_session.get(Booking, response.json()["id"])
    assert db_booking.total_price == Decimal(expected_total)


@pytest.mark.parametrize(
    ("ticket_price", "tickets", "expected_total"),
    [
        ("0.10", 3, "0.30"),
        ("19.99", 3, "59.97"),
        ("33.33", 3, "99.99"),
        ("1.15", 3, "3.45"),
    ],
)
def test_booking_price_calculation_avoids_floating_point_inaccuracy(
    client, db_session, ticket_price, tickets, expected_total
):
    """Classic binary floating-point pitfalls must not produce rounding drift."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_code=f"EVT-FLT-{ticket_price}-{tickets}",
        ticket_price=Decimal(ticket_price),
        total_seats=50,
        available_seats=50,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": tickets},
        headers=headers,
    )

    assert response.status_code == 201
    returned_total = Decimal(str(response.json()["total_price"]))
    assert returned_total == Decimal(expected_total)

    db_booking = db_session.get(Booking, response.json()["id"])
    assert db_booking.total_price == Decimal(expected_total)


def test_updating_event_price_does_not_alter_existing_booking_total_price(
    client, db_session
):
    """Existing booking total_price must snapshot the price at booking time."""
    _, admin_headers = _create_user_with_headers(
        client,
        db_session,
        name="Price Admin",
        email="price.admin@example.com",
        role=UserRole.ADMIN,
    )
    _, buyer_headers = _create_user_with_headers(
        client,
        db_session,
        name="Price Buyer",
        email="price.buyer@example.com",
        role=UserRole.USER,
    )
    event = _create_db_event(
        db_session,
        ticket_price=Decimal("49.99"),
        total_seats=50,
        available_seats=50,
    )

    first_booking_resp = client.post(
        _book_url(event.id),
        json={"tickets": 2},
        headers=buyer_headers,
    )
    assert first_booking_resp.status_code == 201
    first_booking_id = first_booking_resp.json()["id"]
    assert Decimal(str(first_booking_resp.json()["total_price"])) == Decimal("99.98")

    update_resp = client.put(
        f"{EVENTS_URL}/{event.id}",
        json={"ticket_price": "120.00"},
        headers=admin_headers,
    )
    assert update_resp.status_code == 200

    db_session.expire_all()
    first_booking = db_session.get(Booking, first_booking_id)
    assert first_booking.total_price == Decimal("99.98")

    second_booking_resp = client.post(
        _book_url(event.id),
        json={"tickets": 2},
        headers=buyer_headers,
    )
    assert second_booking_resp.status_code == 201
    assert Decimal(str(second_booking_resp.json()["total_price"])) == Decimal("240.00")

    db_session.expire_all()
    assert db_session.get(Booking, first_booking_id).total_price == Decimal("99.98")


# ---------------------------------------------------------------------------
# G. Database Integrity and Transaction Safety
# ---------------------------------------------------------------------------


def test_successful_booking_creates_exactly_one_record(client, db_session):
    """A single valid booking request must insert exactly one Booking row."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=30, available_seats=30)

    response = client.post(
        _book_url(event.id),
        json={"tickets": 3},
        headers=headers,
    )

    assert response.status_code == 201
    assert db_session.query(Booking).count() == 1


def test_unsuccessful_booking_leaves_database_unchanged(client, db_session):
    """An unsuccessful booking must leave all Booking and Event rows unchanged."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_code="EVT-UNCHANGED",
        ticket_price=Decimal("75.00"),
        total_seats=10,
        available_seats=3,
    )

    response = client.post(
        _book_url(event.id),
        json={"tickets": 10},
        headers=headers,
    )

    assert response.status_code in (400, 409)
    assert db_session.query(Booking).count() == 0
    db_session.refresh(event)
    assert event.available_seats == 3
    assert event.total_seats == 10
    assert event.ticket_price == Decimal("75.00")


def test_failed_booking_insert_rolls_back_seat_deduction(
    test_engine, client, db_session
):
    """If inserting the Booking fails mid-transaction, seat deduction must roll back."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=20, available_seats=20)
    TestingSessionLocal = create_session_factory(test_engine)

    with test_engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TRIGGER abort_booking_insert
                BEFORE INSERT ON bookings
                BEGIN
                    SELECT RAISE(ABORT, 'Simulated booking insert failure');
                END;
                """
            )
        )

    try:
        with TestClient(app, raise_server_exceptions=False) as non_raising_client:
            response = non_raising_client.post(
                _book_url(event.id),
                json={"tickets": 5},
                headers=headers,
            )
        assert response.status_code in (409, 500)
    finally:
        with test_engine.begin() as conn:
            conn.execute(text("DROP TRIGGER IF EXISTS abort_booking_insert;"))

    verify_session = TestingSessionLocal()
    try:
        persisted_event = verify_session.get(Event, event.id)
        assert persisted_event.available_seats == 20
        assert verify_session.query(Booking).count() == 0
    finally:
        verify_session.close()


def test_failed_seat_update_rolls_back_booking_creation(
    test_engine, client, db_session
):
    """If updating Event available_seats fails, no Booking record may be persisted."""
    _, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=20, available_seats=20)
    TestingSessionLocal = create_session_factory(test_engine)

    with test_engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TRIGGER abort_seat_update
                BEFORE UPDATE OF available_seats ON events
                BEGIN
                    SELECT RAISE(ABORT, 'Simulated seat update failure');
                END;
                """
            )
        )

    try:
        with TestClient(app, raise_server_exceptions=False) as non_raising_client:
            response = non_raising_client.post(
                _book_url(event.id),
                json={"tickets": 5},
                headers=headers,
            )
        assert response.status_code in (409, 500)
    finally:
        with test_engine.begin() as conn:
            conn.execute(text("DROP TRIGGER IF EXISTS abort_seat_update;"))

    verify_session = TestingSessionLocal()
    try:
        persisted_event = verify_session.get(Event, event.id)
        assert persisted_event.available_seats == 20
        assert verify_session.query(Booking).count() == 0
    finally:
        verify_session.close()


def test_sequential_booking_attempts_cannot_make_available_seats_negative(
    client, db_session
):
    """Multiple sequential booking attempts must never push available_seats below zero."""
    _, headers_a = _create_user_with_headers(
        client, db_session, name="Buyer A", email="buyera@example.com"
    )
    _, headers_b = _create_user_with_headers(
        client, db_session, name="Buyer B", email="buyerb@example.com"
    )
    event = _create_db_event(db_session, total_seats=5, available_seats=5)

    resp_1 = client.post(
        _book_url(event.id), json={"tickets": 3}, headers=headers_a
    )
    resp_2 = client.post(
        _book_url(event.id), json={"tickets": 3}, headers=headers_b
    )
    resp_3 = client.post(
        _book_url(event.id), json={"tickets": 2}, headers=headers_b
    )
    resp_4 = client.post(
        _book_url(event.id), json={"tickets": 1}, headers=headers_a
    )

    assert resp_1.status_code == 201
    assert resp_2.status_code in (400, 409)
    assert resp_3.status_code == 201
    assert resp_4.status_code in (400, 409)

    db_session.refresh(event)
    assert event.available_seats == 0
    bookings = db_session.query(Booking).filter(Booking.event_id == event.id).all()
    assert len(bookings) == 2
    assert sum(b.tickets for b in bookings) == 5


def test_concurrent_booking_attempts_cannot_oversell_or_make_seats_negative(
    test_engine, db_session
):
    """Concurrent booking attempts using separate DB sessions must not oversell seats."""
    TestingSessionLocal = create_session_factory(test_engine)

    def _thread_safe_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    event = _create_db_event(db_session, total_seats=3, available_seats=3)

    app.dependency_overrides[get_db] = _thread_safe_get_db
    try:
        with TestClient(app) as setup_client:
            user_headers_list = []
            for idx in range(4):
                _, headers = _create_user_with_headers(
                    setup_client,
                    db_session,
                    name=f"Concurrent Buyer {idx}",
                    email=f"concurrent{idx}@example.com",
                )
                user_headers_list.append(headers)

        async def _dispatch_concurrent_bookings() -> list[int]:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver"
            ) as async_client:
                responses = await asyncio.gather(
                    *(
                        async_client.post(
                            _book_url(event.id),
                            json={"tickets": 2},
                            headers=headers,
                        )
                        for headers in user_headers_list
                    )
                )
            return [resp.status_code for resp in responses]

        statuses = asyncio.run(_dispatch_concurrent_bookings())
    finally:
        app.dependency_overrides.clear()

    assert all(code in (201, 400, 409) for code in statuses)
    assert statuses.count(201) == 1

    verify_session = TestingSessionLocal()
    try:
        persisted_event = verify_session.get(Event, event.id)
        persisted_bookings = (
            verify_session.query(Booking)
            .filter(Booking.event_id == event.id)
            .all()
        )
        assert persisted_event.available_seats == 1
        assert persisted_event.available_seats >= 0
        assert len(persisted_bookings) == 1
        assert (
            sum(b.tickets for b in persisted_bookings) + persisted_event.available_seats
            == persisted_event.total_seats
        )
    finally:
        verify_session.close()
