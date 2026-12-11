from datetime import datetime, timezone
import enum

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Integer,
    Numeric,
)
from sqlalchemy.orm import relationship

from app.database.base import Base


class BookingStatus(str, enum.Enum):
    """Allowed statuses for event bookings."""

    CONFIRMED = "Confirmed"
    CANCELLED = "Cancelled"


class Booking(Base):
    """SQLAlchemy model for ticket bookings linking a User and an Event."""

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("tickets > 0", name="ck_bookings_tickets_positive"),
        CheckConstraint("total_price >= 0", name="ck_bookings_total_price_non_negative"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False, index=True)
    tickets = Column(Integer, nullable=False)
    total_price = Column(Numeric(10, 2), nullable=False)
    booking_date = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    status = Column(
        SqlEnum(
            BookingStatus,
            name="booking_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=BookingStatus.CONFIRMED,
    )

    user = relationship("User", back_populates="bookings")
    event = relationship("Event", back_populates="bookings")

    def __repr__(self) -> str:
        return (
            f"<Booking(id={self.id!r}, user_id={self.user_id!r}, "
            f"event_id={self.event_id!r}, status={self.status!r})>"
        )
