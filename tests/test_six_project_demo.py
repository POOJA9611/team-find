"""
Automated end-to-end tests for the Complete 6-Project Demonstration,
Top-5 Smart Recommendations, Manual Invitation/Application Workflows,
Three-Project Outcomes, and New Student Approval Participation.

Runs strictly against an isolated temporary SQLite database via SQLITE_PATH
so production/live class records in student_project_finder.sqlite are never altered.
"""
import os
import sys
import tempfile
import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

# Point Config/DatabaseManager to an isolated temp SQLite database BEFORE importing app/db
_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["SQLITE_PATH"] = os.path.join(_TMP_DIR.name, "test_six_projects.sqlite")

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import app as app_module
from app import app
from db import db
from seed_admin import setup_admin
from seed_demo import seed_demo

TEST_CSRF = "six_project_demo_csrf_2026"


@contextmanager
def mock_smtp():
    fake_inst = MagicMock()
    sent = []
    fake_inst.send_message.side_effect = lambda m: sent.append(m)
    fake_ctx = MagicMock()
    fake_ctx.__enter__.return_value = fake_inst
    fake_ctx.__exit__.return_value = False
    env = {
        "SMTP_SERVER": "smtp.gmail.com",
        "SMTP_PORT": "587",
        "SMTP_USE_TLS": "true",
        "SMTP_USE_SSL": "false",
        "SMTP_USERNAME": "noreply@studentprojectfinder.test",
        "SMTP_PASSWORD": "test_app_password_16ch",
        "SMTP_SENDER_EMAIL": "noreply@studentprojectfinder.test",
    }
    with patch.dict(os.environ, env, clear=False), \
         patch("email_service.smtplib.SMTP", return_value=fake_ctx):
        yield sent


