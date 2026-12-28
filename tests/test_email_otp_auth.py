"""
Targeted integration & security tests for Real Email OTP Verification,
Username/Email Login, Two-Step Admin Approval/Rejection, Password Reset,
and Automatic Workflow Email Notifications.
"""
import os
import re
import sys
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import app as app_module
from app import app
from db import db
from seed_admin import setup_admin
from seed_demo import seed_demo

TEST_CSRF = "otp_test_csrf_token_98765"


@contextmanager
def mock_smtp_delivery():
    """Patch SMTP transport and capture outbound EmailMessage payloads."""
    sent_messages = []
    fake_smtp_inst = MagicMock()
    fake_smtp_inst.send_message.side_effect = lambda msg: sent_messages.append(msg)
    fake_ctx = MagicMock()
    fake_ctx.__enter__.return_value = fake_smtp_inst
    fake_ctx.__exit__.return_value = False

    env_overrides = {
        "BREVO_API_KEY": "",
        "SMTP_SERVER": "smtp.gmail.com",
        "SMTP_PORT": "587",
        "SMTP_USE_TLS": "true",
        "SMTP_USE_SSL": "false",
        "SMTP_USERNAME": "noreply@studentprojectfinder.test",
        "SMTP_PASSWORD": "test_app_password_16ch",
        "SMTP_SENDER_EMAIL": "noreply@studentprojectfinder.test",
    }
    with patch.dict(os.environ, env_overrides, clear=False), \
         patch("email_service.smtplib.SMTP", return_value=fake_ctx):
        yield sent_messages


def extract_otp(messages, recipient):
    for msg in reversed(messages):
        if msg["To"].lower() == recipient.lower():
            m = re.search(r"\b(\d{6})\b", msg.get_content())
            if m:
                return m.group(1)
    return None


def extract_reset_token(messages, recipient):
    for msg in reversed(messages):
        if msg["To"].lower() == recipient.lower():
            m = re.search(r"/reset-password/([A-Za-z0-9_\-]+)", msg.get_content())
            if m:
                return m.group(1)
    return None


