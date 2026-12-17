"""TinyDB persistence and business rules for user accounts."""

import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from tinydb.table import Document

try:  # Package import from repository root.
    from .auth_schemas import (
        ProfileCreate,
        ProfileResponse,
        UserCreate,
        UserResponse,
        UserRole,
        UserUpdate,
    )
    from .database import profiles_table, users_table
    from .security import hash_password
except ImportError:  # Direct imports when running from services/api.
    from auth_schemas import (
        ProfileCreate,
        ProfileResponse,
        UserCreate,
        UserResponse,
        UserRole,
        UserUpdate,
    )
    from database import profiles_table, users_table
    from security import hash_password

_USER_PUBLIC_FIELDS = ("id", "email", "is_active", "role", "created_at")
_PROFILE_PUBLIC_FIELDS = ("id", "user_id", "name", "phone", "address")
logger = logging.getLogger(__name__)


def _as_mapping(data: Any) -> dict[str, Any]:
    """Convert a Pydantic model or mapping into a plain dictionary."""
    if hasattr(data, "model_dump"):
        return data.model_dump(mode="json", exclude_unset=True)
    if isinstance(data, dict):
        return dict(data)
    raise TypeError("data must be a mapping or Pydantic model")


def _user_response(record: dict[str, Any]) -> UserResponse:
    """Build a public response using an explicit password-free allowlist."""
    payload = {field: record[field] for field in _USER_PUBLIC_FIELDS if field in record}
    return UserResponse.model_validate(payload)


def _profile_response(record: dict[str, Any]) -> ProfileResponse:
    payload = {
        field: record[field]
        for field in _PROFILE_PUBLIC_FIELDS
        if field in record
    }
    return ProfileResponse.model_validate(payload)


def _get_user_document_by_id(user_id: int) -> Document | None:
    return users_table.get(doc_id=user_id)


def _get_profile_document_by_user_id(user_id: int) -> Document | None:
    return profiles_table.get(lambda profile: profile.get("user_id") == user_id)


def _normalize_email(email: str) -> str:
    return email.strip().casefold()


def create_user(data: UserCreate | dict[str, Any]) -> UserResponse:
    """Persist a user and its linked profile, rolling back the user on failure."""
    payload = _as_mapping(data)
    email = _normalize_email(str(payload["email"]))
    if get_user_by_email(email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario con ese correo electrónico",
        )

    password = payload.get("password")
    if not isinstance(password, str) or not password:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Contraseña requerida")

    # Registration never grants elevated privileges. Administrators can assign
    # roles later through update_user after authorization is checked.
    user_record = {
        "email": email,
        "hashed_password": hash_password(password),
        "is_active": True,
        "role": UserRole.USER.value,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    user_id: int | None = None
    try:
        user_id = users_table.insert(user_record)
        user_record["id"] = user_id
        users_table.update({"id": user_id}, doc_ids=[user_id])

        profile_input = ProfileCreate(
            user_id=user_id,
            name=payload.get("name"),
            phone=payload.get("phone"),
            address=payload.get("address"),
        )
        profile_record = {
            "user_id": profile_input.user_id,
            "name": profile_input.name,
            "phone": profile_input.phone,
            "address": profile_input.address,
        }
        profile_id = profiles_table.insert(profile_record)
        profiles_table.update({"id": profile_id}, doc_ids=[profile_id])
    except Exception:
        # TinyDB does not offer transactions; independently compensate both tables.
        if user_id is not None:
            try:
                profiles_table.remove(lambda profile: profile.get("user_id") == user_id)
            except Exception:
                logger.error("Could not remove a partial profile during registration rollback")
            try:
                users_table.remove(doc_ids=[user_id])
            except Exception:
                logger.error("Could not remove a partial user during registration rollback")
        raise

    return _user_response(user_record)


def get_user_by_id(user_id: int) -> UserResponse | None:
    """Return the public user representation, if present."""
    record = _get_user_document_by_id(user_id)
    return _user_response(record) if record is not None else None


def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Return the internal account record for authentication/service use.

    This includes the password hash and must never be returned directly by an API
    route; public responses are constructed through ``UserResponse`` instead.
    """
    normalized_email = _normalize_email(email)
    record = users_table.get(lambda user: _normalize_email(user.get("email", "")) == normalized_email)
    return dict(record) if record is not None else None


def update_user_password(user_id: int, new_password: str) -> bool:
    """Hash and persist a new password; return False if the account is absent."""
    if _get_user_document_by_id(user_id) is None:
        return False
    users_table.update({"hashed_password": hash_password(new_password)}, doc_ids=[user_id])
    return True


def list_users() -> list[UserResponse]:
    """List all users without including password hashes."""
    return [_user_response(dict(record)) for record in users_table]


def update_user(
    user_id: int,
    data: UserUpdate | dict[str, Any],
    current_user: Any,
) -> UserResponse:
    """Update email and/or role; only an administrator may make changes."""
    current_role = getattr(current_user, "role", None)
    if isinstance(current_user, dict):
        current_role = current_user.get("role")
    if isinstance(current_role, UserRole):
        current_role = current_role.value
    is_admin = current_role == UserRole.ADMIN.value
    current_user_id = getattr(current_user, "id", None)
    if isinstance(current_user, dict):
        current_user_id = current_user.get("id")
    if not is_admin and current_user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No puede modificar otro usuario")

    record = _get_user_document_by_id(user_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")

    updates = _as_mapping(data)
    updates = {key: value for key, value in updates.items() if value is not None}
    if not is_admin and "role" in updates:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo un admin puede cambiar el rol")
    unsupported = set(updates) - {"email", "role"}
    if unsupported:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Campos de usuario no permitidos")
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No hay cambios para aplicar")

    if "email" in updates:
        normalized_email = _normalize_email(str(updates["email"]))
        existing = get_user_by_email(normalized_email)
        if existing is not None and existing.get("id") != user_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un usuario con ese correo electrónico",
            )
        updates["email"] = normalized_email
    if "role" in updates:
        role = updates["role"]
        updates["role"] = (role.value if isinstance(role, UserRole) else UserRole(role).value)

    users_table.update(updates, doc_ids=[user_id])
    updated_record = _get_user_document_by_id(user_id)
    assert updated_record is not None
    return _user_response(updated_record)


def delete_user(user_id: int) -> bool:
    """Delete a user and any linked profile; return False when absent."""
    if _get_user_document_by_id(user_id) is None:
        return False
    users_table.remove(doc_ids=[user_id])
    profile = _get_profile_document_by_user_id(user_id)
    if profile is not None:
        profiles_table.remove(doc_ids=[profile.doc_id])
    return True
