from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Column, DateTime, Integer, Numeric, String
from sqlalchemy.orm import relationship

from app.database.base import Base


class Event(Base):
    """SQLAlchemy model for events available for ticket booking."""

    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("ticket_price >= 0", name="ck_events_ticket_price_non_negative"),
        CheckConstraint("total_seats >= 0", name="ck_events_total_seats_non_negative"),
        CheckConstraint(
            "available_seats >= 0",
            name="ck_events_available_seats_non_negative",
        ),
        CheckConstraint(
            "available_seats <= total_seats",
            name="ck_events_available_seats_lte_total_seats",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    event_code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    venue = Column(String(200), nullable=False)
    category = Column(String(100), nullable=False)
    event_date = Column(DateTime(timezone=True), nullable=False)
    ticket_price = Column(Numeric(10, 2), nullable=False)
    total_seats = Column(Integer, nullable=False)
    available_seats = Column(Integer, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    bookings = relationship("Booking", back_populates="event")

    def __repr__(self) -> str:
        return (
            f"<Event(id={self.id!r}, event_code={self.event_code!r}, "
            f"name={self.name!r})>"
        )
