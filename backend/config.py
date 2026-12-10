"""Runtime configuration, entirely driven by environment variables."""
import os
import secrets
from pathlib import Path


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _load_secret() -> str:
    env = os.getenv("AUTOLOGIK_SECRET_KEY")
    if env:
        return env
    path = Path(os.getenv("AUTOLOGIK_SECRET_FILE", ".autologik_secret"))
    if path.exists():
        return path.read_text().strip()
    value = secrets.token_urlsafe(48)
    path.write_text(value)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return value


VERSION = "2.0.0"
DATABASE_URL = os.getenv("AUTOLOGIK_DATABASE_URL", "sqlite:///./autologik.db")
SECRET_KEY = _load_secret()
AUTH_ENABLED = _bool("AUTOLOGIK_AUTH", True)
TOKEN_TTL_SECONDS = int(os.getenv("AUTOLOGIK_TOKEN_TTL", str(12 * 3600)))
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "AUTOLOGIK_CORS_ORIGINS",
        "http://localhost:5173,http://localhost:3000,http://localhost:4173",
    ).split(",")
    if o.strip()
]
MAX_WORKERS = int(os.getenv("AUTOLOGIK_MAX_WORKERS", "8"))
# SSRF protection: http_request / webhook notifications refuse private addresses by default.
ALLOW_PRIVATE_URLS = _bool("AUTOLOGIK_ALLOW_PRIVATE_URLS", False)
RETENTION_DAYS = int(os.getenv("AUTOLOGIK_RETENTION_DAYS", "30"))
SCHEDULER_ENABLED = _bool("AUTOLOGIK_SCHEDULER", True)
MAX_RESPONSE_BYTES = 1_000_000
MAX_WEBHOOK_BODY_BYTES = 1_000_000

SMTP_HOST = os.getenv("AUTOLOGIK_SMTP_HOST", "")
SMTP_PORT = int(os.getenv("AUTOLOGIK_SMTP_PORT", "587"))
SMTP_USER = os.getenv("AUTOLOGIK_SMTP_USER", "")
SMTP_PASSWORD = os.getenv("AUTOLOGIK_SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("AUTOLOGIK_SMTP_FROM", SMTP_USER)
