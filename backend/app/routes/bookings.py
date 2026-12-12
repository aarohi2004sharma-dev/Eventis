from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.booking import BookingRequest, BookingResponse
from app.services import booking_service
from app.services.booking_service import (
    EventNotBookableError,
    InsufficientSeatsError,
    InvalidBookingQuantityError,
)
from app.services.event_service import EventNotFoundError

router = APIRouter(prefix="/api/events", tags=["Bookings"])


@router.post(
    "/{event_id}/book",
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
