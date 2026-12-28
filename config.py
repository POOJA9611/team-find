import logging
import os
import secrets
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

_INSECURE_SECRET_KEYS = {
    "",
    "student_finder_super_secret_key_2026",
    "your_secure_secret_key_here",
}


def _load_secret_key() -> str:
    configured = (os.getenv("SECRET_KEY") or "").strip()
    env_mode = (os.getenv("FLASK_ENV") or os.getenv("APP_ENV") or "development").strip().lower()
    is_production = env_mode in ("production", "prod")

    if configured and configured not in _INSECURE_SECRET_KEYS:
        return configured

    if is_production:
        raise RuntimeError(
            "SECRET_KEY environment variable is missing or uses an insecure placeholder. "
            "Set a strong random SECRET_KEY before running in production."
        )

    logger.warning(
        "SECRET_KEY is not configured or uses an insecure placeholder. "
        "Using a temporary cryptographically random key for this session. "
        "Set SECRET_KEY in your .env file for persistent sessions."
    )
    return secrets.token_hex(32)


class Config:
    SECRET_KEY = _load_secret_key()
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.getenv("SESSION_COOKIE_SECURE", "").strip().lower() in ("1", "true", "yes", "on")
        or (os.getenv("FLASK_ENV") or os.getenv("APP_ENV") or "").strip().lower() in ("production", "prod")
    )

    # MySQL Configuration
    MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", 3306))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DB = os.getenv("MYSQL_DB") or os.getenv("MYSQL_DATABASE") or "student_project_finder"

    # Local SQLite Fallback Configuration
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLITE_PATH = (os.getenv("SQLITE_PATH") or "").strip() or os.path.join(BASE_DIR, "student_project_finder.sqlite")

    # External Web Search Configuration (Section 7)
    EXTERNAL_SEARCH_API_KEY = os.getenv("EXTERNAL_SEARCH_API_KEY", "")
    EXTERNAL_SEARCH_PROVIDER = os.getenv("EXTERNAL_SEARCH_PROVIDER", "github_public")

    # SMTP Email Delivery Configuration (Gmail SMTP / Generic SMTP)
    SMTP_SERVER = os.getenv("SMTP_SERVER", "").strip()
    SMTP_PORT = int(os.getenv("SMTP_PORT", 587) or 587)
    SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "True").strip().lower() in ("1", "true", "yes", "on")
    SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "False").strip().lower() in ("1", "true", "yes", "on")
    SMTP_USERNAME = os.getenv("SMTP_USERNAME", "").strip()
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
    SMTP_SENDER_EMAIL = (os.getenv("SMTP_SENDER_EMAIL", "") or os.getenv("SMTP_USERNAME", "")).strip()
    SMTP_SENDER_NAME = os.getenv("SMTP_SENDER_NAME", "Student Project Finder Administration").strip()

    # OTP & Password Reset Security Settings
    OTP_EXPIRY_SECONDS = int(os.getenv("OTP_EXPIRY_SECONDS", 300) or 300)
    OTP_RESEND_COOLDOWN_SECONDS = int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", 60) or 60)
    OTP_MAX_ATTEMPTS = int(os.getenv("OTP_MAX_ATTEMPTS", 5) or 5)
    PASSWORD_RESET_EXPIRY_SECONDS = int(os.getenv("PASSWORD_RESET_EXPIRY_SECONDS", 900) or 900)
