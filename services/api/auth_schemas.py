"""Pydantic contracts for user credentials and profile data."""

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserRole(str, Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    USER = "user"


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class UserCreate(BaseModel):
    """Registration input; profile details are persisted separately."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1)
    role: UserRole = Field(default=UserRole.USER, exclude=True)
    name: str | None = None
    phone: str | None = None
    address: str | None = None

    @field_validator("name")
    @classmethod
    def reject_whitespace_only_name(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("name must not be empty")
        return value


class UserLogin(BaseModel):
    """Credentials accepted by a token endpoint."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1)


class UserResponse(BaseModel):
    """Public user representation; never contains the password hash."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    email: EmailStr
    is_active: bool
    role: UserRole
    created_at: datetime


class UserUpdate(BaseModel):
    """Mutable user fields; authorization is enforced by the service."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr | None = None
    role: UserRole | None = None


class ProfileCreate(BaseModel):
    """Profile input, stored separately from authentication credentials."""

    model_config = ConfigDict(extra="forbid")

    user_id: int
    name: str | None = None
    phone: str | None = None
    address: str | None = None

    @field_validator("name")
    @classmethod
    def reject_whitespace_only_name(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("name must not be empty")
        return value


class ProfileUpdate(BaseModel):
    """Profile fields that may be modified independently of credentials."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    phone: str | None = None
    address: str | None = None

    @field_validator("name")
    @classmethod
    def reject_whitespace_only_name(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("name must not be empty")
        return value


class ProfileResponse(BaseModel):
    """Public profile representation, separate from the User record."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    user_id: int
    name: str | None = None
    phone: str | None = None
    address: str | None = None
