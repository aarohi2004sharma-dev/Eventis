from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserRole(str, Enum):
    """Allowed user roles in request and response schemas."""

    USER = "User"
    ADMIN = "Admin"


class UserBase(BaseModel):
    """Shared user attributes."""

    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    role: UserRole = UserRole.USER


class UserCreate(UserBase):
    """Schema for creating a new user."""

    password: str = Field(..., min_length=1)


class UserResponse(UserBase):
    """Public user representation omitting sensitive password fields."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
