"""FastAPI dependencies for stateless bearer-token authentication."""

from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

try:  # Package imports from repository root.
    from .database import users_table
    from .security import decode_access_token
except ImportError:  # Direct imports when running from services/api.
    from database import users_table
    from security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

_AUTH_ERROR = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(token: str | None = Depends(oauth2_scheme)) -> dict[str, Any]:
    """Decode the bearer token and return its active TinyDB user document."""
    if not token:
        raise _AUTH_ERROR

    payload = decode_access_token(token)
    subject = payload.get("sub") if payload is not None else None
    if subject is None:
        raise _AUTH_ERROR

    try:
        user_id = int(subject)
    except (TypeError, ValueError):
        raise _AUTH_ERROR from None

    user = users_table.get(doc_id=user_id)
    if user is None or user.get("is_active") is not True:
        raise _AUTH_ERROR

    result = dict(user)
    result["id"] = int(user.doc_id)
    return result
