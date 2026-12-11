from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _normalize_email_value(value: EmailStr) -> str:
    """Normalize email addresses by stripping whitespace and lowercasing."""
    return str(value).strip().lower()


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


class UserRegister(BaseModel):
    """Schema for public user registration requests."""

    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_non_empty_name(cls, value: str) -> str:
        """Strip whitespace and reject empty or whitespace-only names."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("Name must not be empty or whitespace")
        return stripped

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email addresses to lowercase for consistent uniqueness checks."""
        return _normalize_email_value(value)


class UserLogin(BaseModel):
    """Schema for user login credentials."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email addresses consistently with registration."""
        return _normalize_email_value(value)


class TokenResponse(BaseModel):
    """Schema for JWT login responses."""

    access_token: str
    token_type: str = "bearer"


class UserResponse(UserBase):
    """Public user representation omitting sensitive password fields."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