class TestSixProjectDemo(unittest.TestCase):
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
        setup_admin(email="admin@college.edu", password="AdminSecure@2026")
        seed_demo()

    @classmethod
    def tearDownClass(cls):
        _TMP_DIR.cleanup()

    def setUp(self):
        app_module._RATE_LIMIT_STORE.clear()

    def login_as(self, email_or_username, password="Student@2026"):
        c = app.test_client()
        with c.session_transaction() as sess:
            sess["csrf_token"] = TEST_CSRF
        res = c.post(
            "/login",
            data={"identifier": email_or_username, "password": password, "csrf_token": TEST_CSRF},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        with c.session_transaction() as sess:
            sess["csrf_token"] = TEST_CSRF
        return c

    def test_01_six_projects_top5_rules_invitations_applications_and_new_student(self):
        # Clear seeded projects to verify clean 6-project workflow from scratch
        for tbl in ("project_originality_checks", "project_applications", "tasks", "invitations", "team_members", "project_required_skills", "projects"):
            db.execute(f"DELETE FROM {tbl}")

        # Approve owners using existing seeded approved accounts (6 distinct owners)
        owners = [
            "alex@student.edu",
            "maya@student.edu",
            "liam@student.edu",
            "pooja@student.edu",
            "aarav.sharma@student.edu",
            "ananya.iyer@student.edu",
        ]
        specs = [
            ("Campus Smart Resource Hub", "Web Development", "Python, Flask, SQL, JavaScript, HTML, CSS", 2),
            ("Automated Attendance Analytics", "Data Science", "Python, Pandas, SQL, Machine Learning", 4),
            ("Secure Campus Document Vault", "Cybersecurity", "Python, Flask, Cryptography, SQL", 4),
            ("Placement Skill Assessment Engine", "Web Development", "Python, React, JavaScript, SQL", 4),
            ("Campus Microgrid Telemetry Tool", "IoT", "Python, Flask, MQTT, SQL", 4),
            ("Cloud Deployment Health Tracker", "Cloud Computing", "Python, Docker, Flask, Git", 4),
        ]

        created_ids = []
        for owner_email, (title, domain, skills, max_m) in zip(owners, specs):
            oc = self.login_as(owner_email)
            res = oc.post(
                "/projects/create",
                data={
                    "title": title,
                    "description": f"Full implementation of {title} with real team collaboration and automated checks.",
                    "domain": domain,
                    "max_members": str(max_m),
                    "required_skills": skills,
                    "csrf_token": TEST_CSRF,
                },
                follow_redirects=True,
            )
            self.assertIn("created successfully", res.get_data(as_text=True))
            row = db.query_one("SELECT * FROM projects WHERE title = %s", (title,))
            self.assertIsNotNone(row)
            created_ids.append(row["id"])

        # Verify exactly 6 distinct-owner projects exist
        self.assertEqual(len(created_ids), 6)
        distinct_owners = db.query_one("SELECT COUNT(DISTINCT owner_id) as c FROM projects")
        self.assertEqual(distinct_owners["c"], 6)

        # Verify Top 5 Smart Recommendations on Project 2 (max_members=4, >=5 eligible students exist)
        p2_id = created_ids[1]
        maya_c = self.login_as("maya@student.edu")
        ft_html = maya_c.get(f"/projects/{p2_id}/find-teammates").get_data(as_text=True)
        self.assertIn("Top 5 Recommended Students (Max 5)", ft_html)
        self.assertIn("Why Recommended:", ft_html)
        self.assertIn("not a measure of actual ability", ft_html)
        # Count candidate cards -> must be at most 5
        self.assertEqual(ft_html.count('class="card candidate-card"'), 5)
        # Owner, pending (john.pending), rejected (rahul.deshmukh) must NEVER appear
        self.assertNotIn("Maya Patel", ft_html.split("Top 5 Recommended Students")[1])
        self.assertNotIn("John", ft_html)
        self.assertNotIn("Rahul", ft_html)

        # Verify pending applicant is excluded from Top 5 Recommendations (Rule 4)
        vikram = db.query_one("SELECT id FROM users WHERE email = 'vikram.malhotra@student.edu'")
        vikram_c = self.login_as("vikram.malhotra@student.edu")
        vikram_c.post(
            f"/projects/{p2_id}/apply",
            data={"message": "Interested in data analytics", "csrf_token": TEST_CSRF},
            follow_redirects=True,
        )
        ft_after_app = maya_c.get(f"/projects/{p2_id}/find-teammates").get_data(as_text=True)
        self.assertNotIn("Vikram Malhotra", ft_after_app)

        # Complete Team 1 (max_members=2) via Invite -> Accept -> Finalize & Publish
        p1_id = created_ids[0]
        alex_c = self.login_as("alex@student.edu")
        rohan = db.query_one("SELECT id FROM users WHERE email = 'rohan.kulkarni@student.edu'")
        alex_c.post(
            f"/projects/{p1_id}/invite",
            data={"recipient_id": str(rohan["id"]), "message": "Join Team 1!", "csrf_token": TEST_CSRF},
            follow_redirects=True,
        )
        inv1 = db.query_one("SELECT id FROM invitations WHERE project_id = %s AND recipient_id = %s", (p1_id, rohan["id"]))
        rohan_c = self.login_as("rohan.kulkarni@student.edu")
        rohan_c.post(f"/invitations/{inv1['id']}/respond", data={"action": "accept", "csrf_token": TEST_CSRF}, follow_redirects=True)

        # Full team -> recommendations must be empty & invite blocked
        ft_full = alex_c.get(f"/projects/{p1_id}/find-teammates").get_data(as_text=True)
        self.assertIn("Team Full", ft_full)
        self.assertEqual(ft_full.count('class="card candidate-card"'), 0)

        # Finalize & publish Project 1
        alex = db.query_one("SELECT id FROM users WHERE email = 'alex@student.edu'")
        alex_c.post(
            f"/projects/{p1_id}/finalize-team",
            data={
                f"role_{alex['id']}": "Lead",
                f"role_{rohan['id']}": "Developer",
                "publish_now": "1",
                "csrf_token": TEST_CSRF,
            },
            follow_redirects=True,
        )
        p1_db = db.query_one("SELECT is_published FROM projects WHERE id = %s", (p1_id,))
        self.assertEqual(int(p1_db["is_published"]), 1)

        # Publish Project 3 (open with 1/4 slots) so a student can Apply to Join a published project
        p3_id = created_ids[2]
        liam = db.query_one("SELECT id FROM users WHERE email = 'liam@student.edu'")
        liam_c = self.login_as("liam@student.edu")
        liam_c.post(
            f"/projects/{p3_id}/finalize-team",
            data={f"role_{liam['id']}": "Lead", "publish_now": "1", "csrf_token": TEST_CSRF},
            follow_redirects=True,
        )

        # Demonstrate 3 Application Outcomes for Sneha Reddy across Projects 4 (Rejected), 3 (Accepted/Published), 5 (Pending)
        sneha_c = self.login_as("sneha.reddy@student.edu")
        exp_html = sneha_c.get("/explore").get_data(as_text=True)
        self.assertIn("Published", exp_html)

        # Project A (p4) -> Rejected by Pooja
        sneha_c.post(f"/projects/{created_ids[3]}/apply", data={"message": "App A", "csrf_token": TEST_CSRF}, follow_redirects=True)
        app_a = db.query_one("SELECT id FROM project_applications WHERE project_id = %s ORDER BY id DESC LIMIT 1", (created_ids[3],))
        pooja_c = self.login_as("pooja@student.edu")
        pooja_c.post(f"/applications/{app_a['id']}/decide", data={"action": "reject", "csrf_token": TEST_CSRF}, follow_redirects=True)

        # Project B (p3, published) -> Accepted by Liam
        sneha_c.post(f"/projects/{p3_id}/apply", data={"message": "App B", "csrf_token": TEST_CSRF}, follow_redirects=True)
        app_b = db.query_one("SELECT id FROM project_applications WHERE project_id = %s ORDER BY id DESC LIMIT 1", (p3_id,))
        liam_c.post(f"/applications/{app_b['id']}/decide", data={"action": "accept", "csrf_token": TEST_CSRF}, follow_redirects=True)

        # Project C (p5) -> Pending
        sneha_c.post(f"/projects/{created_ids[4]}/apply", data={"message": "App C", "csrf_token": TEST_CSRF}, follow_redirects=True)

        sneha_dash = sneha_c.get("/student/dashboard").get_data(as_text=True)
        self.assertIn("Rejected", sneha_dash)
        self.assertIn("Accepted", sneha_dash)
        self.assertIn("Pending", sneha_dash)

        # Verify fewer than 5 eligible candidates rule works without inventing students:
        # Remove approval on all but 3 remaining approved students not on p6
        ananya_c = self.login_as("ananya.iyer@student.edu")
        # Register + verify + Admin-approve a brand new student -> confirm they participate cleanly
        with mock_smtp() as sent:
            reg_c = app.test_client()
            with reg_c.session_transaction() as s:
                s["csrf_token"] = TEST_CSRF
            reg_c.post(
                "/register",
                data={
                    "name": "New Approved Student",
                    "email": "new.approved@gmail.com",
                    "username": "new_approved_std",
                    "register_number": "REG-NEW999",
                    "password": "NewUser@2026",
                    "confirm_password": "NewUser@2026",
                    "department": "Cloud Computing",
                    "semester": "6",
                    "csrf_token": TEST_CSRF,
                },
                follow_redirects=True,
            )
            import re
            otp = re.search(r"\b(\d{6})\b", sent[-1].get_content()).group(1)
            reg_c.post("/verify-otp", data={"email": "new.approved@gmail.com", "otp": otp, "csrf_token": TEST_CSRF}, follow_redirects=True)

            # Admin approves new student
            new_u = db.query_one("SELECT id FROM users WHERE email = 'new.approved@gmail.com'")
            admin_c = app.test_client()
            with admin_c.session_transaction() as s:
                s["csrf_token"] = TEST_CSRF
            admin_c.post("/admin/login", data={"email": "admin@college.edu", "password": "AdminSecure@2026", "csrf_token": TEST_CSRF}, follow_redirects=True)
            with admin_c.session_transaction() as s:
                s["csrf_token"] = TEST_CSRF
            admin_c.post(f"/admin/accounts/{new_u['id']}/decide", data={"decision": "approve", "csrf_token": TEST_CSRF}, follow_redirects=True)

            # New student logs in, saves exact matching skills for Project 6, and gets ranked in Top 5!
            new_c = self.login_as("new_approved_std", "NewUser@2026")
            new_c.post(
                "/student/profile",
                data={
                    "name": "New Approved Student",
                    "department": "Cloud Computing",
                    "semester": "6",
                    "section": "A",
                    "interests": "Docker Cloud Monitoring",
                    "bio": "Container DevOps enthusiast.",
                    "csrf_token": TEST_CSRF,
                },
                follow_redirects=True,
            )
            new_c.post(
                "/student/skills/add",
                data={
                    "skill_name": "Python, Docker, Flask, Git",
                    "csrf_token": TEST_CSRF,
                },
                follow_redirects=True,
            )
            ft_p6 = ananya_c.get(f"/projects/{created_ids[5]}/find-teammates").get_data(as_text=True)
            self.assertIn("New Approved Student", ft_p6)
            self.assertIn("100% Matching Accuracy", ft_p6)

        # Verify <5 eligible candidates limit displays exact count without inventing candidates
        p6_id = created_ids[5]
        # Temporarily mark all other students pending except 2 to test <5 display
        db.execute("UPDATE users SET status = 'pending' WHERE role = 'student' AND email NOT IN ('ananya.iyer@student.edu', 'new.approved@gmail.com', 'alex@student.edu')")
        ft_lt5 = ananya_c.get(f"/projects/{p6_id}/find-teammates").get_data(as_text=True)
        self.assertIn("Top 2 Recommended Students (Max 5)", ft_lt5)
        self.assertEqual(ft_lt5.count('class="card candidate-card"'), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
