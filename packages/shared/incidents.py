"""Shared incident catalog and CSV validation rules for HealthCore Python code.

Keep these rules independent of FastAPI and persistence so the historical CSV
analyzer, seed tooling, and API models can use the same definitions.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Mapping

# Exact legacy CSV catalogs from BRIEFING.md.
INCIDENT_CATEGORIES = frozenset(
    {
        "queja_atencion",
        "solicitud_cita",
        "solicitud_documentacion",
        "fallo_facturacion",
        "fallo_operativo",
    }
)
CSV_STATUSES = frozenset({"abierto", "cerrado", "descartado", "en_progreso"})
INCIDENT_STATUSES = frozenset({"open", "in_progress", "resolved", "discarded"})
INCIDENT_ORIGINS = frozenset({"customer", "branch", "internal"})
# The 12 canonical clinic IDs are not listed in the briefing. This set therefore
# contains only the explicitly requested virtual operational branch.
INCIDENT_BRANCHES = frozenset({"central"})
REFERENCE_CSV_BRANCHES = frozenset(
    {"US-TX-01", "US-FL-01", "US-GA-01", "UK-LON-01", "UK-MAN-01"}
)
INCIDENT_TITLE_MAX_LENGTH = 120

CSV_TO_MODEL_STATUS: Mapping[str, str] = {
    "abierto": "open",
    "en_progreso": "in_progress",
    "cerrado": "resolved",
    "descartado": "discarded",
}
MODEL_TO_CSV_STATUS: Mapping[str, str] = {value: key for key, value in CSV_TO_MODEL_STATUS.items()}

REQUIRED_CSV_FIELDS = (
    "incident_id",
    "created_at",
    "clinic_id",
    "category",
    "status",
    "priority",
    "customer_id",
    "customer_email",
)
OPTIONAL_CSV_FIELDS = ("resolved_at", "satisfaction_score", "description")
CSV_PRIORITIES = frozenset({"baja", "media", "alta", "critica"})
INCIDENT_ID_RE = re.compile(r"^INC-\d{5}$")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
BRANCH_ID_RE = re.compile(r"^(?:US|UK)-.+$")


def parse_iso8601(value: str) -> datetime:
    """Parse an ISO 8601 date-time, including a trailing Z."""
    normalized = value.strip()
    if normalized.endswith(("Z", "z")):
        normalized = normalized[:-1] + "+00:00"
    parsed = datetime.fromisoformat(normalized)
    if "T" not in normalized and " " not in normalized:
        raise ValueError("se requiere fecha y hora ISO 8601")
    return parsed


def elapsed_hours(start: datetime, end: datetime) -> float:
    """Subtract datetimes with consistent timezone handling."""
    if start.utcoffset() is None and end.utcoffset() is not None:
        start = start.replace(tzinfo=end.tzinfo)
    elif start.utcoffset() is not None and end.utcoffset() is None:
        end = end.replace(tzinfo=start.tzinfo)
    return (end - start).total_seconds() / 3600


def validate_csv_incident_row(
    row: dict[str, str | None], seen_ids: set[str]
) -> tuple[list[str], datetime | None, datetime | None]:
    """Validate one legacy CSV row and return safe reasons and parsed timestamps.

    Error strings contain field names and fixed validation reasons only; callers
    must not include raw customer or description values in logs or reports.
    """
    reasons: list[str] = []
    incident_id = (row.get("incident_id") or "").strip()

    for field_name in REQUIRED_CSV_FIELDS:
        if not (row.get(field_name) or "").strip():
            reasons.append(f"campo obligatorio vacío: {field_name}")

    if incident_id:
        if not INCIDENT_ID_RE.fullmatch(incident_id):
            reasons.append("formato inválido: incident_id (esperado INC-XXXXX)")
        if incident_id in seen_ids:
            reasons.append("incident_id duplicado")
        else:
            # Reserve first appearance even if another field in that row is invalid.
            seen_ids.add(incident_id)

    category = (row.get("category") or "").strip()
    if category and category not in INCIDENT_CATEGORIES:
        reasons.append("category fuera de catálogo")
    status = (row.get("status") or "").strip()
    if status and status not in CSV_STATUSES:
        reasons.append("status fuera de catálogo")
    priority = (row.get("priority") or "").strip()
    if priority and priority not in CSV_PRIORITIES:
        reasons.append("priority fuera de catálogo")

    clinic_id = (row.get("clinic_id") or "").strip()
    if clinic_id and not clinic_id.startswith(("US-", "UK-")):
        reasons.append("clinic_id debe tener prefijo US- o UK-")

    email = (row.get("customer_email") or "").strip()
    if email and not EMAIL_RE.fullmatch(email):
        reasons.append("formato inválido: customer_email")

    created_at: datetime | None = None
    created_value = (row.get("created_at") or "").strip()
    if created_value:
        try:
            created_at = parse_iso8601(created_value)
        except ValueError:
            reasons.append("fecha inválida: created_at (ISO 8601)")

    resolved_at: datetime | None = None
    resolved_value = (row.get("resolved_at") or "").strip()
    if status == "cerrado" and not resolved_value:
        reasons.append("resolved_at obligatorio para status cerrado")
    if resolved_value:
        try:
            resolved_at = parse_iso8601(resolved_value)
        except ValueError:
            reasons.append("fecha inválida: resolved_at (ISO 8601)")
        if created_at and resolved_at and elapsed_hours(created_at, resolved_at) < 0:
            reasons.append("resolved_at anterior a created_at")

    score_value = (row.get("satisfaction_score") or "").strip()
    if score_value:
        try:
            score = int(score_value)
            if str(score) != score_value or not 1 <= score <= 5:
                raise ValueError
        except ValueError:
            reasons.append("satisfaction_score debe ser un entero entre 1 y 5")

    return reasons, created_at, resolved_at


def model_status_from_csv(value: str) -> str:
    """Convert an exact legacy CSV lifecycle value to the Incident API value."""
    try:
        return CSV_TO_MODEL_STATUS[value]
    except KeyError as exc:
        raise ValueError("status fuera de catálogo CSV") from exc


def branch_display_label(branch: str) -> str:
    """Return a UI-friendly label without changing the stable branch key.

    BRIEFING.md does not specify display labels; ``Central`` is the conventional
    label used here for the requested stable key ``central``.
    """
    if branch == "central":
        return "Central"
    return branch


def validate_branch(value: str) -> str:
    """Validate branch against the documented central key or CSV jurisdiction prefix.

    The briefing specifies only ``US-*``/``UK-*`` prefixes, not a complete list of
    12 branch identifiers, so this validates the documented pattern without
    pretending the five sample IDs are the full clinic catalog.
    """
    normalized = value.strip()
    if normalized == "central" or BRANCH_ID_RE.fullmatch(normalized):
        return normalized
    raise ValueError("branch must be 'central' or start with 'US-'/'UK-'")


def csv_row_to_incident_data(row: dict[str, str], *, origin: str) -> dict[str, str]:
    """Transform an accepted historical CSV row into an Incident payload.

    ``incident_id`` becomes ``external_id`` for idempotent seeding. ``description``
    is retained verbatim as the detailed description and its first sentence/line
    becomes the concise title, capped at 120 characters. The origin is required as
    an explicit argument because the legacy file has no origin column.
    """
    normalized_origin = origin.strip()
    if normalized_origin not in INCIDENT_ORIGINS:
        raise ValueError("origin fuera de catálogo")

    category = (row.get("category") or "").strip()
    if category not in INCIDENT_CATEGORIES:
        raise ValueError("category fuera de catálogo")
    status = model_status_from_csv((row.get("status") or "").strip())
    description = (row.get("description") or "").strip()
    if not description:
        raise ValueError("description obligatoria para crear Incident")

    title_source = description.splitlines()[0].strip().split(". ", maxsplit=1)[0].strip()
    if not title_source:
        raise ValueError("description no permite generar un title válido")
    title = title_source[:INCIDENT_TITLE_MAX_LENGTH].rstrip()
    branch = validate_branch((row.get("clinic_id") or "").strip())
    parsed_created_at = parse_iso8601((row.get("created_at") or "").strip())
    if parsed_created_at.tzinfo is None or parsed_created_at.utcoffset() is None:
        parsed_created_at = parsed_created_at.replace(tzinfo=timezone.utc)
    created_at = parsed_created_at.astimezone(timezone.utc).isoformat()
    external_id = (row.get("incident_id") or "").strip()
    if not external_id or not INCIDENT_ID_RE.fullmatch(external_id):
        raise ValueError("incident_id inválido; se esperaba INC-XXXXX")

    return {
        "title": title,
        "description": description,
        "category": category,
        "status": status,
        "origin": normalized_origin,
        "branch": branch,
        "created_at": created_at,
        "external_id": external_id,
    }
