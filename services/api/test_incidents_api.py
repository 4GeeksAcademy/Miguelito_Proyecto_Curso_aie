"""Focused HTTP contract tests for the centralized incident manager."""

from __future__ import annotations

import os

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-not-for-production")

import pytest
from fastapi.testclient import TestClient
from tinydb import TinyDB
from tinydb.storages import MemoryStorage

from services.api import auth_dependencies, main
from services.api.routes import incidents as incidents_routes
from services.api.security import create_access_token


VALID_PAYLOAD = {
    "title": "Demora en atención",
    "description": "La cita comenzó tarde.",
    "category": "queja_atencion",
    "origin": "customer",
    "branch": "US-TX-01",
}


class MemoryIncidentTable:
    """TinyDB in-memory table fixture, isolated from the developer's local data."""

    def __init__(self) -> None:
        self.db = TinyDB(storage=MemoryStorage)
        self.table = self.db.table("incidents")

    def __getattr__(self, name: str):
        return getattr(self.table, name)

    def __iter__(self):
        return iter(self.table)

    def close(self) -> None:
        self.db.close()


@pytest.fixture
def test_client(monkeypatch):
    table = MemoryIncidentTable()
    monkeypatch.setattr(incidents_routes, "incidents_table", table)
    users = table.db.table("users")
    user_id = users.insert({"is_active": True, "role": "admin"})
    monkeypatch.setattr(auth_dependencies, "users_table", users)
    token = create_access_token({"sub": str(user_id)})
    client = TestClient(main.app, raise_server_exceptions=False)
    client.headers.update({"Authorization": f"Bearer {token}"})
    yield client
    table.close()


def test_create_list_detail_and_filters(test_client: TestClient) -> None:
    created = test_client.post("/api/incidents", json=VALID_PAYLOAD)
    assert created.status_code == 201
    incident = created.json()
    assert incident["status"] == "open"
    assert incident["branch"] == "US-TX-01"
    assert incident["created_at"] == incident["updated_at"]
    assert incident["external_id"] is None

    assert test_client.get("/api/incidents").json() == [incident]
    assert test_client.get("/api/incidents", params={"status": "open"}).json() == [incident]
    assert test_client.get("/api/incidents", params={"category": "fallo_operativo"}).json() == []
    assert test_client.get(f"/api/incidents/{incident['id']}").json() == incident


def test_validation_and_not_found_responses(test_client: TestClient) -> None:
    invalid = {**VALID_PAYLOAD, "category": "not-a-category"}
    response = test_client.post("/api/incidents", json=invalid)
    assert response.status_code == 400
    errors = response.json()["detail"]["errors"]
    assert errors[0]["field"] == "category"
    assert isinstance(errors[0]["message"], str)
    assert "not-a-category" not in response.text

    missing = test_client.get("/api/incidents/00000000-0000-0000-0000-000000000001")
    assert missing.status_code == 404
    assert "no se encontró" in missing.json()["detail"].lower()


def test_status_transitions_and_terminal_states(test_client: TestClient) -> None:
    created = test_client.post("/api/incidents", json=VALID_PAYLOAD).json()
    incident_url = f"/api/incidents/{created['id']}"

    in_progress = test_client.patch(f"{incident_url}/status", json={"status": "in_progress"})
    assert in_progress.status_code == 200
    assert in_progress.json()["status"] == "in_progress"

    resolved = test_client.patch(f"{incident_url}/status", json={"status": "resolved"})
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"

    terminal = test_client.patch(f"{incident_url}/status", json={"status": "discarded"})
    assert terminal.status_code == 400
    assert "estado final" in terminal.json()["detail"]


def test_invalid_transition_and_status_payload(test_client: TestClient) -> None:
    created = test_client.post("/api/incidents", json=VALID_PAYLOAD).json()
    incident_url = f"/api/incidents/{created['id']}"
    transition = test_client.patch(f"{incident_url}/status", json={"status": "resolved"})
    assert transition.status_code == 400
    assert "transición no permitida" in transition.json()["detail"].lower()

    invalid_status = test_client.patch(f"{incident_url}/status", json={"status": "unknown"})
    assert invalid_status.status_code == 400
    assert invalid_status.json()["detail"]["errors"][0]["field"] == "status"


def test_summary_for_empty_and_populated_tables(test_client: TestClient) -> None:
    empty = test_client.get("/api/incidents/summary").json()
    assert empty == {
        "total": 0,
        "by_status": {},
        "by_category": {},
        "by_origin": {},
        "by_branch": {},
    }

    test_client.post("/api/incidents", json=VALID_PAYLOAD)
    summary = test_client.get("/api/incidents/summary").json()
    assert summary["total"] == 1
    assert summary["by_status"] == {"open": 1}
    assert summary["by_category"] == {"queja_atencion": 1}
    assert summary["by_origin"] == {"customer": 1}
    assert summary["by_branch"] == {"US-TX-01": 1}


def test_exact_collection_route_requires_bearer_auth() -> None:
    response = TestClient(main.app, raise_server_exceptions=False).post(
        "/api/incidents", json=VALID_PAYLOAD
    )
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_unexpected_storage_error_returns_generic_500(test_client: TestClient, monkeypatch) -> None:
    def fail_insert(_payload):
        raise RuntimeError("internal database details must not be exposed")

    monkeypatch.setattr(incidents_routes.incidents_table, "insert", fail_insert)
    response = test_client.post("/api/incidents", json=VALID_PAYLOAD)
    assert response.status_code == 500
    assert response.json() == {"detail": "Error interno del servidor."}
    assert "internal database details" not in response.text
