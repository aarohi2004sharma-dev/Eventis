from datetime import datetime
from decimal import Decimal
import time
from typing import Any, Callable, Dict, List, Optional, TypeVar

from sqlalchemy import func, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.booking import Booking, BookingStatus
from app.models.event import Event

_T = TypeVar("_T")
_SQLITE_MAX_INT = 2**63 - 1
_MAX_LOCK_RETRIES = 10
_LOCK_RETRY_BASE_SECONDS = 0.01


def get_event_by_id(db: Session, event_id: int) -> Optional[Event]:
    """Return the event matching the given ID, or None if not found."""
    return db.query(Event).filter(Event.id == event_id).first()


def get_event_for_update(db: Session, event_id: int) -> Optional[Event]:
    """Fetch an event by ID inside an active write transaction with row locking when supported."""
    query = db.query(Event).filter(Event.id == event_id)
    if not _is_sqlite_session(db):
        query = query.with_for_update()
    return query.first()


def get_confirmed_booked_tickets(db: Session, event_id: int) -> int:
    """Return the total number of tickets across Confirmed bookings for an event."""
    total = (
        db.query(func.coalesce(func.sum(Booking.tickets), 0))
        .filter(
            Booking.event_id == event_id,
            Booking.status == BookingStatus.CONFIRMED,
        )
        .scalar()
    )
    return int(total or 0)


def get_event_by_code(db: Session, event_code: str) -> Optional[Event]:
    """Return the event matching the given event_code, or None if not found."""
    return db.query(Event).filter(Event.event_code == event_code).first()


def list_upcoming_events(db: Session, current_time: datetime) -> List[Event]:
    """Return upcoming events strictly after current_time in chronological order."""
    return search_upcoming_events(db, current_time=current_time)


def _escape_like_pattern(value: str) -> str:
    """Escape SQL LIKE wildcard characters so user input matches literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_upcoming_events(
    db: Session,
    *,
    current_time: datetime,
    name: Optional[str] = None,
    venue: Optional[str] = None,
    category: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    min_price: Optional[Decimal] = None,
    max_price: Optional[Decimal] = None,
) -> List[Event]:
    """Return upcoming events matching all supplied filters in chronological order."""
    query = db.query(Event).filter(Event.event_date > current_time)

    for column, text_filter in (
        (Event.name, name),
        (Event.venue, venue),
        (Event.category, category),
    ):
        if text_filter is not None:
            pattern = f"%{_escape_like_pattern(text_filter)}%"
            query = query.filter(column.ilike(pattern, escape="\\"))

    if start_date is not None:
        query = query.filter(Event.event_date >= start_date)
    if end_date is not None:
        query = query.filter(Event.event_date <= end_date)
    if min_price is not None:
        query = query.filter(Event.ticket_price >= min_price)
    if max_price is not None:
        query = query.filter(Event.ticket_price <= max_price)

    return query.order_by(Event.event_date.asc(), Event.id.asc()).all()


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


def _assign_event_updates(event: Event, updates: Dict[str, Any]) -> None:
    """Assign validated field updates onto an Event ORM instance."""
    for field, value in updates.items():
        setattr(event, field, value)


def update_event(db: Session, event: Event, updates: Dict[str, Any]) -> Event:
    """Apply validated field updates to an Event record and persist them."""
    _assign_event_updates(event, updates)
    _commit_or_rollback(db)
    db.refresh(event)
    return event


def apply_event_updates(db: Session, event: Event, updates: Dict[str, Any]) -> Event:
    """Apply validated field updates to an Event record inside an active transaction."""
    _assign_event_updates(event, updates)
    db.flush()
    return event


def delete_event(db: Session, event: Event) -> None:
    """Delete an Event record, rolling back cleanly on integrity errors."""
    db.delete(event)
    _commit_or_rollback(db)


def _is_sqlite_session(db: Session) -> bool:
    """Return True when the session is bound to a SQLite engine."""
    bind = db.get_bind()
    return bind is not None and bind.dialect.name == "sqlite"


def _is_sqlite_lock_error(exc: OperationalError) -> bool:
    """Return True if an OperationalError represents a transient SQLite lock."""
    message = str(exc).lower()
    return "database is locked" in message or "database table is locked" in message


def execute_event_write_transaction(
    db: Session,
    operation: Callable[[], _T],
) -> _T:
    """Run an event write operation inside an atomic transaction with SQLite lock safety."""
    is_sqlite = _is_sqlite_session(db)

    for attempt in range(_MAX_LOCK_RETRIES):
        try:
            # Clear any read-only DEFERRED transaction (e.g. from auth lookup)
            # before acquiring an IMMEDIATE write lock on SQLite.
            if db.in_transaction():
                db.rollback()

            if is_sqlite:
                db.execute(text("BEGIN IMMEDIATE"))

            result = operation()
            db.commit()
            if isinstance(result, Event):
                db.refresh(result)
            return result
        except OperationalError as exc:
            db.rollback()
            if (
                is_sqlite
                and _is_sqlite_lock_error(exc)
                and attempt < _MAX_LOCK_RETRIES - 1
            ):
                time.sleep(_LOCK_RETRY_BASE_SECONDS * (attempt + 1))
                continue
            raise
        except Exception:
            db.rollback()
            raise

    raise RuntimeError("Exceeded maximum SQLite lock retry attempts")


def add_event_seats(db: Session, *, event_id: int, seats: int) -> Optional[Event]:
    """Atomically increment total_seats and available_seats for an event."""
    if seats <= 0 or seats > _SQLITE_MAX_INT:
        raise ValueError("seats must be a positive integer within supported bounds")

    def _increment_atomically() -> Optional[Event]:
        event = get_event_for_update(db, event_id)
        if event is None:
            return None

        if event.total_seats > _SQLITE_MAX_INT - seats:
            raise ValueError("seats addition exceeds maximum supported seat capacity")

        updated_rows = (
            db.query(Event)
            .filter(Event.id == event_id)
            .update(
                {
                    Event.total_seats: Event.total_seats + seats,
                    Event.available_seats: Event.available_seats + seats,
                },
                synchronize_session=False,
            )
        )
        if updated_rows == 0:
            return None

        db.expire_all()
        return db.query(Event).filter(Event.id == event_id).first()

    return execute_event_write_transaction(db, _increment_atomically)
