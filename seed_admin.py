import argparse
import getpass
import logging
import os
import sys
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash
from db import db

load_dotenv()

logger = logging.getLogger(__name__)


def _has_active_admin() -> bool:
    row = db.query_one(
        "SELECT id FROM users WHERE role = 'admin' AND status = 'approved' LIMIT 1"
    )
    return bool(row)


def setup_admin(email=None, password=None, reset_password=False):
    """
    Create or verify the configured administrator account without hardcoding passwords
    or overwriting existing valid administrator credentials automatically.

    Credentials are read from explicit arguments or ADMIN_EMAIL / ADMIN_PASSWORD
    environment variables. Existing admin passwords are only changed when
    reset_password=True (e.g. `python seed_admin.py --reset-password`).
    """
    target_email = (email if email is not None else os.getenv("ADMIN_EMAIL", "")).strip().lower()
    target_pw = password if password is not None else os.getenv("ADMIN_PASSWORD", "")

    if not target_email or not target_pw:
        if _has_active_admin() and not reset_password:
            print("[+] Existing active administrator account detected; credentials preserved.")
            return True
        msg = (
            "Administrator credentials are not configured. "
            "Set ADMIN_EMAIL and ADMIN_PASSWORD in your environment or .env file "
            "before running seed_admin.py."
        )
        logger.warning(msg)
        print(f"[!] {msg}")
        return False

    existing = db.query_one(
        "SELECT id, email, role, status, username FROM users WHERE LOWER(email) = %s",
        (target_email,)
    )
    default_username = (os.getenv("ADMIN_USERNAME", "") or "").strip() or target_email.split("@")[0]

    if existing:
        existing_role = (existing.get("role") or "").strip().lower()
        if existing_role != "admin":
            print(f"[!] Skipped admin seed for '{target_email}': existing account has role '{existing_role}' and will not be overwritten.")
            return False

        if reset_password:
            pw_hash = generate_password_hash(target_pw)
            db.execute(
                "UPDATE users SET password_hash = %s, status = 'approved', email_verified = 1, username = COALESCE(username, %s), updated_at = CURRENT_TIMESTAMP WHERE id = %s AND role = 'admin'",
                (pw_hash, default_username, existing["id"])
            )
            print(f"[+] Administrator password reset completed for: {target_email}")
        else:
            db.execute(
                "UPDATE users SET username = COALESCE(username, %s) WHERE id = %s AND role = 'admin' AND username IS NULL",
                (default_username, existing["id"])
            )
            print(f"[+] Admin account verified (existing password preserved): {target_email} (Role: admin, Status: {existing.get('status')})")
        return True

    pw_hash = generate_password_hash(target_pw)
    admin_id = db.execute(
        "INSERT INTO users (email, username, password_hash, role, status, email_verified) VALUES (%s, %s, %s, 'admin', 'approved', 1)",
        (target_email, default_username, pw_hash)
    )
    print(f"[+] Administrator account created successfully: {target_email} (ID: {admin_id}, Role: admin, Status: approved)")
    return True


def _main():
    parser = argparse.ArgumentParser(
        description="Safely initialize or reset an administrator account using environment variables or interactive prompt."
    )
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="Explicitly reset the password of the existing administrator account."
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Prompt for administrator email and password securely without exposing them in shell history."
    )
    args = parser.parse_args()

    email = None
    password = None
    if args.interactive:
        email = input("Administrator email: ").strip()
        password = getpass.getpass("New administrator password: ")
        confirm = getpass.getpass("Confirm administrator password: ")
        if password != confirm:
            print("[!] Passwords do not match. Aborting without changes.")
            sys.exit(1)
        if len(password) < 8:
            print("[!] Password must be at least 8 characters long. Aborting without changes.")
            sys.exit(1)

    ok = setup_admin(email=email, password=password, reset_password=args.reset_password)
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    _main()
