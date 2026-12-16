"""Environment-backed settings for authentication and API services."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Keep local development configuration scoped to this API package.
load_dotenv(Path(__file__).resolve().parent / ".env")

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
PASSWORD_RESET_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("PASSWORD_RESET_TOKEN_EXPIRE_MINUTES", "30")
)
RESEND_API_KEY = os.getenv("RESEND_API_KEY")
EMAIL_FROM = os.getenv("EMAIL_FROM")
RESET_PASSWORD_URL = os.getenv(
    "RESET_PASSWORD_URL", "http://localhost:3000/reset-password"
)

if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY must be set in the environment or services/api/.env; "
        "generate a unique secret for each environment."
    )

if ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
    raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES must be a positive integer")

if not 15 <= PASSWORD_RESET_TOKEN_EXPIRE_MINUTES <= 60:
    raise ValueError("PASSWORD_RESET_TOKEN_EXPIRE_MINUTES must be between 15 and 60")
