from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.event import Event


def get_event_by_id(db: Session, event_id: int) -> Optional[Event]:
    """Return the event matching the given ID, or None if not found."""
    return db.query(Event).filter(Event.id == event_id).first()


def get_event_by_code(db: Session, event_code: str) -> Optional[Event]:
    """Return the event matching the given event_code, or None if not found."""
    return db.query(Event).filter(Event.event_code == event_code).first()


def list_upcoming_events(db: Session, current_time: datetime) -> List[Event]:
    """Return upcoming events strictly after current_time in chronological order."""
    return (
        db.query(Event)
        .filter(Event.event_date > current_time)
        .order_by(Event.event_date.asc(), Event.id.asc())
        .all()
    )


def has_bookings(db: Session, event_id: int) -> bool:
    """Return True if any booking records reference the given event ID."""
    return (
        db.query(Booking.id).filter(Booking.event_id == event_id).first()
        is not None
    )


def _commit_or_rollback(db: Session) -> None:
    """Commit the current transaction, rolling back cleanly on database errors."""
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise


def create_event(
    db: Session,
    *,
    event_code: str,
    name: str,
    venue: str,
    category: str,
    event_date: datetime,
    ticket_price: Decimal,
    total_seats: int,
    available_seats: int,
) -> Event:
    """Create and persist a new Event record, rolling back on constraint errors."""
    event = Event(
        event_code=event_code,
        name=name,
        venue=venue,
        category=category,
        event_date=event_date,
        ticket_price=ticket_price,
        total_seats=total_seats,
        available_seats=available_seats,
    )
    db.add(event)
    _commit_or_rollback(db)
    db.refresh(event)
    return event


def update_event(db: Session, event: Event, updates: Dict[str, Any]) -> Event:
    """Apply validated field updates to an Event record and persist them."""
    for field, value in updates.items():
        setattr(event, field, value)

    _commit_or_rollback(db)
    db.refresh(event)
    return event


def delete_event(db: Session, event: Event) -> None:
    """Delete an Event record, rolling back cleanly on integrity errors."""
    db.delete(event)
    _commit_or_rollback(db)
