import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from services.api.routes.auth import LoginRequest, _authenticate


def test_login_authenticates_active_user_with_correct_password(registered_user):
    user = _authenticate("patient@example.com", "original-password")

    assert user["id"] == registered_user.id


def test_login_normalizes_email_without_changing_password(registered_user):
    user = _authenticate("  PATIENT@EXAMPLE.COM  ", "original-password")

    assert user["id"] == registered_user.id
    with pytest.raises(HTTPException) as error:
        _authenticate("patient@example.com", " original-password ")
    assert error.value.status_code == 401


@pytest.mark.parametrize("email,password", [
    ("missing@example.com", "original-password"),
    ("patient@example.com", "wrong-password"),
])
def test_login_rejects_invalid_credentials_without_revealing_reason(registered_user, email, password):
    with pytest.raises(HTTPException) as error:
        _authenticate(email, password)

    assert error.value.status_code == 401
    assert error.value.detail == "Incorrect email or password"


def test_login_rejects_inactive_user(registered_user, tables):
    tables["users"].update({"is_active": False}, doc_ids=[registered_user.id])

    with pytest.raises(HTTPException) as error:
        _authenticate("patient@example.com", "original-password")
    assert error.value.status_code == 401


def test_login_rejects_empty_password():
    with pytest.raises(ValidationError):
        LoginRequest(email="patient@example.com", password="")