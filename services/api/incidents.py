"""Strict Pydantic model for centralized HealthCore incidents."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.shared.incidents import (
    INCIDENT_CATEGORIES,
    INCIDENT_ORIGINS,
    INCIDENT_STATUSES,
    INCIDENT_TITLE_MAX_LENGTH,
    validate_branch,
)


def utc_now() -> datetime:
    """Return an aware UTC timestamp for persistence defaults."""
    return datetime.now(timezone.utc)


class IncidentStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    DISCARDED = "discarded"


class IncidentOrigin(str, Enum):
    CUSTOMER = "customer"
    BRANCH = "branch"
    INTERNAL = "internal"


class IncidentCreate(BaseModel):
    """Client-writable fields for creating an incident."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=INCIDENT_TITLE_MAX_LENGTH)
    description: str = Field(min_length=1)
    category: str
    origin: IncidentOrigin
    branch: str
    external_id: str | None = Field(default=None, min_length=1, max_length=128)

    @field_validator("title", "description")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("El campo no puede estar vacío.")
        return normalized

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        normalized = value.strip()
        if normalized not in INCIDENT_CATEGORIES:
            raise ValueError("La categoría no pertenece al catálogo permitido.")
        return normalized

    @field_validator("branch")
    @classmethod
    def validate_branch_value(cls, value: str) -> str:
        try:
            return validate_branch(value)
        except ValueError as exc:
            raise ValueError("La sede debe ser 'central' o usar el prefijo US- o UK-.") from exc


class IncidentStatusUpdate(BaseModel):
    """Request payload for the lifecycle-only update endpoint."""

    model_config = ConfigDict(extra="forbid")
    status: IncidentStatus


class Incident(BaseModel):
    """Persistable incident entity; server-controlled IDs and timestamps."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True, frozen=True)

    id: UUID = Field(default_factory=uuid4)
    title: str = Field(min_length=1, max_length=INCIDENT_TITLE_MAX_LENGTH)
    description: str = Field(min_length=1)
    category: str
    status: IncidentStatus = IncidentStatus.OPEN
    origin: IncidentOrigin
    branch: str
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    external_id: str | None = Field(default=None, min_length=1, max_length=128)

    @field_validator("title", "description")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("must not be empty")
        return normalized

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        normalized = value.strip()
        if normalized not in INCIDENT_CATEGORIES:
            raise ValueError(f"category must be one of: {', '.join(sorted(INCIDENT_CATEGORIES))}")
        return normalized

    @field_validator("status", mode="before")
    @classmethod
    def validate_status_catalog(cls, value: object) -> object:
        normalized = value.value if isinstance(value, IncidentStatus) else value
        if normalized not in INCIDENT_STATUSES:
            raise ValueError(f"status must be one of: {', '.join(sorted(INCIDENT_STATUSES))}")
        return normalized

    @field_validator("origin", mode="before")
    @classmethod
    def validate_origin_catalog(cls, value: object) -> object:
        normalized = value.value if isinstance(value, IncidentOrigin) else value
        if normalized not in INCIDENT_ORIGINS:
            raise ValueError(f"origin must be one of: {', '.join(sorted(INCIDENT_ORIGINS))}")
        return normalized

    @field_validator("branch")
    @classmethod
    def validate_branch_value(cls, value: str) -> str:
        return validate_branch(value)

    @field_validator("external_id")
    @classmethod
    def normalize_external_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("external_id must be omitted or non-empty")
        return normalized

    @field_validator("created_at", "updated_at")
    @classmethod
    def require_timezone_aware_timestamps(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include timezone information")
        return value.astimezone(timezone.utc)

    @classmethod
    def create(cls, **data: object) -> "Incident":
        """Create a new incident, always setting server-owned timestamps together."""
        now = utc_now()
        data.pop("id", None)
        data.pop("created_at", None)
        data["updated_at"] = now
        data["created_at"] = now
        return cls.model_validate(data)

    def touch(self) -> "Incident":
        """Return an updated immutable copy with a fresh updated_at timestamp."""
        return self.model_copy(update={"updated_at": utc_now()})

    def model_dump(self, *args: object, **kwargs: object) -> dict[str, object]:
        """Persist UUIDs and timestamps in JSON-compatible format by default."""
        kwargs.setdefault("mode", "json")
        return super().model_dump(*args, **kwargs)


__all__ = [
    "Incident",
    "IncidentCreate",
    "IncidentOrigin",
    "IncidentStatus",
    "IncidentStatusUpdate",
]
