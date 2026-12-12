from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List

from sqlalchemy.orm import Session

from app.models.booking import Booking, BookingStatus
from app.repositories import booking_repository
from app.services.event_service import EventNotFoundError, _normalize_utc_datetime


class EventNotBookableError(Exception):
    """Raised when attempting to book an event that is not in the future."""

    def __init__(
        self, message: str = "Cannot book tickets for a past or started event"
    ) -> None:
        super().__init__(message)


class InsufficientSeatsError(Exception):
    """Raised when requested tickets exceed available seats."""

    def __init__(self, message: str = "Not enough available seats") -> None:
        super().__init__(message)


class InvalidBookingQuantityError(Exception):
    """Raised when ticket quantity violates booking constraints."""

    def __init__(self, message: str = "Tickets must be at least 1") -> None:
        super().__init__(message)


class BookingNotFoundError(Exception):
    """Raised when the requested booking does not exist."""

    def __init__(self, message: str = "Booking not found") -> None:
        super().__init__(message)


class BookingOwnershipError(Exception):
    """Raised when a user attempts to modify a booking they do not own."""

    def __init__(
        self, message: str = "Not authorized to cancel this booking"
    ) -> None:
        super().__init__(message)


class BookingAlreadyCancelledError(Exception):
    """Raised when attempting to cancel a booking that is already cancelled."""

    def __init__(self, message: str = "Booking is already cancelled") -> None:
        super().__init__(message)


class BookingCancellationClosedError(Exception):
    """Raised when attempting to cancel a booking at or after event start time."""

    def __init__(
        self, message: str = "Cannot cancel booking after the event has started"
    ) -> None:
        super().__init__(message)


def _calculate_total_price(ticket_price: Decimal, tickets: int) -> Decimal:
    """Compute exact 2-decimal currency total without binary floating-point drift."""
    unit_price = (
        ticket_price
        if isinstance(ticket_price, Decimal)
        else Decimal(str(ticket_price))
    )
    return (unit_price * Decimal(tickets)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def create_booking(
    db: Session,
    *,
    user_id: int,
    event_id: int,
    tickets: int,
) -> Booking:
    """Validate event availability, atomically deduct seats, and persist a booking."""
    if tickets < 1:
        raise InvalidBookingQuantityError()

    def _book_atomically() -> Booking:
        event = booking_repository.get_event_for_booking(db, event_id)
        if event is None:
            raise EventNotFoundError()

        current_utc_time = datetime.now(timezone.utc)
        event_utc_date = _normalize_utc_datetime(event.event_date)
        if event_utc_date <= current_utc_time:
            raise EventNotBookableError()

        if tickets > event.available_seats:
            raise InsufficientSeatsError()

        deducted = booking_repository.deduct_available_seats(
            db, event_id=event.id, tickets=tickets
        )
        if not deducted:
            raise InsufficientSeatsError()

        total_price = _calculate_total_price(event.ticket_price, tickets)
        return booking_repository.create_booking_record(
            db,
            user_id=user_id,
            event_id=event.id,
            tickets=tickets,
            total_price=total_price,
            booking_date=current_utc_time,
            status=BookingStatus.CONFIRMED,
        )

    return booking_repository.execute_booking_transaction(db, _book_atomically)


def list_user_bookings(db: Session, *, user_id: int) -> List[Booking]:
    """Return all bookings belonging to the given user."""
    return booking_repository.get_bookings_by_user_id(db, user_id)


def cancel_booking(
    db: Session,
    *,
    user_id: int,
    booking_id: int,
) -> Booking:
    """Validate ownership and event start time, cancel booking, and restore seats."""

    def _cancel_atomically() -> Booking:
        booking = booking_repository.get_booking_by_id(db, booking_id)
        if booking is None:
            raise BookingNotFoundError()

        if booking.user_id != user_id:
            raise BookingOwnershipError()

        if booking.status != BookingStatus.CONFIRMED:
            raise BookingAlreadyCancelledError()

        event = booking_repository.get_event_for_booking(db, booking.event_id)
        if event is None:
            raise EventNotFoundError()

        current_utc_time = datetime.now(timezone.utc)
        event_utc_date = _normalize_utc_datetime(event.event_date)
        if event_utc_date <= current_utc_time:
            raise BookingCancellationClosedError()

        cancelled = booking_repository.mark_booking_cancelled(db, booking_id=booking.id)
        if not cancelled:
            raise BookingAlreadyCancelledError()

        restored = booking_repository.restore_available_seats(
            db, event_id=event.id, tickets=booking.tickets
        )
        if not restored:
            raise EventNotBookableError("Unable to restore event seats")

        return booking

    return booking_repository.execute_booking_transaction(db, _cancel_atomically)
