from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.booking import BookingRequest, BookingResponse
from app.services import booking_service
from app.services.booking_service import (
    BookingAlreadyCancelledError,
    BookingCancellationClosedError,
    BookingNotFoundError,
    BookingOwnershipError,
    EventNotBookableError,
    InsufficientSeatsError,
    InvalidBookingQuantityError,
)
from app.services.event_service import EventNotFoundError

router = APIRouter(tags=["Bookings"])


@router.post(
    "/api/events/{event_id}/book",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def book_event_tickets(
    event_id: int,
    booking_request: BookingRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BookingResponse:
    """Book one or more tickets for an upcoming event (Authenticated users)."""
    user_id = current_user.id
    try:
        booking = booking_service.create_booking(
            db,
            user_id=user_id,
            event_id=event_id,
            tickets=booking_request.tickets,
        )
    except EventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except EventNotBookableError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except InsufficientSeatsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except InvalidBookingQuantityError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return BookingResponse.model_validate(booking)


@router.get(
    "/api/bookings/me",
    response_model=List[BookingResponse],
    status_code=status.HTTP_200_OK,
)
def get_my_bookings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[BookingResponse]:
    """Return the authenticated user's own booking history."""
    bookings = booking_service.list_user_bookings(db, user_id=current_user.id)
    return [BookingResponse.model_validate(booking) for booking in bookings]


@router.post(
    "/api/bookings/{booking_id}/cancel",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
)
def cancel_booking(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BookingResponse:
    """Cancel an owned booking before the event starts and restore seats."""
    user_id = current_user.id
    try:
        booking = booking_service.cancel_booking(
            db,
            user_id=user_id,
            booking_id=booking_id,
        )
    except (BookingNotFoundError, EventNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except BookingOwnershipError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except BookingAlreadyCancelledError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except (BookingCancellationClosedError, EventNotBookableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return BookingResponse.model_validate(booking)
