from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.booking import Booking
from app.models.event import Event
from app.models.user import User


def _create_user(db_session, email: str = "buyer@example.com") -> User:
    """Persist and return a User for Booking tests."""
    user = User(
        name="Booking User",
        email=email,
        hashed_password="hashed_password",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _create_event(db_session, event_code: str = "EVT-BOOK-001") -> Event:
    """Persist and return an Event for Booking tests."""
    event = Event(
        event_code=event_code,
        name="Concert Night",
        venue="City Arena",
        category="Music",
        event_date=datetime(2026, 12, 25, 20, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("75.00"),
        total_seats=100,
        available_seats=100,
    )
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event


def test_create_booking_success(db_session):
    """A valid Booking should be persisted with an auto-generated ID."""
    user = _create_user(db_session)
    event = _create_event(db_session)

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=2,
        total_price=Decimal("150.00"),
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)

    assert booking.id is not None
    assert booking.user_id == user.id
    assert booking.event_id == event.id
    assert booking.tickets == 2
    assert booking.total_price == Decimal("150.00")


def test_retrieve_booking_by_id(db_session):
    """A persisted Booking should be retrievable by its primary key ID."""
    user = _create_user(db_session)
    event = _create_event(db_session)

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=3,
        total_price=Decimal("225.00"),
    )
    db_session.add(booking)
    db_session.commit()

    retrieved = db_session.get(Booking, booking.id)

    assert retrieved is not None
    assert retrieved.id == booking.id
    assert retrieved.tickets == 3
    assert retrieved.total_price == Decimal("225.00")


def test_booking_requires_existing_user(db_session):
    """Booking referencing a non-existent user_id should raise IntegrityError."""
    event = _create_event(db_session)

    booking = Booking(
        user_id=99999,
        event_id=event.id,
        tickets=1,
        total_price=Decimal("75.00"),
    )
    db_session.add(booking)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_booking_requires_existing_event(db_session):
    """Booking referencing a non-existent event_id should raise IntegrityError."""
    user = _create_user(db_session)

    booking = Booking(
        user_id=user.id,
        event_id=99999,
        tickets=1,
        total_price=Decimal("75.00"),
    )
    db_session.add(booking)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


@pytest.mark.parametrize("field_name", ["user_id", "event_id", "tickets", "total_price"])
def test_booking_required_fields_cannot_be_null(db_session, field_name):
    """Required Booking columns must reject NULL values with IntegrityError."""
    user = _create_user(db_session)
    event = _create_event(db_session)

    data = {
        "user_id": user.id,
        "event_id": event.id,
        "tickets": 1,
        "total_price": Decimal("75.00"),
    }
    data[field_name] = None

    booking = Booking(**data)
    db_session.add(booking)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_booking_date_is_auto_generated(db_session):
    """booking_date should be automatically populated upon Booking creation."""
    user = _create_user(db_session)
    event = _create_event(db_session)

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=1,
        total_price=Decimal("75.00"),
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)

    assert booking.booking_date is not None
    assert isinstance(booking.booking_date, datetime)


def test_booking_default_status_is_confirmed(db_session):
    """Booking status should default to 'Confirmed' when not specified."""
    user = _create_user(db_session)
    event = _create_event(db_session)

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=1,
        total_price=Decimal("75.00"),
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)

    assert booking.status == "Confirmed"


@pytest.mark.parametrize("status_value", ["Confirmed", "Cancelled"])
def test_booking_confirmed_and_cancelled_statuses_can_be_stored(db_session, status_value):
    """Booking status should store both 'Confirmed' and 'Cancelled' values."""
    user = _create_user(db_session)
    event = _create_event(db_session)

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=1,
        total_price=Decimal("75.00"),
        status=status_value,
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)

    assert booking.status == status_value


@pytest.mark.parametrize("invalid_tickets", [0, -1])
def test_booking_tickets_must_be_greater_than_zero(db_session, invalid_tickets):
    """Tickets less than or equal to zero should violate check constraint."""
    user = _create_user(db_session)
    event = _create_event(db_session)

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=invalid_tickets,
        total_price=Decimal("75.00"),
    )
    db_session.add(booking)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_booking_total_price_cannot_be_negative(db_session):
    """Negative total_price should violate database check constraint."""
    user = _create_user(db_session)
    event = _create_event(db_session)

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=1,
        total_price=Decimal("-10.00"),
    )
    db_session.add(booking)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_booking_user_relationship(db_session):
    """Booking.user and User.bookings relationships should work bidirectionally."""
    user = _create_user(db_session)
    event = _create_event(db_session)

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=2,
        total_price=Decimal("150.00"),
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)
    db_session.refresh(user)

    assert booking.user is not None
    assert booking.user.id == user.id
    assert booking.user.email == user.email
    assert len(user.bookings) == 1
    assert user.bookings[0].id == booking.id


def test_booking_event_relationship(db_session):
    """Booking.event and Event.bookings relationships should work bidirectionally."""
    user = _create_user(db_session)
    event = _create_event(db_session)

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=2,
        total_price=Decimal("150.00"),
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)
    db_session.refresh(event)

    assert booking.event is not None
    assert booking.event.id == event.id
    assert booking.event.event_code == event.event_code
    assert len(event.bookings) == 1
    assert event.bookings[0].id == booking.id
