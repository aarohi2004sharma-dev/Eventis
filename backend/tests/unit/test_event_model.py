from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.event import Event


def _build_event(**overrides) -> Event:
    """Create a valid Event instance for tests with optional field overrides."""
    data = {
        "event_code": "EVT-2026-001",
        "name": "Tech Summit 2026",
        "venue": "Grand Convention Center",
        "category": "Technology",
        "event_date": datetime(2026, 12, 20, 18, 0, tzinfo=timezone.utc),
        "ticket_price": Decimal("99.50"),
        "total_seats": 100,
        "available_seats": 100,
    }
    data.update(overrides)
    return Event(**data)


def test_create_event_success(db_session):
    """A valid Event should be persisted with an auto-generated ID and created_at."""
    event = _build_event()
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)

    assert event.id is not None
    assert event.event_code == "EVT-2026-001"
    assert event.name == "Tech Summit 2026"
    assert event.venue == "Grand Convention Center"
    assert event.category == "Technology"
    assert event.ticket_price == Decimal("99.50")
    assert event.created_at is not None
    assert isinstance(event.created_at, datetime)


def test_retrieve_event_by_id(db_session):
    """A persisted Event should be retrievable by its primary key ID."""
    event = _build_event(event_code="EVT-2026-002", name="Music Fest")
    db_session.add(event)
    db_session.commit()

    retrieved = db_session.get(Event, event.id)

    assert retrieved is not None
    assert retrieved.id == event.id
    assert retrieved.event_code == "EVT-2026-002"
    assert retrieved.name == "Music Fest"


def test_event_code_must_be_unique(db_session):
    """Creating two Events with the same event_code should raise IntegrityError."""
    event_one = _build_event(event_code="EVT-UNIQUE-1")
    event_two = _build_event(event_code="EVT-UNIQUE-1", name="Duplicate Code Event")
    db_session.add(event_one)
    db_session.commit()

    db_session.add(event_two)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


@pytest.mark.parametrize(
    "field_name",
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
def test_event_required_fields_cannot_be_null(db_session, field_name):
    """Required Event columns must reject NULL values with IntegrityError."""
    event = _build_event(**{field_name: None})
    db_session.add(event)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_event_initial_seat_values(db_session):
    """Event should accurately store initial total_seats and available_seats values."""
    event = _build_event(total_seats=250, available_seats=250)
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)

    assert event.total_seats == 250
    assert event.available_seats == 250


def test_event_ticket_price_cannot_be_negative(db_session):
    """Negative ticket_price should violate database check constraint."""
    event = _build_event(ticket_price=Decimal("-10.00"))
    db_session.add(event)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_event_total_seats_cannot_be_negative(db_session):
    """Negative total_seats should violate database check constraint."""
    event = _build_event(total_seats=-5, available_seats=0)
    db_session.add(event)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_event_available_seats_cannot_be_negative(db_session):
    """Negative available_seats should violate database check constraint."""
    event = _build_event(total_seats=50, available_seats=-1)
    db_session.add(event)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_event_available_seats_cannot_exceed_total_seats(db_session):
    """available_seats greater than total_seats should violate check constraint."""
    event = _build_event(total_seats=50, available_seats=51)
    db_session.add(event)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
