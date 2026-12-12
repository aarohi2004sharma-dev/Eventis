from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation
import re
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


class InvalidEventSearchError(Exception):
    """Raised when event search query parameters fail validation."""

    def __init__(self, message: str = "Invalid event search parameters") -> None:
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


def _normalize_optional_text(value: Optional[str]) -> Optional[str]:
    """Trim whitespace and convert empty strings to None."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _parse_search_datetime(
    raw_value: Optional[str], *, field_name: str, is_end_bound: bool
) -> Optional[datetime]:
    """Parse an ISO-8601 datetime or YYYY-MM-DD date string into UTC datetime."""
    cleaned = _normalize_optional_text(raw_value)
    if cleaned is None:
        return None

    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", cleaned):
        try:
            parsed_date = date.fromisoformat(cleaned)
        except ValueError as exc:
            raise InvalidEventSearchError(
                f"Invalid {field_name}: '{cleaned}'"
            ) from exc

        bound_time = time.max if is_end_bound else time.min
        return datetime.combine(parsed_date, bound_time, tzinfo=timezone.utc)

    iso_candidate = f"{cleaned[:-1]}+00:00" if cleaned.endswith(("Z", "z")) else cleaned
    try:
        parsed_dt = datetime.fromisoformat(iso_candidate)
    except ValueError as exc:
        raise InvalidEventSearchError(f"Invalid {field_name}: '{cleaned}'") from exc

    return _normalize_utc_datetime(parsed_dt)


def _parse_search_price(
    raw_value: Optional[str], *, field_name: str
) -> Optional[Decimal]:
    """Parse and validate a non-negative Decimal price filter."""
    cleaned = _normalize_optional_text(raw_value)
    if cleaned is None:
        return None

    try:
        parsed_price = Decimal(cleaned)
    except InvalidOperation as exc:
        raise InvalidEventSearchError(f"Invalid {field_name}: '{cleaned}'") from exc

    if not parsed_price.is_finite() or parsed_price < 0:
        raise InvalidEventSearchError(
            f"{field_name} must be a non-negative number"
        )

    return parsed_price


def search_upcoming_events(
    db: Session,
    *,
    name: Optional[str] = None,
    venue: Optional[str] = None,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    min_price: Optional[str] = None,
    max_price: Optional[str] = None,
) -> List[Event]:
    """Validate search filters, normalize UTC dates, and return matching upcoming events."""
    parsed_start = _parse_search_datetime(
        start_date, field_name="start_date", is_end_bound=False
    )
    parsed_end = _parse_search_datetime(
        end_date, field_name="end_date", is_end_bound=True
    )
    if parsed_start is not None and parsed_end is not None and parsed_start > parsed_end:
        raise InvalidEventSearchError("start_date cannot be after end_date")

    parsed_min_price = _parse_search_price(min_price, field_name="min_price")
    parsed_max_price = _parse_search_price(max_price, field_name="max_price")
    if (
        parsed_min_price is not None
        and parsed_max_price is not None
        and parsed_min_price > parsed_max_price
    ):
        raise InvalidEventSearchError("min_price cannot be greater than max_price")

    current_utc_time = datetime.now(timezone.utc)
    return event_repository.search_upcoming_events(
        db,
        current_time=current_utc_time,
        name=_normalize_optional_text(name),
        venue=_normalize_optional_text(venue),
        category=_normalize_optional_text(category),
        start_date=parsed_start,
        end_date=parsed_end,
        min_price=parsed_min_price,
        max_price=parsed_max_price,
    )


def _validate_event_seat_capacity_update(
    db: Session, event: Event, updates: dict
) -> None:
    """Ensure updated seat counts stay consistent with total_seats and confirmed bookings."""
    effective_total = updates.get("total_seats", event.total_seats)
    effective_available = updates.get("available_seats", event.available_seats)
    if effective_available > effective_total:
        raise InvalidEventUpdateError("available_seats cannot exceed total_seats")

    if "total_seats" in updates or "available_seats" in updates:
        confirmed_booked_tickets = event_repository.get_confirmed_booked_tickets(
            db, event.id
        )
        if effective_available + confirmed_booked_tickets > effective_total:
            raise InvalidEventUpdateError(
                "available_seats plus confirmed booked tickets cannot exceed total_seats"
            )


def update_event(db: Session, event_id: int, update_data: EventUpdate) -> Event:
    """Validate and apply partial or full updates to an existing event atomically."""
    updates = update_data.model_dump(exclude_unset=True)

    def _update_atomically() -> Event:
        # Acquire the Event row lock before any non-locking SELECT so snapshot-based
        # isolation levels evaluate confirmed bookings after serialization.
        event = event_repository.get_event_for_update(db, event_id)
        if event is None:
            raise EventNotFoundError()

        if not updates:
            return event

        if any(value is None for value in updates.values()):
            raise InvalidEventUpdateError("Event fields cannot be null")

        if "event_code" in updates:
            _ensure_unique_event_code(
                db, updates["event_code"], exclude_event_id=event.id
            )

        if "event_date" in updates:
            updates["event_date"] = _normalize_utc_datetime(updates["event_date"])

        _validate_event_seat_capacity_update(db, event, updates)
        return event_repository.apply_event_updates(db, event, updates)

    try:
        return event_repository.execute_event_write_transaction(db, _update_atomically)
    except IntegrityError as exc:
        if "event_code" in updates:
            _ensure_unique_event_code(
                db, updates["event_code"], exclude_event_id=event_id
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


def add_event_seats(db: Session, event_id: int, seats: int) -> Event:
    """Atomically increase total_seats and available_seats by the requested count."""
    if isinstance(seats, bool) or not isinstance(seats, int) or seats < 1:
        raise InvalidEventUpdateError("seats must be a positive integer")

    try:
        updated_event = event_repository.add_event_seats(
            db, event_id=event_id, seats=seats
        )
    except ValueError as exc:
        raise InvalidEventUpdateError(str(exc)) from exc

    if updated_event is None:
        raise EventNotFoundError()

    return updated_event
