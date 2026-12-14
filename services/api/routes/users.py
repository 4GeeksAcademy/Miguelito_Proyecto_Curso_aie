"""User registration and account-management endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

try:  # Package imports from repository root.
    from ..auth_dependencies import get_current_user
    from ..auth_schemas import UserCreate, UserResponse, UserRole, UserUpdate
    from ..user_service import (
        create_user,
        delete_user,
        get_user_by_id,
        list_users,
        update_user,
    )
except ImportError:  # Direct `uvicorn main:app` from services/api.
    from auth_dependencies import get_current_user
    from auth_schemas import UserCreate, UserResponse, UserRole, UserUpdate
    from user_service import create_user, delete_user, get_user_by_id, list_users, update_user

router = APIRouter(prefix="/users", tags=["users"])


def _role(current_user: dict[str, Any]) -> str:
    role = current_user.get("role")
    return role.value if isinstance(role, UserRole) else str(role)


def _user_id(current_user: dict[str, Any]) -> int:
    return int(current_user.get("id", current_user.doc_id if hasattr(current_user, "doc_id") else 0))


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(user_data: UserCreate) -> UserResponse:
    """Register a user and their initial optional profile."""
    return create_user(user_data)


@router.get("", response_model=list[UserResponse])
def users_list(current_user: dict[str, Any] = Depends(get_current_user)) -> list[UserResponse]:
    return list_users()


@router.get("/{user_id}", response_model=UserResponse)
def user_detail(
    user_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> UserResponse:
    if _role(current_user) != UserRole.ADMIN.value and _user_id(current_user) != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No puede consultar otro usuario")
    user = get_user_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    return user


@router.put("/{user_id}", response_model=UserResponse)
def user_update(
    user_id: int,
    data: UserUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> UserResponse:
    is_admin = _role(current_user) == UserRole.ADMIN.value
    if not is_admin and _user_id(current_user) != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No puede modificar otro usuario")
    if not is_admin and data.role is not None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo un admin puede cambiar el rol")
    return update_user(user_id, data, current_user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def user_delete(
    user_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> None:
    if _role(current_user) != UserRole.ADMIN.value and _user_id(current_user) != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No puede eliminar otro usuario")
    if not delete_user(user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
