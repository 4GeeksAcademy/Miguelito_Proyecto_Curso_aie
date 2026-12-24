import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from services.api.auth_schemas import UserCreate
from services.api.security import verify_password
from services.api.user_service import create_user


def test_registration_creates_active_user_with_hashed_password_and_profile(tables):
    user = create_user(UserCreate(email="Patient@example.com", password="secret-password", name="Ana"))

    stored = tables["users"].get(doc_id=user.id)
    profile = tables["profiles"].get(lambda item: item["user_id"] == user.id)
    assert user.email == "patient@example.com"
    assert user.is_active is True
    assert user.role == "user"
    assert "hashed_password" not in user.model_dump()
    assert stored["hashed_password"] != "secret-password"
    assert verify_password("secret-password", stored["hashed_password"])
    assert profile["name"] == "Ana"


def test_registration_rejects_duplicate_email_ignoring_case_and_spaces(registered_user, tables):
    with pytest.raises(HTTPException) as error:
        create_user({"email": "  PATIENT@example.com  ", "password": "another-password"})

    assert error.value.status_code == 409
    assert len(tables["users"]) == 1
    assert len(tables["profiles"]) == 1


@pytest.mark.parametrize("password,name", [("", "Ana"), ("password", "   ")])
def test_registration_rejects_empty_password_or_blank_name(password, name):
    with pytest.raises(ValidationError):
        UserCreate(email="patient@example.com", password=password, name=name)


def test_registration_does_not_grant_requested_admin_role(tables):
    user = create_user(UserCreate(email="patient@example.com", password="password", role="admin"))

    assert user.role == "user"


def test_registration_rolls_back_user_when_profile_creation_fails(tables, monkeypatch):
    def fail_insert(record):
        raise RuntimeError("profile unavailable")

    monkeypatch.setattr(tables["profiles"], "insert", fail_insert)
    with pytest.raises(RuntimeError, match="profile unavailable"):
        create_user({"email": "patient@example.com", "password": "password"})

    assert len(tables["users"]) == 0
    assert len(tables["profiles"]) == 0