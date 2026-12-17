"""Idempotently load HealthCore's historical incident CSV into TinyDB.

Run from the repository root:
    python scripts/seed_incidents.py
    python scripts/seed_incidents.py path/to/incidents.csv

Only aggregate counts and safe rejection details are printed. Customer fields and
free-text descriptions are never echoed to the console.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from packages.shared.incidents import (
    INCIDENT_CATEGORIES,
    REQUIRED_CSV_FIELDS,
    csv_row_to_incident_data,
    validate_csv_incident_row,
)
from services.api.database import incidents_table
from services.api.incidents import Incident, utc_now

DEFAULT_CSV = ROOT / "data" / "incidents-HEALTHCORE.csv"
IMPORT_ORIGIN = "customer"


def seed_incidents(source: str | Path = DEFAULT_CSV) -> dict[str, object]:
    """Insert valid CSV incidents once by incident_id and report all rejects.

    A row rejected by the shared CSV validation, or one missing description
    (required by the Incident entity though optional to the legacy analyzer), is
    never inserted. The invalid-row report contains only CSV row number, external
    incident ID if available, and fixed validation reasons.
    """
    inserted = 0
    skipped_existing = 0
    rejected: list[dict[str, object]] = []
    seen_ids: set[str] = set()

    with Path(source).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None:
            raise ValueError("CSV vacío o sin encabezado")
        missing = [name for name in REQUIRED_CSV_FIELDS if name not in reader.fieldnames]
        if missing:
            raise ValueError("faltan columnas obligatorias en encabezado: " + ", ".join(missing))

        for row_number, row in enumerate(reader, start=2):
            external_id = (row.get("incident_id") or "").strip() or None
            reasons, _, _ = validate_csv_incident_row(row, seen_ids)
            if not (row.get("description") or "").strip():
                reasons.append("description obligatoria para crear Incident")
            if reasons:
                rejected.append(
                    {
                        "row": row_number,
                        "incident_id": external_id,
                        "reason": "; ".join(reasons),
                    }
                )
                continue

            # Keep the stable source ID as external_id; TinyDB existence check
            # makes reruns idempotent even after partial prior imports.
            if incidents_table.contains(lambda record: record.get("external_id") == external_id):
                skipped_existing += 1
                continue

            try:
                payload = csv_row_to_incident_data(row, origin=IMPORT_ORIGIN)
                # Preserve source created_at and set updated_at to the import time.
                incident = Incident.model_validate({**payload, "updated_at": utc_now()})
            except (ValueError, ValidationError):
                # Validation exception detail can echo untrusted field contents;
                # report a fixed safe reason instead.
                rejected.append(
                    {
                        "row": row_number,
                        "incident_id": external_id,
                        "reason": "no se pudo transformar o validar el modelo Incident",
                    }
                )
                continue
            document_id = incidents_table.insert(incident.model_dump())
            incidents_table.update({"id": str(incident.id)}, doc_ids=[document_id])
            inserted += 1

    # Report the effective persisted dataset, not merely this invocation's inserts,
    # so the same counts remain visible after an idempotent rerun.
    status_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    for record in incidents_table:
        status_counts[str(record.get("status", ""))] += 1
        category_counts[str(record.get("category", ""))] += 1

    return {
        "total_read": inserted + skipped_existing + len(rejected),
        "inserted": inserted,
        "skipped_existing": skipped_existing,
        "rejected": rejected,
        "status_counts": dict(sorted(status_counts.items())),
        "category_counts": dict(sorted(category_counts.items())),
    }


def print_report(result: dict[str, object]) -> None:
    """Print an operator-friendly import report without sensitive CSV values."""
    print(
        "Carga histórica completada: "
        f"{result['inserted']} insertadas, "
        f"{result['skipped_existing']} ya existentes (sin duplicar), "
        f"{len(result['rejected'])} rechazadas."
    )
    rejected_rows = result["rejected"]
    if rejected_rows:
        print("Filas rechazadas:")
        for error in rejected_rows:
            print(f"  fila {error['row']}: {error['reason']}")

    print("Conteos insertados por status:")
    for status, count in result["status_counts"].items():
        print(f"  {status}: {count}")
    print("Conteos insertados por category:")
    for category, count in result["category_counts"].items():
        print(f"  {category}: {count}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "csv_path",
        nargs="?",
        type=Path,
        default=DEFAULT_CSV,
        help="CSV histórico (por defecto: data/incidents-HEALTHCORE.csv)",
    )
    args = parser.parse_args()
    try:
        report = seed_incidents(args.csv_path)
        print_report(report)
    except (OSError, csv.Error, UnicodeError, ValueError):
        print("Error: no se pudo leer o procesar el CSV de incidencias.", file=sys.stderr)
        raise SystemExit(1) from None
    except Exception:
        print("Error crítico durante la carga de incidencias.", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
