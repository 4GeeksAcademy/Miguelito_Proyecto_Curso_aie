from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from tinydb import TinyDB
from tinydb.storages import MemoryStorage

from services.api.incidents import IncidentCreate, IncidentStatus, IncidentStatusUpdate
from services.api.routes import incidents


@pytest.fixture
def incident_table(monkeypatch):
    database = TinyDB(storage=MemoryStorage)
    table = database.table("incidents")
    monkeypatch.setattr(incidents, "incidents_table", table)
    yield table
    database.close()


@pytest.fixture
def incident(incident_table):
    data = IncidentCreate(title="  Demora  ", description="Atención tardía", category="queja_atencion", origin="customer", branch="US-TX-01")
    return incidents.create_incident(data, current_user={})


def test_create_incident_normalizes_title_and_sets_initial_status(incident, incident_table):
    assert incident["title"] == "Demora"
    assert incident["status"] == "open"
    assert incident["created_at"] == incident["updated_at"]
    assert len(incident_table) == 1


def test_create_incident_rejects_duplicate_external_identifier(incident_table):
    data = IncidentCreate(title="A", description="B", category="queja_atencion", origin="customer", branch="central", external_id="same")
    incidents.create_incident(data, current_user={})
    with pytest.raises(HTTPException) as error:
        incidents.create_incident(data, current_user={})
    assert error.value.status_code == 409
    assert len(incident_table) == 1


def test_create_incident_rejects_blank_title(incident_table):
    with pytest.raises(ValidationError):
        IncidentCreate(title="   ", description="B", category="queja_atencion", origin="customer", branch="central")
    assert len(incident_table) == 0


def test_list_incidents_filters_matching_records(incident):
    results = incidents.list_incidents(status_filter=IncidentStatus.OPEN, origin_filter=None, branch="US-TX-01", category="queja_atencion", current_user={})
    assert [item["id"] for item in results] == [incident["id"]]


def test_list_incidents_returns_empty_when_no_filter_matches(incident):
    results = incidents.list_incidents(status_filter=IncidentStatus.RESOLVED, origin_filter=None, branch=None, category=None, current_user={})
    assert results == []


def test_list_incidents_propagates_storage_failure(incident_table, monkeypatch):
    def fail_iteration():
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr(incident_table.__class__, "__iter__", lambda self: fail_iteration())
    with pytest.raises(RuntimeError, match="storage unavailable"):
        incidents.list_incidents(status_filter=None, origin_filter=None, branch=None, category=None, current_user={})


def test_incident_summary_counts_populated_and_empty_tables(incident, incident_table):
    assert incidents.incident_summary(current_user={})["by_status"] == {"open": 1}
    incident_table.truncate()
    assert incidents.incident_summary(current_user={})["total"] == 0


def test_incident_summary_propagates_storage_failure(incident_table, monkeypatch):
    def fail_iteration():
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr(incident_table.__class__, "__iter__", lambda self: fail_iteration())
    with pytest.raises(RuntimeError, match="storage unavailable"):
        incidents.incident_summary(current_user={})


def test_get_incident_returns_matching_record(incident):
    assert incidents.get_incident(UUID(incident["id"]), current_user={}) == incident


@pytest.mark.parametrize("incident_id", [UUID(int=0), uuid4()])
def test_get_incident_rejects_missing_identifiers(incident_table, incident_id):
    with pytest.raises(HTTPException) as error:
        incidents.get_incident(incident_id, current_user={})
    assert error.value.status_code == 404


def test_update_incident_status_accepts_allowed_transition(incident):
    result = incidents.update_incident_status(UUID(incident["id"]), IncidentStatusUpdate(status="in_progress"), current_user={})
    assert result["status"] == "in_progress"


def test_update_incident_status_rejects_invalid_and_terminal_transitions(incident):
    incident_id = UUID(incident["id"])
    with pytest.raises(HTTPException) as error:
        incidents.update_incident_status(incident_id, IncidentStatusUpdate(status="resolved"), current_user={})
    assert error.value.status_code == 400
    incidents.update_incident_status(incident_id, IncidentStatusUpdate(status="discarded"), current_user={})
    with pytest.raises(HTTPException) as error:
        incidents.update_incident_status(incident_id, IncidentStatusUpdate(status="open"), current_user={})
    assert error.value.status_code == 400


def test_update_incident_status_rejects_unknown_incident(incident_table):
    with pytest.raises(HTTPException) as error:
        incidents.update_incident_status(uuid4(), IncidentStatusUpdate(status="in_progress"), current_user={})
    assert error.value.status_code == 404