class TestEmailOtpAuth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        for tbl in (
            "project_originality_checks",
            "project_applications",
            "tasks",
            "invitations",
            "team_members",
            "project_required_skills",
            "projects",
            "student_skills",
            "student_profiles",
            "notifications",
            "users",
        ):
            try:
                db.execute(f"DELETE FROM {tbl}")
            except Exception:
                pass
        setup_admin()
        seed_demo()

    def setUp(self):
        self.client = app.test_client()
        app_module._RATE_LIMIT_STORE.clear()
        for email in (
            "otp.student@gmail.com",
            "otp.fail@gmail.com",
            "otp.reject@gmail.com",
            "otp.expired@gmail.com",
        ):
            db.execute("DELETE FROM users WHERE email = %s", (email,))

    def get_csrf(self, client=None):
        target = client or self.client
        with target.session_transaction() as sess:
            sess["csrf_token"] = TEST_CSRF
        return TEST_CSRF

    def test_01_registration_validations_and_security(self):
        csrf = self.get_csrf()

        # Mismatched password
        res_mismatch = self.client.post(
            "/register",
            data={
                "name": "OTP Student",
                "email": "otp.student@gmail.com",
                "username": "otp_student",
                "register_number": "REG-OTP001",
                "password": "StrongPass@1",
                "confirm_password": "DifferentPass@1",
                "department": "CSE",
                "semester": "6",
                "csrf_token": csrf,
            },
            follow_redirects=True,
        )
        self.assertIn("do not match", res_mismatch.get_data(as_text=True))

        # Weak password
        res_weak = self.client.post(
            "/register",
            data={
                "name": "OTP Student",
                "email": "otp.student@gmail.com",
                "username": "otp_student",
                "register_number": "REG-OTP001",
                "password": "weak",
                "confirm_password": "weak",
                "department": "CSE",
                "semester": "6",
                "csrf_token": csrf,
            },
            follow_redirects=True,
        )
        self.assertIn("at least 8 characters", res_weak.get_data(as_text=True))

        # Duplicate username / email checks against seeded demo student alex@student.edu
        res_dup_email = self.client.post(
            "/register",
            data={
                "name": "Dup Email",
                "email": "alex@student.edu",
                "username": "unique_user_99",
                "register_number": "REG-OTP009",
                "password": "StrongPass@1",
                "confirm_password": "StrongPass@1",
                "department": "CSE",
                "semester": "6",
                "csrf_token": csrf,
            },
            follow_redirects=True,
        )
        self.assertIn("already exists", res_dup_email.get_data(as_text=True))

        res_dup_user = self.client.post(
            "/register",
            data={
                "name": "Dup User",
                "email": "otp.student@gmail.com",
                "username": "alex",
                "register_number": "REG-OTP009",
                "password": "StrongPass@1",
                "confirm_password": "StrongPass@1",
                "department": "CSE",
                "semester": "6",
                "csrf_token": csrf,
            },
            follow_redirects=True,
        )
        self.assertIn("already taken", res_dup_user.get_data(as_text=True))

    def test_02_smtp_missing_preserves_pending_without_verifying(self):
        csrf = self.get_csrf()
        # Clear SMTP credentials intentionally
        with patch.dict(os.environ, {"SMTP_USERNAME": "", "SMTP_PASSWORD": "", "SMTP_SENDER_EMAIL": ""}, clear=False):
            res = self.client.post(
                "/register",
                data={
                    "name": "SMTP Fail User",
                    "email": "otp.fail@gmail.com",
                    "username": "smtp_fail_user",
                    "register_number": "REG-SMTPFAIL1",
                    "password": "StrongPass@1",
                    "confirm_password": "StrongPass@1",
                    "department": "CSE",
                    "semester": "6",
                    "role": "admin",  # Attempted privilege escalation must be ignored
                    "csrf_token": csrf,
                },
                follow_redirects=True,
            )
            html = res.get_data(as_text=True)
            self.assertIn("could not be sent", html)
            self.assertNotIn("6-digit verification OTP has been sent", html)

            user = db.query_one("SELECT * FROM users WHERE email = %s", ("otp.fail@gmail.com",))
            self.assertIsNotNone(user)
            self.assertEqual(user["role"], "student")
            self.assertEqual(user["status"], "pending")
            self.assertEqual(int(user["email_verified"]), 0)
            self.assertIsNone(user["otp_last_sent_at"])

        # Once SMTP is configured, controlled resend succeeds immediately (cooldown not blocked by failed attempt)
        with mock_smtp_delivery() as sent_emails:
            res_resend = self.client.post(
                "/verify-otp/resend",
                data={"email": "otp.fail@gmail.com", "csrf_token": self.get_csrf()},
                follow_redirects=True,
            )
            self.assertIn("new 6-digit verification OTP has been sent", res_resend.get_data(as_text=True))
            otp = extract_otp(sent_emails, "otp.fail@gmail.com")
            self.assertIsNotNone(otp)

    def test_03_otp_email_format_wrong_attempts_resend_and_expiry(self):
        with mock_smtp_delivery() as sent_emails:
            csrf = self.get_csrf()
            res_reg = self.client.post(
                "/register",
                data={
                    "name": "Priya Nair",
                    "email": "otp.student@gmail.com",
                    "username": "priya_nair",
                    "register_number": "REG-OTP002",
                    "password": "PriyaPass@2026",
                    "confirm_password": "PriyaPass@2026",
                    "department": "Information Science",
                    "semester": "6",
                    "csrf_token": csrf,
                },
                follow_redirects=True,
            )
            reg_html = res_reg.get_data(as_text=True)
            self.assertIn("6-digit verification OTP has been sent", reg_html)

            # Verify exact email subject & body template and ensure OTP is NOT leaked in HTML or DB plaintext
            self.assertEqual(len(sent_emails), 1)
            email_msg = sent_emails[0]
            self.assertEqual(email_msg["Subject"], "Verify Your Student Project Finder Account")
            body = email_msg.get_content()
            self.assertIn("Dear Student,", body)
            self.assertIn("Your email verification OTP is:", body)
            self.assertIn("This OTP is valid for 5 minutes and can only be used once.", body)
            otp1 = extract_otp(sent_emails, "otp.student@gmail.com")
            self.assertIsNotNone(otp1)
            self.assertNotIn(otp1, reg_html)

            user_row = db.query_one("SELECT * FROM users WHERE email = %s", ("otp.student@gmail.com",))
            self.assertNotEqual(user_row["otp_hash"], otp1)
            self.assertNotIn(otp1, user_row["otp_hash"])

            # Unverified student cannot log in yet -> redirected to OTP verification
            res_unverified_login = self.client.post(
                "/login",
                data={"identifier": "priya_nair", "password": "PriyaPass@2026", "csrf_token": self.get_csrf()},
                follow_redirects=True,
            )
            self.assertIn("not verified yet", res_unverified_login.get_data(as_text=True))

            # Admin CANNOT approve before email OTP verification
            admin_client = app.test_client()
            admin_client.post(
                "/admin/login",
                data={"email": "admin@college.edu", "password": "AdminSecure@2026", "csrf_token": self.get_csrf(admin_client)},
                follow_redirects=True,
            )
            admin_csrf = self.get_csrf(admin_client)
            res_early_app = admin_client.post(
                f"/admin/accounts/{user_row['id']}/decide",
                data={"decision": "approve", "csrf_token": admin_csrf},
                follow_redirects=True,
            )
            self.assertIn("not verified their email OTP", res_early_app.get_data(as_text=True))

            # Incorrect OTP increments attempt counter and rejects verification
            wrong_otp = "000000" if otp1 != "000000" else "999999"
            res_wrong = self.client.post(
                "/verify-otp",
                data={"email": "otp.student@gmail.com", "otp": wrong_otp, "csrf_token": self.get_csrf()},
                follow_redirects=True,
            )
            self.assertIn("Incorrect OTP", res_wrong.get_data(as_text=True))
            u_attempts = db.query_one("SELECT otp_attempt_count FROM users WHERE id = %s", (user_row["id"],))
            self.assertEqual(int(u_attempts["otp_attempt_count"]), 1)

            # Resend cooldown blocks immediate resend
            res_cooldown = self.client.post(
                "/verify-otp/resend",
                data={"email": "otp.student@gmail.com", "csrf_token": self.get_csrf()},
                follow_redirects=True,
            )
            self.assertIn("Please wait", res_cooldown.get_data(as_text=True))

            # Simulate cooldown elapsed & verify Resend invalidates OTP1
            past_sent = (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=90)).strftime("%Y-%m-%d %H:%M:%S")
            db.execute("UPDATE users SET otp_last_sent_at = %s WHERE id = %s", (past_sent, user_row["id"]))
            res_resend = self.client.post(
                "/verify-otp/resend",
                data={"email": "otp.student@gmail.com", "csrf_token": self.get_csrf()},
                follow_redirects=True,
            )
            self.assertIn("Previous OTPs are now invalid", res_resend.get_data(as_text=True))
            otp2 = extract_otp(sent_emails, "otp.student@gmail.com")
            self.assertIsNotNone(otp2)

            if otp1 != otp2:
                res_old_otp = self.client.post(
                    "/verify-otp",
                    data={"email": "otp.student@gmail.com", "otp": otp1, "csrf_token": self.get_csrf()},
                    follow_redirects=True,
                )
                self.assertIn("Incorrect OTP", res_old_otp.get_data(as_text=True))

            # Test expired OTP rejection
            expired_ts = (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=6)).strftime("%Y-%m-%d %H:%M:%S")
            db.execute("UPDATE users SET otp_expiry = %s WHERE id = %s", (expired_ts, user_row["id"]))
            res_exp = self.client.post(
                "/verify-otp",
                data={"email": "otp.student@gmail.com", "otp": otp2, "csrf_token": self.get_csrf()},
                follow_redirects=True,
            )
            self.assertIn("expired", res_exp.get_data(as_text=True))

            # Generate fresh OTP3 & verify successfully
            db.execute("UPDATE users SET otp_last_sent_at = %s WHERE id = %s", (past_sent, user_row["id"]))
            self.client.post(
                "/verify-otp/resend",
                data={"email": "otp.student@gmail.com", "csrf_token": self.get_csrf()},
                follow_redirects=True,
            )
            otp3 = extract_otp(sent_emails, "otp.student@gmail.com")
            res_ok = self.client.post(
                "/verify-otp",
                data={"email": "otp.student@gmail.com", "otp": otp3, "csrf_token": self.get_csrf()},
                follow_redirects=True,
            )
            self.assertIn("Email verified successfully", res_ok.get_data(as_text=True))

            # Confirm single-use: repeating OTP3 reports already verified & hash cleared
            u_verified = db.query_one("SELECT * FROM users WHERE id = %s", (user_row["id"],))
            self.assertEqual(int(u_verified["email_verified"]), 1)
            self.assertEqual(u_verified["status"], "pending")
            self.assertIsNone(u_verified["otp_hash"])

            # Still pending Admin approval -> login blocked
            res_pending_login = self.client.post(
                "/login",
                data={"identifier": "priya_nair", "password": "PriyaPass@2026", "csrf_token": self.get_csrf()},
                follow_redirects=True,
            )
            self.assertIn("awaiting Admin approval", res_pending_login.get_data(as_text=True))

            # Admin approves Priya -> approval email delivered & Student login works with BOTH email and username
            res_approve = admin_client.post(
                f"/admin/accounts/{user_row['id']}/decide",
                data={"decision": "approve", "csrf_token": admin_csrf},
                follow_redirects=True,
            )
            self.assertIn("approved and confirmation email sent", res_approve.get_data(as_text=True))
            self.assertEqual(sent_emails[-1]["Subject"], "Student Project Finder Account Approved")

            # Username login
            priya_client = app.test_client()
            res_user_login = priya_client.post(
                "/login",
                data={"identifier": "priya_nair", "password": "PriyaPass@2026", "csrf_token": self.get_csrf(priya_client)},
                follow_redirects=True,
            )
            self.assertIn("Welcome back, Priya Nair", res_user_login.get_data(as_text=True))

            # Student cannot access admin routes or admin mutation APIs
            res_forbid = priya_client.get("/admin/dashboard", follow_redirects=True)
            self.assertNotIn("Administrator Executive Dashboard", res_forbid.get_data(as_text=True))
            self.assertIn("Access denied", res_forbid.get_data(as_text=True))
            res_forbid_post = priya_client.post(
                f"/admin/accounts/{user_row['id']}/decide",
                data={"decision": "reject", "rejection_reason": "hack", "csrf_token": self.get_csrf(priya_client)},
            )
            self.assertEqual(res_forbid_post.status_code, 403)

            # Email login after logout
            priya_client.get("/logout")
            res_email_login = priya_client.post(
                "/login",
                data={"identifier": "otp.student@gmail.com", "password": "PriyaPass@2026", "csrf_token": self.get_csrf(priya_client)},
                follow_redirects=True,
            )
            self.assertIn("Welcome back, Priya Nair", res_email_login.get_data(as_text=True))

    def test_04_password_reset_single_use_and_rejection_email(self):
        with mock_smtp_delivery() as sent_emails:
            # Register and verify rejection user
            csrf = self.get_csrf()
            self.client.post(
                "/register",
                data={
                    "name": "Reject Case",
                    "email": "otp.reject@gmail.com",
                    "username": "reject_case",
                    "register_number": "REG-REJ777",
                    "password": "RejectPass@1",
                    "confirm_password": "RejectPass@1",
                    "department": "ECE",
                    "semester": "4",
                    "csrf_token": csrf,
                },
                follow_redirects=True,
            )
            otp_rej = extract_otp(sent_emails, "otp.reject@gmail.com")
            self.client.post(
                "/verify-otp",
                data={"email": "otp.reject@gmail.com", "otp": otp_rej, "csrf_token": self.get_csrf()},
                follow_redirects=True,
            )
            rej_user = db.query_one("SELECT * FROM users WHERE email = 'otp.reject@gmail.com'")

            admin_client = app.test_client()
            admin_client.post(
                "/admin/login",
                data={"email": "admin@college.edu", "password": "AdminSecure@2026", "csrf_token": self.get_csrf(admin_client)},
                follow_redirects=True,
            )
            admin_csrf = self.get_csrf(admin_client)

            # Reject without reason must fail
            res_no_reason = admin_client.post(
                f"/admin/accounts/{rej_user['id']}/decide",
                data={"decision": "reject", "rejection_reason": "", "csrf_token": admin_csrf},
                follow_redirects=True,
            )
            self.assertIn("provide a rejection reason", res_no_reason.get_data(as_text=True))

            # Reject with reason saves reason and emails student
            res_with_reason = admin_client.post(
                f"/admin/accounts/{rej_user['id']}/decide",
                data={"decision": "reject", "rejection_reason": "Register number mismatch with college roll list.", "csrf_token": admin_csrf},
                follow_redirects=True,
            )
            self.assertIn("rejection notification email sent", res_with_reason.get_data(as_text=True))
            self.assertIn("Register number mismatch with college roll list.", sent_emails[-1].get_content())

            # Password Reset workflow on approved student (alex@student.edu)
            anon = app.test_client()
            # Non-existent email returns identical neutral message (no enumeration)
            res_unknown = anon.post(
                "/forgot-password",
                data={"email": "nobody.exists@gmail.com", "csrf_token": self.get_csrf(anon)},
                follow_redirects=True,
            )
            self.assertIn("If an account with that email address exists", res_unknown.get_data(as_text=True))

            res_forgot = anon.post(
                "/forgot-password",
                data={"email": "alex@student.edu", "csrf_token": self.get_csrf(anon)},
                follow_redirects=True,
            )
            self.assertIn("If an account with that email address exists", res_forgot.get_data(as_text=True))
            token = extract_reset_token(sent_emails, "alex@student.edu")
            self.assertIsNotNone(token)

            res_reset = anon.post(
                f"/reset-password/{token}",
                data={
                    "password": "AlexNewPass@2026",
                    "confirm_password": "AlexNewPass@2026",
                    "csrf_token": self.get_csrf(anon),
                },
                follow_redirects=True,
            )
            self.assertIn("updated successfully", res_reset.get_data(as_text=True))
            self.assertEqual(sent_emails[-1]["Subject"], "Password Changed - Student Project Finder")

            # Token must be single-use
            res_reuse = anon.get(f"/reset-password/{token}", follow_redirects=True)
            self.assertIn("invalid or has expired", res_reuse.get_data(as_text=True))

            # Old password fails, new password works
            res_old_pw = anon.post(
                "/login",
                data={"identifier": "alex", "password": "Student@2026", "csrf_token": self.get_csrf(anon)},
                follow_redirects=True,
            )
            self.assertIn("Invalid email/username or password", res_old_pw.get_data(as_text=True))

            res_new_pw = anon.post(
                "/login",
                data={"identifier": "alex", "password": "AlexNewPass@2026", "csrf_token": self.get_csrf(anon)},
                follow_redirects=True,
            )
            self.assertIn("Welcome back, Alex Chen", res_new_pw.get_data(as_text=True))

            # Restore demo password cleanly
            anon.get("/logout")
            anon.post(
                "/forgot-password",
                data={"email": "alex@student.edu", "csrf_token": self.get_csrf(anon)},
                follow_redirects=True,
            )
            restore_tok = extract_reset_token(sent_emails, "alex@student.edu")
            anon.post(
                f"/reset-password/{restore_tok}",
                data={"password": "Student@2026", "confirm_password": "Student@2026", "csrf_token": self.get_csrf(anon)},
                follow_redirects=True,
            )

    def test_05_workflow_email_notifications_preserve_in_app_notifications(self):
        with mock_smtp_delivery() as sent_emails:
            alex = db.query_one("SELECT id FROM users WHERE email = 'alex@student.edu'")
            maya = db.query_one("SELECT id FROM users WHERE email = 'maya@student.edu'")
            self.assertIsNotNone(alex)
            self.assertIsNotNone(maya)

            alex_client = app.test_client()
            alex_client.post(
                "/login",
                data={"identifier": "alex", "password": "Student@2026", "csrf_token": self.get_csrf(alex_client)},
                follow_redirects=True,
            )
            # Create project & send invitation to Maya
            alex_client.post(
                "/projects/create",
                data={
                    "title": "Email Notif Test Project",
                    "description": "Testing real verified workflow email notifications alongside DB alerts.",
                    "domain": "Web Development",
                    "max_members": "4",
                    "required_skills": "Python, Flask",
                    "csrf_token": self.get_csrf(alex_client),
                },
                follow_redirects=True,
            )
            proj = db.query_one("SELECT * FROM projects WHERE title = 'Email Notif Test Project' ORDER BY id DESC LIMIT 1")
            self.assertIsNotNone(proj)

            sent_before = len(sent_emails)
            alex_client.post(
                f"/projects/{proj['id']}/invite",
                data={
                    "recipient_id": str(maya["id"]),
                    "message": "Join our notification test team!",
                    "csrf_token": self.get_csrf(alex_client),
                },
                follow_redirects=True,
            )
            # Verify both in-app notification and email to Maya
            self.assertGreater(len(sent_emails), sent_before)
            self.assertEqual(sent_emails[-1]["To"], "maya@student.edu")
            self.assertIn("Project Team Invitation", sent_emails[-1]["Subject"])
            notif = db.query_one(
                "SELECT * FROM notifications WHERE user_id = %s ORDER BY id DESC LIMIT 1",
                (maya["id"],),
            )
            self.assertIsNotNone(notif)
            self.assertIn("Email Notif Test Project", notif["message"])

    def test_06_brevo_https_api_delivery(self):
        import email_service
        fake_resp = MagicMock()
        fake_resp.status = 201
        fake_resp.__enter__.return_value = fake_resp
        fake_resp.__exit__.return_value = False

        with patch.dict(
            os.environ,
            {
                "BREVO_API_KEY": "xkeysib-test-key",
                "SMTP_SENDER_EMAIL": "sender@college.edu",
                "SMTP_SENDER_NAME": "Student Project Finder Administration",
            },
            clear=False,
        ), patch("email_service.urllib.request.urlopen", return_value=fake_resp) as mock_open:
            ok_cfg, err_cfg = email_service.is_smtp_configured()
            self.assertTrue(ok_cfg)
            self.assertIsNone(err_cfg)

            sent_ok, send_err = email_service.send_otp_email("student@gmail.com", "123456")
            self.assertTrue(sent_ok)
            self.assertIsNone(send_err)
            req_obj = mock_open.call_args[0][0]
            self.assertEqual(req_obj.full_url, "https://api.brevo.com/v3/smtp/email")
            self.assertIn(b"123456", req_obj.data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
