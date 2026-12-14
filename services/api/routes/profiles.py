"""Self-service profile endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

try:  # Package imports from repository root.
    from ..auth_dependencies import get_current_user
    from ..auth_schemas import ProfileResponse, ProfileUpdate
    from ..profile_service import get_profile_by_user_id, update_profile
except ImportError:  # Direct `uvicorn main:app` from services/api.
    from auth_dependencies import get_current_user
    from auth_schemas import ProfileResponse, ProfileUpdate
    from profile_service import get_profile_by_user_id, update_profile

router = APIRouter(prefix="/profiles", tags=["profiles"])


def _user_id(current_user: dict[str, Any]) -> int:
    return int(current_user.get("id", current_user.doc_id if hasattr(current_user, "doc_id") else 0))


@router.get("/me", response_model=ProfileResponse)
def profile_me(current_user: dict[str, Any] = Depends(get_current_user)) -> ProfileResponse:
    profile = get_profile_by_user_id(_user_id(current_user))
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Perfil no encontrado")
    return profile


@router.put("/me", response_model=ProfileResponse)
def profile_me_update(
    data: ProfileUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ProfileResponse:
    return update_profile(_user_id(current_user), data)
