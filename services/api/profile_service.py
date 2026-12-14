"""TinyDB persistence and business rules for user profiles."""

from typing import Any

from fastapi import HTTPException, status
from tinydb.table import Document

try:  # Package import from repository root.
    from .auth_schemas import ProfileResponse, ProfileUpdate
    from .database import profiles_table
except ImportError:  # Direct imports when running from services/api.
    from auth_schemas import ProfileResponse, ProfileUpdate
    from database import profiles_table

_PROFILE_PUBLIC_FIELDS = ("id", "user_id", "name", "phone", "address")
_ALLOWED_UPDATE_FIELDS = {"name", "phone", "address"}


def _as_mapping(data: Any) -> dict[str, Any]:
    if hasattr(data, "model_dump"):
        return data.model_dump(mode="json", exclude_unset=True)
    if isinstance(data, dict):
        return dict(data)
    raise TypeError("data must be a mapping or Pydantic model")


def _profile_response(record: dict[str, Any]) -> ProfileResponse:
    payload = {
        field: record[field]
        for field in _PROFILE_PUBLIC_FIELDS
        if field in record
    }
    return ProfileResponse.model_validate(payload)


def _get_profile_document(user_id: int) -> Document | None:
    return profiles_table.get(lambda profile: profile.get("user_id") == user_id)


def get_profile_by_user_id(user_id: int) -> ProfileResponse | None:
    """Return a user's profile, or None if no linked profile exists."""
    record = _get_profile_document(user_id)
    return _profile_response(record) if record is not None else None


def update_profile(
    user_id: int,
    data: ProfileUpdate | dict[str, Any],
) -> ProfileResponse:
    """Update the linked profile's name, phone, and address fields."""
    record = _get_profile_document(user_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Perfil no encontrado")

    updates = _as_mapping(data)
    unsupported = set(updates) - _ALLOWED_UPDATE_FIELDS
    if unsupported:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Campos de perfil no permitidos")
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No hay cambios para aplicar")
    if "name" in updates and updates["name"] is not None and not updates["name"].strip():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="name must not be empty")

    profiles_table.update(updates, doc_ids=[record.doc_id])
    updated = _get_profile_document(user_id)
    assert updated is not None
    return _profile_response(updated)
