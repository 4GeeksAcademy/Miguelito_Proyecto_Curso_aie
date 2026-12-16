"""Persistent TinyDB storage for HealthCore API records."""

from pathlib import Path

from tinydb import Query, TinyDB

DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH = DATA_DIR / "suppliers.json"

db = TinyDB(DATABASE_PATH, indent=2, ensure_ascii=False)
suppliers_table = db.table("suppliers")
users_table = db.table("users")
profiles_table = db.table("profiles")
incidents_table = db.table("incidents")
password_reset_tokens_table = db.table("password_reset_tokens")
SupplierQuery = Query
UserQuery = Query
ProfileQuery = Query
IncidentQuery = Query
PasswordResetTokenQuery = Query


def close_database() -> None:
    """Close the TinyDB storage handle."""
    db.close()