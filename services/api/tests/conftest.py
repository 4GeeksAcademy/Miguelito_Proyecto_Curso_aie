import os
from unittest.mock import patch

import pytest
from tinydb import TinyDB
from tinydb.storages import MemoryStorage

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-not-for-production")

with patch("tinydb.TinyDB", side_effect=lambda *args, **kwargs: TinyDB(storage=MemoryStorage)):
    from services.api import auth_dependencies, password_reset_service, profile_service, user_service


@pytest.fixture
def tables(monkeypatch):
    database = TinyDB(storage=MemoryStorage)
    users = database.table("users")
    profiles = database.table("profiles")
    reset_tokens = database.table("password_reset_tokens")
    monkeypatch.setattr(user_service, "users_table", users)
    monkeypatch.setattr(user_service, "profiles_table", profiles)
    monkeypatch.setattr(auth_dependencies, "users_table", users)
    monkeypatch.setattr(profile_service, "profiles_table", profiles)
    monkeypatch.setattr(password_reset_service, "password_reset_tokens_table", reset_tokens)
    yield {"users": users, "profiles": profiles, "reset_tokens": reset_tokens}
    database.close()


@pytest.fixture
def registered_user(tables):
    return user_service.create_user({"email": "patient@example.com", "password": "original-password"})