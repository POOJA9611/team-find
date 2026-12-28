import logging
import os
import secrets
from urllib.parse import unquote, urlparse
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


def _load_mysql_settings() -> dict:
    """Resolve MySQL connection settings from Railway URLs, Railway vars, or MYSQL_* env vars."""
    raw_url = (
        os.getenv("MYSQL_URL")
        or os.getenv("MYSQL_PUBLIC_URL")
        or os.getenv("DATABASE_URL")
        or ""
    ).strip()

    parsed_host = parsed_port = parsed_user = parsed_password = parsed_db = None
    if raw_url and raw_url.lower().startswith(("mysql://", "mysql+pymysql://")):
        parsed = urlparse(raw_url)
        parsed_host = parsed.hostname
        parsed_port = parsed.port
        parsed_user = unquote(parsed.username) if parsed.username else None
        parsed_password = unquote(parsed.password) if parsed.password is not None else None
        parsed_db = parsed.path.lstrip("/") if parsed.path and parsed.path != "/" else None

    host = (
        parsed_host
        or os.getenv("MYSQLHOST")
        or os.getenv("MYSQL_HOST")
        or "localhost"
    ).strip()
    port_raw = (
        (str(parsed_port) if parsed_port else "")
        or os.getenv("MYSQLPORT")
        or os.getenv("MYSQL_PORT")
        or "3306"
    ).strip()
    try:
        port = int(port_raw)
    except ValueError:
        port = 3306
    user = (
        parsed_user
        or os.getenv("MYSQLUSER")
        or os.getenv("MYSQL_USER")
        or "root"
    ).strip()
    password = (
        parsed_password
        if parsed_password is not None
        else (
            os.getenv("MYSQLPASSWORD")
            if os.getenv("MYSQLPASSWORD") is not None
            else (os.getenv("MYSQL_PASSWORD") if os.getenv("MYSQL_PASSWORD") is not None else "")
        )
    )
    database = (
        parsed_db
        or os.getenv("MYSQLDATABASE")
        or os.getenv("MYSQL_DATABASE")
        or os.getenv("MYSQL_DB")
        or "student_project_finder"
    ).strip()
    return {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "database": database,
    }


_MYSQL_SETTINGS = _load_mysql_settings()
_ENV_MODE = (os.getenv("FLASK_ENV") or os.getenv("APP_ENV") or "development").strip().lower()
_IS_PRODUCTION = _ENV_MODE in ("production", "prod")


class Config:
    SECRET_KEY = _load_secret_key()
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.getenv("SESSION_COOKIE_SECURE", "").strip().lower() in ("1", "true", "yes", "on")
        or _IS_PRODUCTION
    )

    # MySQL Configuration (supports standard MYSQL_*, Railway MYSQL*, and MYSQL_URL/DATABASE_URL)
    DB_TYPE = os.getenv("DB_TYPE", "mysql").strip().lower()
    MYSQL_HOST = _MYSQL_SETTINGS["host"]
    MYSQL_PORT = _MYSQL_SETTINGS["port"]
    MYSQL_USER = _MYSQL_SETTINGS["user"]
    MYSQL_PASSWORD = _MYSQL_SETTINGS["password"]
    MYSQL_DB = _MYSQL_SETTINGS["database"]
    MYSQL_SSL = os.getenv("MYSQL_SSL", "").strip().lower() in ("1", "true", "yes", "on")
    REQUIRE_MYSQL = (
        os.getenv("REQUIRE_MYSQL", "").strip().lower() in ("1", "true", "yes", "on")
        or _IS_PRODUCTION
    )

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
