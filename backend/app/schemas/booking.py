from datetime import datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, StrictInt


class BookingStatus(str, Enum):
    """Allowed booking statuses in schemas."""

    CONFIRMED = "Confirmed"
    CANCELLED = "Cancelled"


class BookingBase(BaseModel):
    """Shared booking attributes and validation constraints."""

    event_id: int = Field(..., gt=0)
    tickets: int = Field(..., ge=1)


class BookingRequest(BaseModel):
    """Schema for booking tickets via POST /api/events/{event_id}/book."""

    tickets: StrictInt = Field(..., ge=1)


class BookingCreate(BookingBase):
    """Schema for requesting a new ticket booking."""


class BookingResponse(BookingBase):
    """Schema for returning booking details."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    total_price: Decimal = Field(..., ge=0)
    booking_date: datetime
    status: BookingStatus
