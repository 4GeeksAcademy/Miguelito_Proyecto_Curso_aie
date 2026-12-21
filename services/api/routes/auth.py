"""Authentication endpoints for bearer-token login and current-user profile."""

import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationError

try:  # Package imports from repository root.
    from ..auth_dependencies import get_current_user
    from ..auth_schemas import ProfileResponse, UserRole
    from ..profile_service import get_profile_by_user_id
    from ..security import create_access_token, verify_password
    from ..password_reset_service import (
        consume_password_reset_token,
        create_password_reset_token,
        invalidate_password_reset_token,
        invalidate_password_reset_tokens,
    )
    from ..mailer import send_password_reset_email
    from ..user_service import get_user_by_email, update_user_password
except ImportError:  # Direct `uvicorn main:app` from services/api.
    from auth_dependencies import get_current_user
    from auth_schemas import ProfileResponse, UserRole
    from profile_service import get_profile_by_user_id
    from security import create_access_token, verify_password
    from password_reset_service import (
        consume_password_reset_token,
        create_password_reset_token,
        invalidate_password_reset_token,
        invalidate_password_reset_tokens,
    )
    from mailer import send_password_reset_email
    from user_service import get_user_by_email, update_user_password

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)


class LoginRequest(BaseModel):
    """JSON credentials accepted in addition to OAuth2 form credentials."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1)


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1)
    new_password: str = Field(min_length=1)


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=1)


class AuthenticatedUserResponse(BaseModel):
    email: EmailStr
    role: UserRole
    profile: ProfileResponse | None


def _authenticate(email: str, password: str) -> dict[str, Any]:
    user = get_user_by_email(email)
    if (
        user is None
        or user.get("is_active") is not True
        or not verify_password(password, user.get("hashed_password", ""))
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.post("/login")
async def login(request: Request) -> dict[str, str]:
    """Accept application/json or the standard OAuth2 username/password form."""
    content_type = request.headers.get("content-type", "").split(";", maxsplit=1)[0].strip()
    try:
        if content_type == "application/json":
            credentials = LoginRequest.model_validate(await request.json())
            email = str(credentials.email)
            password = credentials.password
        elif content_type in {"application/x-www-form-urlencoded", "multipart/form-data"}:
            form_data = await request.form()
            credentials = LoginRequest.model_validate(
                {"email": form_data.get("username"), "password": form_data.get("password")}
            )
            email = str(credentials.email)
            password = credentials.password
        else:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Use JSON or OAuth2 form credentials",
            )
    except HTTPException:
        raise
    except (json.JSONDecodeError, UnicodeDecodeError, ValidationError) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid login credentials payload",
        ) from error

    user = _authenticate(email, password)
    token = create_access_token({"sub": str(user["id"])})
    return {"access_token": token, "token_type": "bearer"}


@router.post("/forgot-password", status_code=status.HTTP_200_OK)
def forgot_password(payload: ForgotPasswordRequest) -> dict[str, str]:
    """Send a one-time reset link when the account exists without revealing it."""
    user = get_user_by_email(str(payload.email))
    if user is not None and user.get("is_active") is True:
        reset_token = create_password_reset_token(int(user["id"]))
        try:
            send_password_reset_email(user["email"], reset_token)
        except RuntimeError:
            # Do not leave a live token when delivery cannot be confirmed.
            invalidate_password_reset_token(reset_token)
            logger.warning("Password reset email delivery failed")
            # Deliberately preserve the same response for existent and absent accounts.
    return {"message": "Si la cuenta existe, recibirás un enlace para restablecer la contraseña."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest) -> dict[str, str]:
    """Set a new password using a valid, unexpired, single-use token."""
    user_id = consume_password_reset_token(payload.token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El token de restablecimiento no es válido, ha caducado o ya se utilizó",
        )
    if not update_user_password(user_id, payload.new_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El token de restablecimiento no es válido, ha caducado o ya se utilizó",
        )
    invalidate_password_reset_tokens(user_id)
    return {"message": "La contraseña se ha actualizado correctamente."}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    """Change the authenticated user's password after verifying the current one."""
    if not verify_password(payload.current_password, current_user.get("hashed_password", "")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña actual es incorrecta",
        )
    user_id = int(current_user.get("id", 0))
    if not update_user_password(user_id, payload.new_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado")
    invalidate_password_reset_tokens(user_id)
    return {"message": "La contraseña se ha actualizado correctamente."}


@router.get("/me", response_model=AuthenticatedUserResponse)
def auth_me(current_user: dict[str, Any] = Depends(get_current_user)) -> AuthenticatedUserResponse:
    user_id = int(current_user.get("id", current_user.doc_id if hasattr(current_user, "doc_id") else 0))
    profile = get_profile_by_user_id(user_id)
    return AuthenticatedUserResponse(
        email=current_user["email"],
        role=current_user["role"],
        profile=profile,
    )
