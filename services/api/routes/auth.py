"""Authentication endpoints for bearer-token login and current-user profile."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field

try:  # Package imports from repository root.
    from ..auth_dependencies import get_current_user
    from ..auth_schemas import ProfileResponse, UserRole
    from ..profile_service import get_profile_by_user_id
    from ..security import create_access_token, verify_password
    from ..user_service import get_user_by_email
except ImportError:  # Direct `uvicorn main:app` from services/api.
    from auth_dependencies import get_current_user
    from auth_schemas import ProfileResponse, UserRole
    from profile_service import get_profile_by_user_id
    from security import create_access_token, verify_password
    from user_service import get_user_by_email

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    """JSON credentials accepted in addition to OAuth2 form credentials."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1)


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
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid login credentials payload",
        ) from error

    user = _authenticate(email, password)
    token = create_access_token({"sub": str(user["id"])})
    return {"access_token": token, "token_type": "bearer"}


@router.get("/me", response_model=AuthenticatedUserResponse)
def auth_me(current_user: dict[str, Any] = Depends(get_current_user)) -> AuthenticatedUserResponse:
    user_id = int(current_user.get("id", current_user.doc_id if hasattr(current_user, "doc_id") else 0))
    profile = get_profile_by_user_id(user_id)
    return AuthenticatedUserResponse(
        email=current_user["email"],
        role=current_user["role"],
        profile=profile,
    )
