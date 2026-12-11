from datetime import datetime, timezone
import enum

from sqlalchemy import Column, DateTime, Enum as SqlEnum, Integer, String
from sqlalchemy.orm import relationship

from app.database.base import Base


class UserRole(str, enum.Enum):
    """Allowed roles for Eventis users."""

    USER = "User"
    ADMIN = "Admin"


class User(Base):
    """SQLAlchemy model for Eventis users."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(
        SqlEnum(
            UserRole,
            name="user_role",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=UserRole.USER,
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    bookings = relationship("Booking", back_populates="user")

    def __repr__(self) -> str:
        return f"<User(id={self.id!r}, email={self.email!r}, role={self.role!r})>"
