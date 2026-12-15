"""Persist one-time password reset tokens in TinyDB."""

import hashlib
import secrets
from threading import RLock
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

try:  # Package import from repository root.
    from .config import (
        ALGORITHM,
        PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
        SECRET_KEY,
    )
    from .database import password_reset_tokens_table
except ImportError:  # Direct imports when running from services/api.
    from config import ALGORITHM, PASSWORD_RESET_TOKEN_EXPIRE_MINUTES, SECRET_KEY
    from database import password_reset_tokens_table

_token_lock = RLock()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_password_reset_token(user_id: int) -> str:
    """Create a signed one-time JWT, persisting only its SHA-256 digest."""
    now = _utc_now()
    # Any newly issued link supersedes earlier outstanding links for this account.
    password_reset_tokens_table.update(
        {"used_at": now.isoformat()},
        lambda record: record.get("user_id") == user_id and record.get("used_at") is None,
    )
    now = _utc_now()
    expires_at = now + timedelta(minutes=PASSWORD_RESET_TOKEN_EXPIRE_MINUTES)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "jti": secrets.token_urlsafe(32),
            "purpose": "password_reset",
            "iat": now,
            "exp": expires_at,
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    password_reset_tokens_table.insert(
        {
            "user_id": user_id,
            "token_hash": _digest(token),
            "created_at": now.isoformat(),
            "expires_at": expires_at.isoformat(),
            "used_at": None,
        }
    )
    return token


def consume_password_reset_token(token: str) -> int | None:
    """Validate an unexpired token and mark it used before returning its user ID."""
    try:
        claims = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None
    if claims.get("purpose") != "password_reset" or not claims.get("jti"):
        return None
    try:
        claimed_user_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError):
        return None

    # Prevent two concurrent requests in this API process from consuming the
    # same token. TinyDB is a local JSON store; a multi-worker deployment should
    # move this operation to a transactional database.
    with _token_lock:
        record = password_reset_tokens_table.get(
            lambda item: item.get("token_hash") == _digest(token)
        )
        if record is None or record.get("used_at") is not None:
            return None

        try:
            expires_at = datetime.fromisoformat(record["expires_at"])
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            user_id = int(record["user_id"])
        except (KeyError, TypeError, ValueError):
            return None

        if user_id != claimed_user_id or expires_at <= _utc_now():
            return None

        password_reset_tokens_table.update(
            {"used_at": _utc_now().isoformat()}, doc_ids=[record.doc_id]
        )
        return user_id


def invalidate_password_reset_tokens(user_id: int) -> None:
    """Invalidate all outstanding reset links for a user."""
    password_reset_tokens_table.update(
        {"used_at": _utc_now().isoformat()},
        lambda record: record.get("user_id") == user_id and record.get("used_at") is None,
    )


def invalidate_password_reset_token(token: str) -> None:
    """Invalidate a specific token, for example when transactional email fails."""
    password_reset_tokens_table.update(
        {"used_at": _utc_now().isoformat()},
        lambda record: record.get("token_hash") == _digest(token)
        and record.get("used_at") is None,
    )