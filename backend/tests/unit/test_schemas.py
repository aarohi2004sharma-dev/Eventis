from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.schemas import (
    BookingCreate,
    BookingResponse,
    EventCreate,
    EventResponse,
    EventUpdate,
    UserCreate,
    UserResponse,
)


# ---------------------------------------------------------------------------
# User schemas
# ---------------------------------------------------------------------------


def test_user_create_valid_data():
    """Valid UserCreate payload should be accepted with default role 'User'."""
    user = UserCreate(
        name="Alice Johnson",
        email="alice@example.com",
        password="strongpassword123",
    )

    assert user.name == "Alice Johnson"
    assert user.email == "alice@example.com"
    assert user.password == "strongpassword123"
    assert user.role == "User"


@pytest.mark.parametrize("bad_email", ["not-an-email", "missing-domain@", "@no-user.com"])
def test_user_invalid_email_rejected(bad_email):
    """UserCreate should reject malformed email addresses."""
    with pytest.raises(ValidationError):
        UserCreate(
            name="Alice Johnson",
            email=bad_email,
            password="strongpassword123",
        )


@pytest.mark.parametrize("missing_field", ["name", "email", "password"])
def test_user_create_missing_required_fields_rejected(missing_field):
    """UserCreate should reject payloads missing required fields."""
    payload = {
        "name": "Alice Johnson",
        "email": "alice@example.com",
        "password": "strongpassword123",
    }
    del payload[missing_field]

    with pytest.raises(ValidationError):
        UserCreate(**payload)


def test_user_response_does_not_expose_hashed_password():
    """UserResponse must never expose hashed_password even from ORM-like objects."""
    assert "hashed_password" not in UserResponse.model_fields

    fake_orm_user = SimpleNamespace(
        id=1,
        name="Alice Johnson",
        email="alice@example.com",
        hashed_password="super_secret_hash_value",
        role="User",
        created_at=datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc),
    )

    response = UserResponse.model_validate(fake_orm_user)
    dumped = response.model_dump()

    assert response.id == 1
    assert response.email == "alice@example.com"
    assert "hashed_password" not in dumped
    assert "password" not in dumped


@pytest.mark.parametrize("role_value", ["User", "Admin"])
def test_user_valid_roles_accepted(role_value):
    """UserCreate and UserResponse should accept 'User' and 'Admin' roles."""
    user_in = UserCreate(
        name="Role User",
        email="role@example.com",
        password="secret",
        role=role_value,
    )
    assert user_in.role == role_value

    user_out = UserResponse(
        id=1,
        name="Role User",
        email="role@example.com",
        role=role_value,
        created_at=datetime.now(timezone.utc),
    )
    assert user_out.role == role_value


def test_user_invalid_role_rejected():
    """UserCreate should reject unsupported role values."""
    with pytest.raises(ValidationError):
        UserCreate(
            name="Bad Role",
            email="badrole@example.com",
            password="secret",
            role="SuperAdmin",
        )


# ---------------------------------------------------------------------------
# Event schemas
# ---------------------------------------------------------------------------


def _valid_event_payload() -> dict:
    return {
        "event_code": "EVT-2026-100",
        "name": "PyCon Summit",
        "venue": "Tech Hall",
        "category": "Conference",
        "event_date": datetime(2026, 12, 28, 9, 30, tzinfo=timezone.utc),
        "ticket_price": Decimal("149.99"),
        "total_seats": 200,
        "available_seats": 200,
    }


def test_event_create_and_response_valid_data():
    """Valid EventCreate, EventUpdate, and EventResponse payloads should pass."""
    event_in = EventCreate(**_valid_event_payload())
    assert event_in.event_code == "EVT-2026-100"
    assert event_in.ticket_price == Decimal("149.99")
    assert event_in.total_seats == 200
    assert event_in.available_seats == 200

    event_update = EventUpdate(name="PyCon Summit Updated", ticket_price=Decimal("120.00"))
    assert event_update.name == "PyCon Summit Updated"
    assert event_update.ticket_price == Decimal("120.00")

    event_out = EventResponse(
        id=10,
        created_at=datetime.now(timezone.utc),
        **_valid_event_payload(),
    )
    assert event_out.id == 10
    assert event_out.event_code == "EVT-2026-100"


@pytest.mark.parametrize(
    "missing_field",
    [
        "event_code",
        "name",
        "venue",
        "category",
        "event_date",
        "ticket_price",
        "total_seats",
        "available_seats",
    ],
)
def test_event_create_missing_required_fields_rejected(missing_field):
    """EventCreate should reject payloads missing any required field."""
    payload = _valid_event_payload()
    del payload[missing_field]

    with pytest.raises(ValidationError):
        EventCreate(**payload)


def test_event_negative_ticket_price_rejected():
    """EventCreate and EventUpdate should reject negative ticket prices."""
    payload = _valid_event_payload()
    payload["ticket_price"] = Decimal("-1.00")

    with pytest.raises(ValidationError):
        EventCreate(**payload)

    with pytest.raises(ValidationError):
        EventUpdate(ticket_price=Decimal("-0.01"))


