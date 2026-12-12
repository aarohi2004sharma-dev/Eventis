from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator


def _ensure_available_seats_within_total(
    total_seats: Optional[int], available_seats: Optional[int]
) -> None:
    """Validate that available_seats does not exceed total_seats when both are set."""
    if (
        total_seats is not None
        and available_seats is not None
        and available_seats > total_seats
    ):
        raise ValueError("available_seats cannot exceed total_seats")


class EventBase(BaseModel):
    """Shared event attributes and validation constraints."""

    event_code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=200)
    venue: str = Field(..., min_length=1, max_length=200)
    category: str = Field(..., min_length=1, max_length=100)
    event_date: datetime
    ticket_price: Decimal = Field(..., ge=0)
    total_seats: int = Field(..., ge=0)
    available_seats: int = Field(..., ge=0)


class EventCreate(EventBase):
    """Schema for creating a new event."""

    @model_validator(mode="after")
    def validate_seat_capacity(self) -> "EventCreate":
        _ensure_available_seats_within_total(self.total_seats, self.available_seats)
        return self


class EventUpdate(BaseModel):
    """Schema for partially updating an existing event."""

    event_code: Optional[str] = Field(default=None, min_length=1, max_length=50)
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    venue: Optional[str] = Field(default=None, min_length=1, max_length=200)
    category: Optional[str] = Field(default=None, min_length=1, max_length=100)
    event_date: Optional[datetime] = None
    ticket_price: Optional[Decimal] = Field(default=None, ge=0)
    total_seats: Optional[int] = Field(default=None, ge=0)
    available_seats: Optional[int] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_seat_capacity(self) -> "EventUpdate":
        _ensure_available_seats_within_total(self.total_seats, self.available_seats)
        return self


class EventAddSeatsRequest(BaseModel):
    """Schema for adding seats to an event via POST /api/events/{event_id}/add-seats."""

    seats: StrictInt = Field(..., ge=1)


class EventResponse(EventBase):
    """Schema for returning event details."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
