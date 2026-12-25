"""
Isolated tests verifying all seven real-world TEAM FINDER improvements
and notification read/unread functionality without modifying the real database.
"""
import html as html_lib
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config import Config
from db import db
import app as app_module
from app import app
from werkzeug.security import generate_password_hash

TEST_CSRF = "rw_improvements_csrf_2026"


class TestRealWorldImprovements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.mkdtemp(prefix="spf_rw_")
        cls._orig_sqlite = Config.SQLITE_PATH
        cls._orig_is_mysql = db.is_mysql
        cls._test_sqlite = os.path.join(cls._tmpdir, "rw.sqlite")
        Config.SQLITE_PATH = cls._test_sqlite
        db.is_mysql = False
        db.active_engine = "sqlite"
        db._init_sqlite()
        app.config["TESTING"] = True

    @classmethod
    def tearDownClass(cls):
        Config.SQLITE_PATH = cls._orig_sqlite
        db.is_mysql = cls._orig_is_mysql
        db.active_engine = "mysql" if cls._orig_is_mysql else "sqlite"
        shutil.rmtree(cls._tmpdir, ignore_errors=True)

    def setUp(self):
        app_module._RATE_LIMIT_STORE.clear()
        for tbl in (
            "originality_check_results",
            "originality_checks",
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
            db.execute(f"DELETE FROM {tbl}")
        self.client = app.test_client()

    def _csrf(self, c=None):
        target = c or self.client
        with target.session_transaction() as s:
            s["csrf_token"] = TEST_CSRF
        return TEST_CSRF

    def _user(self, email, uname, reg, name="Student", dept="BCA", section="A", interests="", skills=(), role="student", status="approved"):
        uid = db.execute(
            """INSERT INTO users (email, username, register_number, password_hash, role, status, email_verified)
               VALUES (%s, %s, %s, %s, %s, %s, 1)""",
            (email, uname, reg, generate_password_hash("Password@1"), role, status),
        )
        if role == "student":
            db.execute(
                """INSERT INTO student_profiles (user_id, name, department, semester, section, bio, interests)
                   VALUES (%s, %s, %s, 6, %s, 'Sample bio', %s)""",
                (uid, name, dept, section, interests),
            )
            for sk in skills:
                db.execute("INSERT INTO student_skills (user_id, skill_name) VALUES (%s, %s)", (uid, sk))
        return uid

    def _login(self, email, c=None, path="/login"):
        target = c or self.client
        csrf = self._csrf(target)
        return target.post(path, data={"email": email, "password": "Password@1", "csrf_token": csrf}, follow_redirects=False)

    def _project(self, owner_id, title, desc="Academic web project description for testing.", domain="Web Development", max_members=3, status="open", skills=("Python", "MySQL", "HTML", "CSS", "JavaScript")):
        pid = db.execute(
            "INSERT INTO projects (owner_id, title, description, domain, max_members, status) VALUES (%s, %s, %s, %s, %s, %s)",
            (owner_id, title, desc, domain, max_members, status),
        )
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'owner')", (pid, owner_id))
        for sk in skills:
            db.execute("INSERT INTO project_required_skills (project_id, skill_name) VALUES (%s, %s)", (pid, sk))
        return pid

    # Problems A & G: Originality Check History & Access Permissions
    def test_01_originality_history_empty_populated_and_isolated(self):
        s1 = self._user("s1@t.edu", "s1_u", "REG-1", name="Alice")
        s2 = self._user("s2@t.edu", "s2_u", "REG-2", name="Bob")
        self._project(s2, "Campus Library Manager", "Manage books, issue returns, and student library records.")

        self._login("s1@t.edu")
        # Empty state visible when student has no checks
        empty_html = html_lib.unescape(self.client.get("/originality").get_data(as_text=True))
        self.assertIn("Originality Check History", empty_html)
        self.assertIn("No originality checks recorded yet", empty_html)

        # Submit a check (mock GitHub API to stay deterministic & offline-safe)
        with patch("app.urllib.request.urlopen", side_effect=OSError("offline")):
            r = self.client.post("/originality", data={
                "title": "Campus Library Manager App",
                "description": "Manage library books, issue returns, and student records.",
                "csrf_token": self._csrf(),
            })
            self.assertEqual(r.status_code, 200)

        hist_html = html_lib.unescape(self.client.get("/originality").get_data(as_text=True))
        self.assertIn("Campus Library Manager App", hist_html)
        self.assertIn("Campus Library Manager", hist_html)
        self.assertIn("Similarity", hist_html)

        # Check ownership enforcement: s2 cannot view s1's report
        chk = db.query_one("SELECT id FROM originality_checks WHERE student_id = %s", (s1,))
        c2 = app.test_client()
        self._login("s2@t.edu", c=c2)
        self.assertEqual(c2.get(f"/originality/report/{chk['id']}").status_code, 403)
        # s2's history does not show s1's check
        s2_hist = html_lib.unescape(c2.get("/originality").get_data(as_text=True))
        self.assertNotIn("Campus Library Manager App", s2_hist)

    # Problems B & C: Find Teammates technical_skills, interests, previous projects, team coverage, pending state
    def test_02_find_teammates_shows_skills_coverage_interests_and_pending_invite(self):
        owner = self._user("lead@t.edu", "lead_u", "REG-L", name="Lead", skills=("Python", "MySQL"))
        cand = self._user(
            "cand@t.edu", "cand_u", "REG-C", name="Cross Section Dev",
            dept="BCA", section="B", interests="Frontend, Accessibility",
            skills=("Python", "MySQL", "HTML"),
        )
        self._project(cand, "Prior Portfolio Site", "Personal portfolio built earlier.")
        pid = self._project(owner, "Main Team App", skills=("Python", "MySQL", "HTML", "CSS", "JavaScript"))

        # Pending invitation already exists for candidate
        db.execute(
            "INSERT INTO invitations (project_id, sender_id, recipient_id, message, status) VALUES (%s, %s, %s, 'Join us', 'pending')",
            (pid, owner, cand),
        )

        self._login("lead@t.edu")
        html = html_lib.unescape(self.client.get(f"/projects/{pid}/find-teammates").get_data(as_text=True))
        # Exact 60% match (3/5)
        self.assertIn("60% Matching Accuracy", html)
        # Bug fix: technical_skills now actually rendered (not 0)
        self.assertIn("Technical Skills (3):", html)
        # Team-level skill coverage summary (owner has Python, MySQL = 2/5 = 40%)
        self.assertIn("Current Team Skill Coverage", html)
        self.assertIn("40% Covered", html)
        # Cross-section candidate info + interests + previous project + pending state
        self.assertIn("Section B", html)
        self.assertIn("Frontend, Accessibility", html)
        self.assertIn("Prior Portfolio Site", html)
        self.assertIn("Invitation Pending", html)
        # Existing team member (owner) excluded from candidates
        self.assertNotIn(f"/students/{owner}?from_project={pid}", html)

    # Problem D: Traceability of sent invitations, applications, and remaining slots
    def test_03_sent_invitations_and_dashboard_show_capacity_and_skill_breakdown(self):
        owner = self._user("ow@t.edu", "ow_u", "REG-OW", name="Owner", skills=("Python",))
        rec = self._user("rc@t.edu", "rc_u", "REG-RC", name="Rec", skills=("Python", "SQL"))
        app_u = self._user("ap@t.edu", "ap_u", "REG-AP", name="Applicant", skills=("Python", "HTML"))
        pid = self._project(owner, "Cap Tracker", max_members=4, skills=("Python", "HTML", "CSS"))
        db.execute("INSERT INTO invitations (project_id, sender_id, recipient_id, status) VALUES (%s, %s, %s, 'pending')", (pid, owner, rec))
        db.execute("INSERT INTO project_applications (project_id, applicant_id, owner_id, message, status) VALUES (%s, %s, %s, 'Help UI', 'pending')", (pid, app_u, owner))

        self._login("ow@t.edu")
        sent_html = html_lib.unescape(self.client.get("/invitations/sent").get_data(as_text=True))
        self.assertIn("3 slots remaining", sent_html)

        dash_html = html_lib.unescape(self.client.get("/student/dashboard").get_data(as_text=True))
        self.assertIn("Pending: <strong>1</strong>", dash_html)
        self.assertIn("Matched:", dash_html)
        self.assertIn("Missing:", dash_html)
        self.assertIn("(3 open)", dash_html)

    # Problem E: Project Workspace zero tasks, breakdown, permissions
    def test_04_workspace_zero_tasks_and_task_breakdown(self):
        owner = self._user("wo@t.edu", "wo_u", "REG-WO", name="WorkOwner")
        mem = self._user("wm@t.edu", "wm_u", "REG-WM", name="WorkMember")
        pid = self._project(owner, "WS Project", max_members=3)
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'Frontend Dev')", (pid, mem))

        self._login("wo@t.edu")
        ws_empty = html_lib.unescape(self.client.get(f"/projects/{pid}/workspace").get_data(as_text=True))
        # Must NOT show 100% when 0 tasks exist
        self.assertIn("0 of 0 Tasks Completed (0%)", ws_empty)
        self.assertIn("1 open slot", ws_empty)

        db.execute("INSERT INTO tasks (project_id, title, assigned_to, status, created_by) VALUES (%s, 'T1', %s, 'to_do', %s)", (pid, mem, owner))
        db.execute("INSERT INTO tasks (project_id, title, assigned_to, status, created_by) VALUES (%s, 'T2', %s, 'in_progress', %s)", (pid, mem, owner))
        db.execute("INSERT INTO tasks (project_id, title, assigned_to, status, created_by) VALUES (%s, 'T3', %s, 'completed', %s)", (pid, owner, owner))

        ws_full = html_lib.unescape(self.client.get(f"/projects/{pid}/workspace").get_data(as_text=True))
        self.assertIn("1 of 3 Tasks Completed (33%)", ws_full)
        self.assertIn("To Do: 1", ws_full)
        self.assertIn("In Progress: 1", ws_full)
        self.assertIn("Completed: 1", ws_full)

    # Problem F: Admin Dashboard summaries, student search, MySQL datetime compatibility
    def test_05_admin_dashboard_summaries_and_datetime_safety(self):
        adm = self._user("adm@t.edu", "adm_u", "ADM-1", role="admin")
        self._user("p1@t.edu", "p1_u", "REG-P1", status="pending")
        self._user("r1@t.edu", "r1_u", "REG-R1", status="rejected")
        a1 = self._user("a1@t.edu", "a1_u", "REG-A1", status="approved")
        self._project(a1, "Open Proj", status="open")
        self._project(a1, "Closed Proj", status="closed")

        self._login("adm@t.edu", path="/admin/login")
        html = html_lib.unescape(self.client.get("/admin/dashboard?status=all").get_data(as_text=True))
        self.assertIn("3 total requests", html)
        self.assertIn("1 Approved", html)
        self.assertIn("1 Rejected", html)
        self.assertIn("1 Open for Teammates", html)
        self.assertIn("1 Closed", html)
        self.assertIn("studentRequestSearchInput", html)

    # Notifications: read/unread + ownership check
    def test_06_notifications_mark_read_and_ownership(self):
        u1 = self._user("n1@t.edu", "n1_u", "REG-N1")
        u2 = self._user("n2@t.edu", "n2_u", "REG-N2")
        nid1 = db.execute("INSERT INTO notifications (user_id, message, is_read) VALUES (%s, 'First alert', 0)", (u1,))
        nid2 = db.execute("INSERT INTO notifications (user_id, message, is_read) VALUES (%s, 'Second alert', 0)", (u1,))
        nid_other = db.execute("INSERT INTO notifications (user_id, message, is_read) VALUES (%s, 'Other alert', 0)", (u2,))

        self._login("n1@t.edu")
        dash = html_lib.unescape(self.client.get("/student/dashboard").get_data(as_text=True))
        self.assertIn("2 Unread", dash)

        # Cannot mark another student's notification read
        self.assertEqual(self.client.post(f"/notifications/{nid_other}/read", data={"csrf_token": self._csrf()}).status_code, 403)

        # Mark single notification read
        self.assertEqual(self.client.post(f"/notifications/{nid1}/read", data={"csrf_token": self._csrf()}).status_code, 302)
        self.assertEqual(db.query_one("SELECT is_read FROM notifications WHERE id = %s", (nid1,))["is_read"], 1)
        self.assertEqual(db.query_one("SELECT is_read FROM notifications WHERE id = %s", (nid2,))["is_read"], 0)

        # Mark all read
        self.assertEqual(self.client.post("/notifications/read-all", data={"csrf_token": self._csrf()}).status_code, 302)
        self.assertEqual(db.query_one("SELECT COUNT(*) as c FROM notifications WHERE user_id = %s AND is_read = 0", (u1,))["c"], 0)
        # Other user's notification remains untouched
        self.assertEqual(db.query_one("SELECT is_read FROM notifications WHERE id = %s", (nid_other,))["is_read"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
