"""
Real SMTP Email Delivery Service for Student Project Finder & Originality Checker.
Uses environment-configured SMTP settings (e.g., Gmail SMTP with App Password).
Never hardcodes credentials, never logs OTPs/passwords, and never simulates success.
"""
import os
import smtplib
import ssl
from email.message import EmailMessage


def _get_smtp_settings() -> dict:
    """Read current SMTP configuration from environment variables."""
    server = os.getenv("SMTP_SERVER", "").strip()
    port_raw = os.getenv("SMTP_PORT", "587").strip()
    try:
        port = int(port_raw) if port_raw else 587
    except ValueError:
        port = 587
    use_tls = os.getenv("SMTP_USE_TLS", "True").strip().lower() in ("1", "true", "yes", "on")
    use_ssl = os.getenv("SMTP_USE_SSL", "False").strip().lower() in ("1", "true", "yes", "on")
    username = os.getenv("SMTP_USERNAME", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    if "gmail.com" in server.lower():
        # Google displays 16-character App Passwords grouped with spaces; strip whitespace safely
        password = password.replace(" ", "")
    sender_email = (os.getenv("SMTP_SENDER_EMAIL", "") or username).strip()
    sender_name = os.getenv("SMTP_SENDER_NAME", "Student Project Finder Administration").strip()
    return {
        "server": server,
        "port": port,
        "use_tls": use_tls,
        "use_ssl": use_ssl,
        "username": username,
        "password": password,
        "sender_email": sender_email,
        "sender_name": sender_name,
    }


def is_smtp_configured() -> tuple[bool, str | None]:
    """Verify that mandatory SMTP settings are present and non-placeholder."""
    cfg = _get_smtp_settings()
    missing = []
    if not cfg["server"]:
        missing.append("SMTP_SERVER")
    if not cfg["username"]:
        missing.append("SMTP_USERNAME")
    if not cfg["password"]:
        missing.append("SMTP_PASSWORD")
    if not cfg["sender_email"]:
        missing.append("SMTP_SENDER_EMAIL")

    if missing:
        return False, f"SMTP email configuration is incomplete (missing: {', '.join(missing)})."

    placeholders = ("your_email@gmail.com", "your_16_char_gmail_app_password")
    if cfg["username"].lower() in placeholders or cfg["password"] in placeholders:
        return False, "SMTP email credentials still contain placeholder values. Configure real SMTP settings in .env."

    return True, None


def send_email(recipient_email: str, subject: str, body: str) -> tuple[bool, str | None]:
    """
    Send a real email via SMTP.
    Returns (True, None) on verified SMTP transmission or (False, error_message) on failure.
    """
    if not recipient_email or "@" not in recipient_email:
        return False, "Invalid recipient email address."

    configured, err = is_smtp_configured()
    if not configured:
        return False, err

    cfg = _get_smtp_settings()
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{cfg['sender_name']} <{cfg['sender_email']}>" if cfg["sender_name"] else cfg["sender_email"]
    msg["To"] = recipient_email.strip()
    msg.set_content(body)

    context = ssl.create_default_context()
    try:
        if cfg["use_ssl"]:
            with smtplib.SMTP_SSL(cfg["server"], cfg["port"], timeout=15, context=context) as smtp:
                smtp.login(cfg["username"], cfg["password"])
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(cfg["server"], cfg["port"], timeout=15) as smtp:
                smtp.ehlo()
                if cfg["use_tls"]:
                    smtp.starttls(context=context)
                    smtp.ehlo()
                smtp.login(cfg["username"], cfg["password"])
                smtp.send_message(msg)
        return True, None
    except smtplib.SMTPAuthenticationError:
        return False, "SMTP authentication failed. Verify SMTP_USERNAME and your Gmail App Password in .env."
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        return False, f"Failed to send email via SMTP server ({type(exc).__name__})."


def send_otp_email(recipient_email: str, otp: str) -> tuple[bool, str | None]:
    """Send the 6-digit registration verification OTP email."""
    subject = "Verify Your Student Project Finder Account"
    body = (
        "Dear Student,\n\n"
        "Thank you for requesting an account on Student Project Finder & Originality Checker.\n"
        "Your email verification OTP is:\n\n"
        f"{otp}\n\n"
        "This OTP is valid for 5 minutes and can only be used once.\n"
        "If you did not request this verification, please ignore this email.\n\n"
        "Regards,\n"
        "Student Project Finder Administration."
    )
    return send_email(recipient_email, subject, body)


def send_account_approval_email(recipient_email: str, student_name: str, login_url: str) -> tuple[bool, str | None]:
    """Notify student by email when Admin approves their account."""
    name = student_name or "Student"
    subject = "Student Project Finder Account Approved"
    body = (
        f"Dear {name},\n\n"
        "Your account registration on Student Project Finder & Originality Checker has been approved by the Administrator.\n"
        f"You can now sign in using your email address or username at:\n{login_url}\n\n"
        "Regards,\n"
        "Student Project Finder Administration."
    )
    return send_email(recipient_email, subject, body)


def send_account_rejection_email(recipient_email: str, student_name: str, reason: str) -> tuple[bool, str | None]:
    """Notify student by email when Admin rejects their account with a reason."""
    name = student_name or "Student"
    clean_reason = (reason or "No specific reason provided.").strip()
    subject = "Student Project Finder Account Request Update"
    body = (
        f"Dear {name},\n\n"
        "Your registration request on Student Project Finder & Originality Checker was rejected by the Administrator.\n\n"
        f"Reason:\n{clean_reason}\n\n"
        "If you believe this is an error, please contact the college project administrator.\n\n"
        "Regards,\n"
        "Student Project Finder Administration."
    )
    return send_email(recipient_email, subject, body)


def send_password_reset_email(recipient_email: str, reset_url: str, expiry_minutes: int = 15) -> tuple[bool, str | None]:
    """Send a single-use, time-limited password reset link."""
    subject = "Password Reset Request - Student Project Finder"
    body = (
        "Dear User,\n\n"
        "We received a request to reset the password for your Student Project Finder & Originality Checker account.\n"
        "Use the link below to create a new password:\n\n"
        f"{reset_url}\n\n"
        f"This link is valid for {expiry_minutes} minutes and can only be used once.\n"
        "If you did not request a password reset, you can safely ignore this email.\n\n"
        "Regards,\n"
        "Student Project Finder Administration."
    )
    return send_email(recipient_email, subject, body)


def send_password_changed_email(recipient_email: str, user_name: str) -> tuple[bool, str | None]:
    """Send confirmation email after a password change."""
    name = user_name or "User"
    subject = "Password Changed - Student Project Finder"
    body = (
        f"Dear {name},\n\n"
        "Your password on Student Project Finder & Originality Checker has been changed successfully.\n"
        "If you did not authorize this change, please contact the administrator immediately.\n\n"
        "Regards,\n"
        "Student Project Finder Administration."
    )
    return send_email(recipient_email, subject, body)


def send_event_notification_email(recipient_email: str, subject: str, greeting_name: str, message_body: str) -> tuple[bool, str | None]:
    """Send workflow notification emails (team invitations, project updates, etc.)."""
    name = greeting_name or "Student"
    body = (
        f"Dear {name},\n\n"
        f"{message_body.strip()}\n\n"
        "Sign in to Student Project Finder & Originality Checker to view the full details.\n\n"
        "Regards,\n"
        "Student Project Finder Administration."
    )
    return send_email(recipient_email, subject, body)
