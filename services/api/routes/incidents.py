"""Authenticated CRUD and lifecycle endpoints for HealthCore incidents."""

from __future__ import annotations

from collections import Counter
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from tinydb.table import Document

try:  # Support package imports from repository root.
    from ..auth_dependencies import get_current_user
    from ..database import incidents_table
    from ..incidents import (
        Incident,
        IncidentCreate,
        IncidentOrigin,
        IncidentStatus,
        IncidentStatusUpdate,
        utc_now,
    )
except ImportError:  # Support direct imports when running uvicorn in services/api.
    from auth_dependencies import get_current_user
    from database import incidents_table
    from incidents import (
        Incident,
        IncidentCreate,
        IncidentOrigin,
        IncidentStatus,
        IncidentStatusUpdate,
        utc_now,
    )

router = APIRouter(prefix="/api/incidents", tags=["incidents"])

ALLOWED_TRANSITIONS: dict[IncidentStatus, set[IncidentStatus]] = {
    IncidentStatus.OPEN: {IncidentStatus.IN_PROGRESS, IncidentStatus.DISCARDED},
    IncidentStatus.IN_PROGRESS: {IncidentStatus.RESOLVED, IncidentStatus.DISCARDED},
    IncidentStatus.RESOLVED: set(),
    IncidentStatus.DISCARDED: set(),
}


def _serialize(document: Document) -> dict[str, Any]:
    payload = dict(document)
    payload["id"] = str(payload["id"])
    return payload


def _find_incident(incident_id: UUID) -> Document:
    document = incidents_table.get(lambda record: record.get("id") == str(incident_id))
    if document is None:
        raise HTTPException(status_code=404, detail="No se encontró la incidencia solicitada.")
    return document


@router.post("", status_code=status.HTTP_201_CREATED)
def create_incident(
    request_data: IncidentCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Validate and persist a new incident with server-generated metadata."""
    if request_data.external_id and incidents_table.contains(
        lambda record: record.get("external_id") == request_data.external_id
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una incidencia con ese identificador externo.",
        )

    incident = Incident.create(**request_data.model_dump(mode="json"))
    document_id = incidents_table.insert(incident.model_dump())
    incidents_table.update({"id": str(incident.id)}, doc_ids=[document_id])
    return _serialize(incidents_table.get(doc_id=document_id))


@router.get("")
def list_incidents(
    status_filter: IncidentStatus | None = Query(default=None, alias="status"),
    origin_filter: IncidentOrigin | None = Query(default=None, alias="origin"),
    branch: str | None = Query(default=None),
    category: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    """List incidents, optionally filtering by lifecycle, origin, branch, category."""
    results: list[dict[str, Any]] = []
    for document in incidents_table:
        record = dict(document)
        if status_filter is not None and record.get("status") != status_filter.value:
            continue
        if origin_filter is not None and record.get("origin") != origin_filter.value:
            continue
        if branch is not None and record.get("branch") != branch:
            continue
        if category is not None and record.get("category") != category:
            continue
        results.append(_serialize(document))
    return results


@router.get("/summary")
def incident_summary(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Return total and grouped counts; empty tables naturally return zeroes."""
    status_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    origin_counts: Counter[str] = Counter()
    branch_counts: Counter[str] = Counter()
    total = 0
    for record in incidents_table:
        total += 1
        status_counts[str(record.get("status", ""))] += 1
        category_counts[str(record.get("category", ""))] += 1
        origin_counts[str(record.get("origin", ""))] += 1
        branch_counts[str(record.get("branch", ""))] += 1
    return {
        "total": total,
        "by_status": dict(sorted(status_counts.items())),
        "by_category": dict(sorted(category_counts.items())),
        "by_origin": dict(sorted(origin_counts.items())),
        "by_branch": dict(sorted(branch_counts.items())),
    }


@router.get("/{incident_id}")
def get_incident(
    incident_id: UUID,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Return a single incident or a clear 404 response."""
    return _serialize(_find_incident(incident_id))


@router.patch("/{incident_id}/status")
def update_incident_status(
    incident_id: UUID,
    request_data: IncidentStatusUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Apply only an allowed lifecycle transition and update updated_at."""
    document = _find_incident(incident_id)
    current_status = IncidentStatus(document["status"])
    next_status = request_data.status
    if next_status not in ALLOWED_TRANSITIONS[current_status]:
        if current_status in {IncidentStatus.RESOLVED, IncidentStatus.DISCARDED}:
            message = f"La incidencia está en estado final '{current_status.value}' y no admite cambios."
        else:
            allowed = ", ".join(sorted(item.value for item in ALLOWED_TRANSITIONS[current_status]))
            message = (
                f"Transición no permitida desde '{current_status.value}'. "
                f"Estados permitidos: {allowed}."
            )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)

    incidents_table.update(
        {"status": next_status.value, "updated_at": utc_now().isoformat()},
        doc_ids=[document.doc_id],
    )
    return _serialize(_find_incident(incident_id))
