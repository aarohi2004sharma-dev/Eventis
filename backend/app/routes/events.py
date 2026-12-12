from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database.session import get_db
from app.models.user import User
from app.schemas.event import (
    EventAddSeatsRequest,
    EventCreate,
    EventResponse,
    EventUpdate,
)
from app.services import event_service
from app.services.event_service import (
    DuplicateEventCodeError,
    EventDeletionConflictError,
    EventNotFoundError,
    InvalidEventSearchError,
    InvalidEventUpdateError,
)

router = APIRouter(prefix="/api/events", tags=["Events"])


@router.post("", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
def create_event(
    event_data: EventCreate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> EventResponse:
    """Create a new event (Admin only)."""
    try:
        event = event_service.create_event(db, event_data)
    except DuplicateEventCodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return EventResponse.model_validate(event)


@router.get("", response_model=List[EventResponse], status_code=status.HTTP_200_OK)
def list_events(db: Session = Depends(get_db)) -> List[EventResponse]:
    """Return upcoming events in ascending chronological order (Public)."""
    events = event_service.list_upcoming_events(db)
    return [EventResponse.model_validate(event) for event in events]


@router.get(
    "/search",
    response_model=List[EventResponse],
    status_code=status.HTTP_200_OK,
)
def search_events(
    name: Optional[str] = Query(
        default=None,
        description="Case-insensitive partial match on event name.",
    ),
    venue: Optional[str] = Query(
        default=None,
        description="Case-insensitive partial match on event venue.",
    ),
    category: Optional[str] = Query(
        default=None,
        description="Case-insensitive partial match on event category.",
    ),
    start_date: Optional[str] = Query(
        default=None,
        description=(
            "Inclusive start date or datetime in ISO-8601 format "
            "(e.g. 2099-06-01 or 2099-06-01T00:00:00Z)."
        ),
    ),
    end_date: Optional[str] = Query(
        default=None,
        description=(
            "Inclusive end date or datetime in ISO-8601 format "
            "(e.g. 2099-06-30 or 2099-06-30T23:59:59Z)."
        ),
    ),
    min_price: Optional[str] = Query(
        default=None,
        description="Inclusive minimum ticket price (>= 0, e.g. 25.00).",
    ),
    max_price: Optional[str] = Query(
        default=None,
        description="Inclusive maximum ticket price (>= 0, e.g. 150.00).",
    ),
    db: Session = Depends(get_db),
) -> List[EventResponse]:
    """Search and filter upcoming events in ascending chronological order (Public)."""
    try:
        events = event_service.search_upcoming_events(
            db,
            name=name,
            venue=venue,
            category=category,
            start_date=start_date,
            end_date=end_date,
            min_price=min_price,
            max_price=max_price,
        )
    except InvalidEventSearchError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return [EventResponse.model_validate(event) for event in events]


@router.put("/{event_id}", response_model=EventResponse, status_code=status.HTTP_200_OK)
def update_event(
    event_id: int,
    event_data: EventUpdate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> EventResponse:
    """Update an existing event by ID (Admin only)."""
    try:
        event = event_service.update_event(db, event_id, event_data)
    except EventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except DuplicateEventCodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except InvalidEventUpdateError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return EventResponse.model_validate(event)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: int,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an existing event by ID (Admin only)."""
    try:
        event_service.delete_event(db, event_id)
    except EventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except EventDeletionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{event_id}/add-seats",
    response_model=EventResponse,
    status_code=status.HTTP_200_OK,
)
def add_event_seats(
    event_id: int,
    seat_data: EventAddSeatsRequest,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> EventResponse:
    """Increase total and available seats for an existing event (Admin only)."""
    try:
        event = event_service.add_event_seats(db, event_id, seat_data.seats)
    except EventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidEventUpdateError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return EventResponse.model_validate(event)
