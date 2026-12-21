import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from services.api.auth_schemas import ProfileUpdate
from services.api.routes.auth import auth_me
from services.api.routes.profiles import profile_me, profile_me_update
from services.api.user_service import get_user_by_email


def test_auth_me_returns_identity_and_linked_profile_without_password(registered_user):
    current_user = get_user_by_email("patient@example.com")
    result = auth_me(current_user)

    assert result.email == "patient@example.com"
    assert result.role == "user"
    assert result.profile.user_id == registered_user.id
    assert "hashed_password" not in result.model_dump()


def test_auth_me_returns_null_profile_when_profile_missing(registered_user, tables):
    tables["profiles"].truncate()

    result = auth_me(get_user_by_email("patient@example.com"))
    assert result.profile is None


def test_profile_me_returns_own_profile(registered_user):
    profile = profile_me(get_user_by_email("patient@example.com"))

    assert profile.user_id == registered_user.id
    assert profile.name is None


def test_profile_me_rejects_missing_profile(registered_user, tables):
    tables["profiles"].truncate()

    with pytest.raises(HTTPException) as error:
        profile_me(get_user_by_email("patient@example.com"))
    assert error.value.status_code == 404


def test_profile_update_changes_only_requested_fields(registered_user):
    current_user = get_user_by_email("patient@example.com")
    updated = profile_me_update(ProfileUpdate(name="Ana", phone="123"), current_user)
    cleared = profile_me_update(ProfileUpdate(phone=None), current_user)

    assert updated.name == "Ana"
    assert cleared.name == "Ana"
    assert cleared.phone is None


def test_profile_update_rejects_no_changes_or_missing_profile(registered_user, tables):
    current_user = get_user_by_email("patient@example.com")
    with pytest.raises(HTTPException) as error:
        profile_me_update(ProfileUpdate(), current_user)
    assert error.value.status_code == 400

    tables["profiles"].truncate()
    with pytest.raises(HTTPException) as error:
        profile_me_update(ProfileUpdate(name="Ana"), current_user)
    assert error.value.status_code == 404


def test_profile_update_rejects_whitespace_name():
    with pytest.raises(ValidationError):
        ProfileUpdate(name="   ")