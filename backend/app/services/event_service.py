from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.event import Event
from app.repositories import event_repository
from app.schemas.event import EventCreate, EventUpdate


class EventNotFoundError(Exception):
    """Raised when the requested event does not exist."""

    def __init__(self, message: str = "Event not found") -> None:
        super().__init__(message)


class DuplicateEventCodeError(Exception):
    """Raised when an event_code conflicts with an existing event."""

    def __init__(
        self, message: str = "An event with this event code already exists"
    ) -> None:
        super().__init__(message)


class InvalidEventUpdateError(Exception):
    """Raised when an event update violates domain constraints."""

    def __init__(self, message: str = "Invalid event update data") -> None:
        super().__init__(message)


class EventDeletionConflictError(Exception):
    """Raised when an event cannot be deleted due to existing bookings."""

    def __init__(
        self, message: str = "Cannot delete event with existing bookings"
    ) -> None:
        super().__init__(message)


def _normalize_utc_datetime(value: datetime) -> datetime:
    """Normalize a datetime to timezone-aware UTC for consistent storage/queries."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _get_event_or_raise(db: Session, event_id: int) -> Event:
    """Fetch an event by ID or raise EventNotFoundError."""
    event = event_repository.get_event_by_id(db, event_id)
    if event is None:
        raise EventNotFoundError()
    return event


def _ensure_unique_event_code(
    db: Session, event_code: str, *, exclude_event_id: Optional[int] = None
) -> None:
    """Raise DuplicateEventCodeError if another event already uses event_code."""
    existing = event_repository.get_event_by_code(db, event_code)
    if existing is not None and existing.id != exclude_event_id:
        raise DuplicateEventCodeError()


def create_event(db: Session, event_data: EventCreate) -> Event:
    """Validate uniqueness, normalize UTC datetime, and persist a new event."""
    _ensure_unique_event_code(db, event_data.event_code)
    normalized_date = _normalize_utc_datetime(event_data.event_date)

    try:
        return event_repository.create_event(
            db,
            event_code=event_data.event_code,
            name=event_data.name,
            venue=event_data.venue,
            category=event_data.category,
            event_date=normalized_date,
            ticket_price=event_data.ticket_price,
            total_seats=event_data.total_seats,
            available_seats=event_data.available_seats,
        )
    except IntegrityError as exc:
        raise DuplicateEventCodeError() from exc


def list_upcoming_events(db: Session) -> List[Event]:
    """Return upcoming events strictly after current UTC time in chronological order."""
    current_utc_time = datetime.now(timezone.utc)
    return event_repository.list_upcoming_events(db, current_utc_time)


def update_event(db: Session, event_id: int, update_data: EventUpdate) -> Event:
    """Validate and apply partial or full updates to an existing event."""
    event = _get_event_or_raise(db, event_id)
    updates = update_data.model_dump(exclude_unset=True)

    if not updates:
        return event

    if any(value is None for value in updates.values()):
        raise InvalidEventUpdateError("Event fields cannot be null")

    if "event_code" in updates:
        _ensure_unique_event_code(db, updates["event_code"], exclude_event_id=event.id)

    if "event_date" in updates:
        updates["event_date"] = _normalize_utc_datetime(updates["event_date"])

    effective_total = updates.get("total_seats", event.total_seats)
    effective_available = updates.get("available_seats", event.available_seats)
    if effective_available > effective_total:
        raise InvalidEventUpdateError("available_seats cannot exceed total_seats")

    try:
        return event_repository.update_event(db, event, updates)
    except IntegrityError as exc:
        if "event_code" in updates:
            _ensure_unique_event_code(
                db, updates["event_code"], exclude_event_id=event.id
            )
        raise InvalidEventUpdateError("Event update violates data constraints") from exc


def delete_event(db: Session, event_id: int) -> None:
    """Delete an event after verifying it exists and has no historical bookings."""
    event = _get_event_or_raise(db, event_id)

    if event_repository.has_bookings(db, event.id):
        raise EventDeletionConflictError()

    try:
        event_repository.delete_event(db, event)
    except IntegrityError as exc:
        raise EventDeletionConflictError() from exc