def test_event_negative_total_seats_rejected():
    """EventCreate and EventUpdate should reject negative total_seats."""
    payload = _valid_event_payload()
    payload["total_seats"] = -10
    payload["available_seats"] = 0

    with pytest.raises(ValidationError):
        EventCreate(**payload)

    with pytest.raises(ValidationError):
        EventUpdate(total_seats=-1)


def test_event_negative_available_seats_rejected():
    """EventCreate and EventUpdate should reject negative available_seats."""
    payload = _valid_event_payload()
    payload["available_seats"] = -5

    with pytest.raises(ValidationError):
        EventCreate(**payload)

    with pytest.raises(ValidationError):
        EventUpdate(available_seats=-1)


def test_event_available_seats_cannot_exceed_total_seats():
    """EventCreate and EventUpdate should reject available_seats > total_seats."""
    payload = _valid_event_payload()
    payload["total_seats"] = 50
    payload["available_seats"] = 51

    with pytest.raises(ValidationError):
        EventCreate(**payload)

    with pytest.raises(ValidationError):
        EventUpdate(total_seats=50, available_seats=51)


def test_event_valid_datetime_values_accepted():
    """EventCreate should accept both datetime objects and valid ISO datetime strings."""
    payload = _valid_event_payload()
    payload["event_date"] = "2026-12-30T19:00:00Z"

    event = EventCreate(**payload)
    assert isinstance(event.event_date, datetime)
    assert event.event_date.year == 2026
    assert event.event_date.month == 12
    assert event.event_date.day == 30


# ---------------------------------------------------------------------------
# Booking schemas
# ---------------------------------------------------------------------------


def test_booking_create_and_response_valid_data():
    """Valid BookingCreate and BookingResponse payloads should be accepted."""
    booking_in = BookingCreate(event_id=5, tickets=2)
    assert booking_in.event_id == 5
    assert booking_in.tickets == 2

    booking_out = BookingResponse(
        id=1,
        user_id=3,
        event_id=5,
        tickets=2,
        total_price=Decimal("299.98"),
        booking_date=datetime.now(timezone.utc),
        status="Confirmed",
    )
    assert booking_out.id == 1
    assert booking_out.total_price == Decimal("299.98")
    assert booking_out.status == "Confirmed"


@pytest.mark.parametrize("invalid_tickets", [0, -1, -5])
def test_booking_tickets_must_be_at_least_one(invalid_tickets):
    """BookingCreate and BookingResponse should reject tickets < 1."""
    with pytest.raises(ValidationError):
        BookingCreate(event_id=1, tickets=invalid_tickets)

    with pytest.raises(ValidationError):
        BookingResponse(
            id=1,
            user_id=1,
            event_id=1,
            tickets=invalid_tickets,
            total_price=Decimal("50.00"),
            booking_date=datetime.now(timezone.utc),
            status="Confirmed",
        )


def test_booking_negative_total_price_rejected():
    """BookingResponse should reject negative total_price values."""
    with pytest.raises(ValidationError):
        BookingResponse(
            id=1,
            user_id=1,
            event_id=1,
            tickets=1,
            total_price=Decimal("-10.00"),
            booking_date=datetime.now(timezone.utc),
            status="Confirmed",
        )


@pytest.mark.parametrize("status_value", ["Confirmed", "Cancelled"])
def test_booking_valid_statuses_accepted(status_value):
    """BookingResponse should accept 'Confirmed' and 'Cancelled' statuses."""
    booking = BookingResponse(
        id=1,
        user_id=1,
        event_id=1,
        tickets=1,
        total_price=Decimal("50.00"),
        booking_date=datetime.now(timezone.utc),
        status=status_value,
    )
    assert booking.status == status_value


def test_booking_invalid_status_rejected():
    """BookingResponse should reject unsupported booking statuses."""
    with pytest.raises(ValidationError):
        BookingResponse(
            id=1,
            user_id=1,
            event_id=1,
            tickets=1,
            total_price=Decimal("50.00"),
            booking_date=datetime.now(timezone.utc),
            status="Pending",
        )


@pytest.mark.parametrize("missing_field", ["event_id", "tickets"])
def test_booking_create_missing_required_fields_rejected(missing_field):
    """BookingCreate should reject payloads missing required fields."""
    payload = {"event_id": 1, "tickets": 2}
    del payload[missing_field]

    with pytest.raises(ValidationError):
        BookingCreate(**payload)


@pytest.mark.parametrize(
    "missing_field",
    ["id", "user_id", "event_id", "tickets", "total_price", "booking_date", "status"],
)
def test_booking_response_missing_required_fields_rejected(missing_field):
    """BookingResponse should reject payloads missing required fields."""
    payload = {
        "id": 1,
        "user_id": 1,
        "event_id": 1,
        "tickets": 2,
        "total_price": Decimal("100.00"),
        "booking_date": datetime.now(timezone.utc),
        "status": "Confirmed",
    }
    del payload[missing_field]

    with pytest.raises(ValidationError):
        BookingResponse(**payload)
