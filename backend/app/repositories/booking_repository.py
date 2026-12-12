from datetime import datetime
from decimal import Decimal
import time
from typing import Callable, List, Optional, TypeVar

from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.models.booking import Booking, BookingStatus
from app.models.event import Event

_T = TypeVar("_T")
_SQLITE_MAX_INT = 2**63 - 1
_MAX_LOCK_RETRIES = 10
_LOCK_RETRY_BASE_SECONDS = 0.01


def _is_sqlite_lock_error(exc: OperationalError) -> bool:
    """Return True if an OperationalError represents a transient SQLite lock."""
    message = str(exc).lower()
    return "database is locked" in message or "database table is locked" in message


def _is_sqlite_session(db: Session) -> bool:
    """Return True when the session is bound to a SQLite engine."""
    bind = db.get_bind()
    return bind is not None and bind.dialect.name == "sqlite"


def execute_booking_transaction(
    db: Session,
    operation: Callable[[], _T],
) -> _T:
    """Run a booking operation inside an atomic transaction with SQLite lock safety."""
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
            if isinstance(result, Booking):
                db.refresh(result)
            return result
        except OperationalError as exc:
            db.rollback()
            if is_sqlite and _is_sqlite_lock_error(exc) and attempt < _MAX_LOCK_RETRIES - 1:
                time.sleep(_LOCK_RETRY_BASE_SECONDS * (attempt + 1))
                continue
            raise
        except Exception:
            db.rollback()
            raise

    raise RuntimeError("Exceeded maximum SQLite lock retry attempts")


def get_event_for_booking(db: Session, event_id: int) -> Optional[Event]:
    """Fetch an event by ID inside the active booking transaction."""
    query = db.query(Event).filter(Event.id == event_id)
    if not _is_sqlite_session(db):
        query = query.with_for_update()
    return query.first()


def deduct_available_seats(db: Session, *, event_id: int, tickets: int) -> bool:
    """Atomically deduct seats only if available_seats >= tickets."""
    if tickets <= 0 or tickets > _SQLITE_MAX_INT:
        return False

    updated_rows = (
        db.query(Event)
        .filter(Event.id == event_id, Event.available_seats >= tickets)
        .update(
            {Event.available_seats: Event.available_seats - tickets},
            synchronize_session=False,
        )
    )
    return updated_rows == 1


def create_booking_record(
    db: Session,
    *,
    user_id: int,
    event_id: int,
    tickets: int,
    total_price: Decimal,
    booking_date: datetime,
    status: BookingStatus = BookingStatus.CONFIRMED,
) -> Booking:
    """Insert and flush a new Booking record inside the active transaction."""
    booking = Booking(
        user_id=user_id,
        event_id=event_id,
        tickets=tickets,
        total_price=total_price,
        booking_date=booking_date,
        status=status,
    )
    db.add(booking)
    db.flush()
    return booking


def get_bookings_by_user_id(db: Session, user_id: int) -> List[Booking]:
    """Return all bookings belonging to user_id ordered from newest to oldest."""
    return (
        db.query(Booking)
        .filter(Booking.user_id == user_id)
        .order_by(Booking.booking_date.desc(), Booking.id.desc())
        .all()
    )


def get_booking_by_id(db: Session, booking_id: int) -> Optional[Booking]:
    """Fetch a booking by ID inside the active transaction."""
    query = db.query(Booking).filter(Booking.id == booking_id)
    if not _is_sqlite_session(db):
        query = query.with_for_update()
    return query.first()


def mark_booking_cancelled(db: Session, *, booking_id: int) -> bool:
    """Atomically transition a Confirmed booking to Cancelled."""
    updated_rows = (
        db.query(Booking)
        .filter(
            Booking.id == booking_id,
            Booking.status == BookingStatus.CONFIRMED,
        )
        .update(
            {Booking.status: BookingStatus.CANCELLED},
            synchronize_session=False,
        )
    )
    return updated_rows == 1


def restore_available_seats(db: Session, *, event_id: int, tickets: int) -> bool:
    """Atomically restore cancelled tickets back to Event.available_seats."""
    if tickets <= 0 or tickets > _SQLITE_MAX_INT:
        return False

    updated_rows = (
        db.query(Event)
        .filter(
            Event.id == event_id,
            Event.available_seats + tickets <= Event.total_seats,
        )
        .update(
            {Event.available_seats: Event.available_seats + tickets},
            synchronize_session=False,
        )
    )
    return updated_rows == 1
