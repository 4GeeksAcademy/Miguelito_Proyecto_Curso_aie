from datetime import datetime

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from services.api import password_reset_service
from services.api.routes import auth
from services.api.security import verify_password
from services.api.user_service import get_user_by_email


def test_forgot_password_sends_single_use_token_without_exposing_account(registered_user, monkeypatch):
    sent = []
    monkeypatch.setattr(auth, "send_password_reset_email", lambda email, token: sent.append((email, token)))

    result = auth.forgot_password(auth.ForgotPasswordRequest(email="patient@example.com"))
    unknown = auth.forgot_password(auth.ForgotPasswordRequest(email="missing@example.com"))

    assert result == unknown
    assert len(sent) == 1
    assert sent[0][0] == "patient@example.com"
    assert password_reset_service.consume_password_reset_token(sent[0][1]) == registered_user.id


def test_forgot_password_does_not_send_email_for_inactive_user(registered_user, tables, monkeypatch):
    sent = []
    monkeypatch.setattr(auth, "send_password_reset_email", lambda *args: sent.append(args))
    tables["users"].update({"is_active": False}, doc_ids=[registered_user.id])

    result = auth.forgot_password(auth.ForgotPasswordRequest(email="patient@example.com"))
    assert result == auth.forgot_password(auth.ForgotPasswordRequest(email="missing@example.com"))
    assert not sent
    assert len(tables["reset_tokens"]) == 0


def test_forgot_password_invalidates_token_when_delivery_fails(registered_user, tables, monkeypatch):
    def fail_delivery(email, token):
        raise RuntimeError("delivery failed")

    monkeypatch.setattr(auth, "send_password_reset_email", fail_delivery)
    result = auth.forgot_password(auth.ForgotPasswordRequest(email="patient@example.com"))

    assert result == auth.forgot_password(auth.ForgotPasswordRequest(email="missing@example.com"))
    assert tables["reset_tokens"].all()[0]["used_at"] is not None


def test_reset_token_is_stored_as_digest_and_consumed_once(registered_user, tables):
    token = password_reset_service.create_password_reset_token(registered_user.id)
    record = tables["reset_tokens"].all()[0]

    assert token not in str(record)
    assert password_reset_service.consume_password_reset_token(token) == registered_user.id
    assert password_reset_service.consume_password_reset_token(token) is None


def test_new_reset_token_invalidates_previous_token(registered_user):
    previous = password_reset_service.create_password_reset_token(registered_user.id)
    current = password_reset_service.create_password_reset_token(registered_user.id)

    assert password_reset_service.consume_password_reset_token(previous) is None
    assert password_reset_service.consume_password_reset_token(current) == registered_user.id


def test_reset_token_is_rejected_at_persisted_expiration(registered_user, tables, monkeypatch):
    token = password_reset_service.create_password_reset_token(registered_user.id)
    expires_at = datetime.fromisoformat(tables["reset_tokens"].all()[0]["expires_at"])
    monkeypatch.setattr(password_reset_service, "_utc_now", lambda: expires_at)

    assert password_reset_service.consume_password_reset_token(token) is None


def test_reset_password_changes_hash_and_rejects_token_reuse(registered_user):
    token = password_reset_service.create_password_reset_token(registered_user.id)
    payload = auth.ResetPasswordRequest(token=token, new_password="replacement-password")

    auth.reset_password(payload)
    user = get_user_by_email("patient@example.com")
    assert verify_password("replacement-password", user["hashed_password"])
    assert not verify_password("original-password", user["hashed_password"])
    with pytest.raises(HTTPException) as error:
        auth.reset_password(payload)
    assert error.value.status_code == 400


@pytest.mark.parametrize("token", ["invalid-token", "a.b.c"])
def test_reset_password_rejects_invalid_token_without_changing_password(registered_user, token):
    with pytest.raises(HTTPException) as error:
        auth.reset_password(auth.ResetPasswordRequest(token=token, new_password="new-password"))

    assert error.value.status_code == 400
    assert verify_password("original-password", get_user_by_email("patient@example.com")["hashed_password"])


def test_reset_password_rejects_empty_new_password():
    with pytest.raises(ValidationError):
        auth.ResetPasswordRequest(token="some-token", new_password="")


def test_change_password_updates_hash_and_invalidates_reset_link(registered_user):
    token = password_reset_service.create_password_reset_token(registered_user.id)
    current_user = get_user_by_email("patient@example.com")

    auth.change_password(auth.ChangePasswordRequest(current_password="original-password", new_password="replacement-password"), current_user)

    assert verify_password("replacement-password", get_user_by_email("patient@example.com")["hashed_password"])
    assert password_reset_service.consume_password_reset_token(token) is None


def test_change_password_accepts_same_password_as_current_policy(registered_user):
    current_user = get_user_by_email("patient@example.com")

    auth.change_password(auth.ChangePasswordRequest(current_password="original-password", new_password="original-password"), current_user)

    assert verify_password("original-password", get_user_by_email("patient@example.com")["hashed_password"])


def test_change_password_rejects_wrong_current_password_without_invalidating_link(registered_user):
    token = password_reset_service.create_password_reset_token(registered_user.id)
    current_user = get_user_by_email("patient@example.com")

    with pytest.raises(HTTPException) as error:
        auth.change_password(auth.ChangePasswordRequest(current_password="wrong", new_password="replacement-password"), current_user)
    assert error.value.status_code == 400
    assert verify_password("original-password", get_user_by_email("patient@example.com")["hashed_password"])
    assert password_reset_service.consume_password_reset_token(token) == registered_user.id