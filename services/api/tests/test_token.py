from datetime import timedelta

import pytest
from fastapi import HTTPException

from services.api.auth_dependencies import get_current_user
from services.api.password_reset_service import create_password_reset_token
from services.api.security import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hash_verifies_only_matching_password():
    hashed = hash_password("correct-password")

    assert hashed != "correct-password"
    assert verify_password("correct-password", hashed)
    assert not verify_password("wrong-password", hashed)


def test_access_token_authenticates_active_user_without_mutating_claims(registered_user):
    claims = {"sub": str(registered_user.id)}
    token = create_access_token(claims, timedelta(minutes=5))

    assert claims == {"sub": str(registered_user.id)}
    assert decode_access_token(token)["sub"] == str(registered_user.id)
    assert get_current_user(token)["id"] == registered_user.id


def test_access_token_expired_just_before_now_is_rejected(registered_user):
    token = create_access_token({"sub": str(registered_user.id)}, timedelta(seconds=-1))

    assert decode_access_token(token) is None
    with pytest.raises(HTTPException) as error:
        get_current_user(token)
    assert error.value.status_code == 401


@pytest.mark.parametrize("token", [None, "", "not-a-jwt"])
def test_current_user_rejects_missing_or_malformed_token(tables, token):
    with pytest.raises(HTTPException) as error:
        get_current_user(token)
    assert error.value.status_code == 401


@pytest.mark.parametrize("subject", [None, "not-a-number", "999"])
def test_current_user_rejects_missing_invalid_or_unknown_subject(tables, subject):
    claims = {} if subject is None else {"sub": subject}
    token = create_access_token(claims)

    with pytest.raises(HTTPException) as error:
        get_current_user(token)
    assert error.value.status_code == 401


def test_current_user_rejects_inactive_account(registered_user, tables):
    token = create_access_token({"sub": str(registered_user.id)})
    tables["users"].update({"is_active": False}, doc_ids=[registered_user.id])

    with pytest.raises(HTTPException) as error:
        get_current_user(token)
    assert error.value.status_code == 401


def test_current_user_rejects_password_reset_token(registered_user):
    token = create_password_reset_token(registered_user.id)

    with pytest.raises(HTTPException) as error:
        get_current_user(token)
    assert error.value.status_code == 401