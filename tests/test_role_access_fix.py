"""
Targeted role-based access control & role-identification regression tests.
Verifies strict isolation between student and admin roles across login, session switching,
protected routes, direct API requests, public registration, and undefined/missing roles.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import app
from db import db
from seed_admin import setup_admin
from seed_demo import seed_demo
from werkzeug.security import generate_password_hash

TEST_CSRF = "role_fix_test_csrf_token_98765"


class TestRoleAccessFix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        setup_admin()
        seed_demo()

    def setUp(self):
        self.client = app.test_client()

    def set_csrf(self, client=None):
        target = client or self.client
        with target.session_transaction() as sess:
            sess["csrf_token"] = TEST_CSRF
        return TEST_CSRF

    def login_via_portal(self, email, password, client=None, path="/login", follow_redirects=True):
        target = client or self.client
        csrf = self.set_csrf(target)
        return target.post(
            path,
            data={"email": email, "password": password, "csrf_token": csrf},
            follow_redirects=follow_redirects,
        )

    def test_01_admin_login_shows_admin_dashboard_only(self):
        res = self.login_via_portal("admin@college.edu", "AdminSecure@2026")
        html = res.get_data(as_text=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn("Administrator Executive Dashboard", html)
        self.assertIn('<span class="nav-brand-badge">admin</span>', html)
        self.assertNotIn("Explore Projects", html)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get("role"), "admin")

    def test_02_student_login_shows_student_dashboard_only(self):
        res = self.login_via_portal("alex@student.edu", "Student@2026")
        html = res.get_data(as_text=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn("Welcome, Alex Chen!", html)
        self.assertIn('<span class="nav-brand-badge">student</span>', html)
        self.assertNotIn("Administrator Executive Dashboard", html)
        self.assertNotIn("Admin Dashboard", html)
        self.assertNotIn("Student Registration Requests Management", html)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get("role"), "student")

    def test_03_student_cannot_access_admin_dashboard_or_admin_apis(self):
        self.login_via_portal("alex@student.edu", "Student@2026")

        # Cannot access /admin/dashboard
        res_dash = self.client.get("/admin/dashboard", follow_redirects=False)
        self.assertEqual(res_dash.status_code, 302)
        self.assertIn("/student/dashboard", res_dash.headers.get("Location", ""))

        res_dash_follow = self.client.get("/admin/dashboard", follow_redirects=True)
        dash_html = res_dash_follow.get_data(as_text=True)
        self.assertNotIn("Administrator Executive Dashboard", dash_html)
        self.assertIn("Access denied: Administrator permissions required.", dash_html)

        # Cannot call admin decision API directly
        pending_user = db.query_one(
            "SELECT id, status FROM users WHERE email = 'divya.menon@student.edu'"
        )
        self.assertIsNotNone(pending_user)
        original_status = pending_user["status"]

        csrf = self.set_csrf(self.client)
        res_api = self.client.post(
            f"/admin/accounts/{pending_user['id']}/decide",
            data={"decision": "approve", "csrf_token": csrf},
            follow_redirects=False,
        )
        self.assertEqual(res_api.status_code, 403)

        after_user = db.query_one("SELECT status FROM users WHERE id = %s", (pending_user["id"],))
        self.assertEqual(after_user["status"], original_status)

    def test_04_logout_admin_then_login_student_and_back_to_admin(self):
        # 1. Log in as Admin
        res_admin = self.login_via_portal("admin@college.edu", "AdminSecure@2026")
        self.assertIn("Administrator Executive Dashboard", res_admin.get_data(as_text=True))

        # 2. Log out
        csrf = self.set_csrf(self.client)
        res_logout = self.client.post("/logout", data={"csrf_token": csrf}, follow_redirects=True)
        self.assertIn("You have been signed out.", res_logout.get_data(as_text=True))

        # 3. Log in as Student
        res_student = self.login_via_portal("maya@student.edu", "Student@2026")
        html = res_student.get_data(as_text=True)
        self.assertIn("Welcome, Maya Patel!", html)
        self.assertIn('<span class="nav-brand-badge">student</span>', html)
        self.assertNotIn("Administrator Executive Dashboard", html)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get("role"), "student")

        # 4. Refreshing student dashboard keeps student role and headers disable caching
        res_refresh = self.client.get("/student/dashboard")
        self.assertEqual(res_refresh.status_code, 200)
        self.assertIn("Welcome, Maya Patel!", res_refresh.get_data(as_text=True))
        self.assertIn('<span class="nav-brand-badge">student</span>', res_refresh.get_data(as_text=True))
        self.assertIn("no-store", res_refresh.headers.get("Cache-Control", ""))

        # 5. Student logout -> Admin login shows Admin dashboard
        csrf2 = self.set_csrf(self.client)
        self.client.post("/logout", data={"csrf_token": csrf2}, follow_redirects=True)
        res_admin2 = self.login_via_portal("bharadwajpoojar@gmail.com", "Pooja_@ranganath9611")
        admin2_html = res_admin2.get_data(as_text=True)
        self.assertIn("Administrator Executive Dashboard", admin2_html)
        self.assertIn('<span class="nav-brand-badge">admin</span>', admin2_html)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get("role"), "admin")

    def test_05_student_post_login_while_admin_session_active_does_not_inherit_admin(self):
        # Admin logs in without logging out
        self.login_via_portal("admin@college.edu", "AdminSecure@2026")
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get("role"), "admin")

        # Student submits POST /login on same client cookie
        res_student = self.login_via_portal("alex@student.edu", "Student@2026")
        html = res_student.get_data(as_text=True)
        self.assertIn("Welcome, Alex Chen!", html)
        self.assertIn('<span class="nav-brand-badge">student</span>', html)
        self.assertNotIn("Administrator Executive Dashboard", html)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get("role"), "student")
            self.assertEqual(sess.get("email"), "alex@student.edu")

    def test_06_registration_ignores_forged_role_and_assigns_student(self):
        db.execute("DELETE FROM users WHERE email = 'forged.role@student.edu'")
        csrf = self.set_csrf(self.client)
        res = self.client.post(
            "/register",
            data={
                "name": "Forged Role Test",
                "email": "forged.role@student.edu",
                "username": "forged_role_test",
                "register_number": "REG-FORGE99",
                "password": "Password@123",
                "confirm_password": "Password@123",
                "department": "Computer Science",
                "semester": "6",
                "role": "admin",
                "status": "approved",
                "csrf_token": csrf,
            },
            follow_redirects=True,
        )
        html = res.get_data(as_text=True)
        self.assertTrue("registration request was saved" in html or "6-digit verification OTP" in html)
        created = db.query_one("SELECT role, status, email_verified FROM users WHERE email = 'forged.role@student.edu'")
        self.assertIsNotNone(created)
        self.assertEqual(created["role"], "student")
        self.assertEqual(created["status"], "pending")
        self.assertEqual(int(created["email_verified"]), 0)
        db.execute("DELETE FROM users WHERE email = 'forged.role@student.edu'")

    def test_07_tampered_session_role_cannot_bypass_db_role_check(self):
        # Student logged in, session role tampered to 'admin' -> blocked by DB check in admin_required
        self.login_via_portal("alex@student.edu", "Student@2026")
        with self.client.session_transaction() as sess:
            sess["role"] = "admin"

        res = self.client.get("/admin/dashboard", follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        self.assertIn("/admin/login", res.headers.get("Location", ""))

        # Session must be cleared
        with self.client.session_transaction() as sess:
            self.assertIsNone(sess.get("user_id"))

    def test_08_missing_or_unexpected_session_role_never_defaults_to_admin(self):
        self.login_via_portal("alex@student.edu", "Student@2026")
        with self.client.session_transaction() as sess:
            sess["role"] = ""

        res = self.client.get("/admin/dashboard", follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        self.assertIn("/admin/login", res.headers.get("Location", ""))

        # Also test student_required with missing role redirects cleanly to /login (no loop)
        with self.client.session_transaction() as sess:
            sess["user_id"] = 999999
            sess["role"] = None

        res_stu = self.client.get("/student/dashboard", follow_redirects=False)
        self.assertEqual(res_stu.status_code, 302)
        self.assertIn("/login", res_stu.headers.get("Location", ""))

    def test_09_setup_admin_does_not_overwrite_existing_student_role(self):
        setup_admin(email="alex@student.edu", password="Student@2026")
        alex = db.query_one("SELECT role, status FROM users WHERE email = 'alex@student.edu'")
        self.assertIsNotNone(alex)
        self.assertEqual(alex["role"], "student")


if __name__ == "__main__":
    unittest.main()
