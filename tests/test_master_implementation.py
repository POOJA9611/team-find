"""
Isolated end-to-end verification suite for the Master Implementation requirements.
ALWAYS runs against a fresh temporary SQLite file and NEVER touches the live database.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from werkzeug.security import generate_password_hash
from config import Config
from db import db
import app as app_module
from app import app
import seed_real_data

TEST_CSRF = "master_impl_csrf_token_999"


class TestMasterImplementation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_is_mysql = db.is_mysql
        cls._orig_engine = db.active_engine
        cls._orig_sqlite = Config.SQLITE_PATH
        cls._tmpdir = tempfile.mkdtemp(prefix="spf_master_test_")
        cls._test_sqlite = os.path.join(cls._tmpdir, "test_master.sqlite")

        db.is_mysql = False
        db.active_engine = "sqlite"
        Config.SQLITE_PATH = cls._test_sqlite
        db._init_sqlite()
        app.config["TESTING"] = True

        # Seed isolated test fixtures using the controlled loader (never real student identities)
        cls.pw = "TestPass@2026"
        pw_hash = generate_password_hash(cls.pw)

        cls.admin_id = db.execute(
            "INSERT INTO users (email, username, password_hash, role, status, email_verified) VALUES (%s, %s, %s, 'admin', 'approved', 1)",
            ("admin.test@local.invalid", "admin_test", pw_hash),
        )

        # Create 5 approved, 1 pending, 1 rejected test users
        cls.students = {}
        specs = [
            ("owner1", "owner1@local.invalid", "U18TEST0001", "approved", 1, ["Python", "Flask", "MySQL", "HTML", "CSS", "JavaScript"]),
            ("dev2", "dev2@local.invalid", "U18TEST0002", "approved", 1, ["Python", "Flask", "MySQL", "JavaScript"]),
            ("data3", "data3@local.invalid", "U18TEST0003", "approved", 1, ["Python", "Pandas", "MySQL", "Data Analysis"]),
            ("sec4", "sec4@local.invalid", "U18TEST0004", "approved", 1, ["Python", "Authentication", "Cryptography"]),
            ("ui5", "ui5@local.invalid", "U18TEST0005", "approved", 1, ["HTML", "CSS", "UI Design", "Figma"]),
            ("pend6", "pend6@local.invalid", "U18TEST0006", "pending", 1, ["Python", "Git"]),
            ("rej7", "rej7@local.invalid", "U18TEST0007", "rejected", 1, ["Java"]),
        ]
        for uname, email, reg, status, verified, skills in specs:
            uid = db.execute(
                "INSERT INTO users (email, username, register_number, password_hash, role, status, email_verified) VALUES (%s, %s, %s, %s, 'student', %s, %s)",
                (email, uname, reg, pw_hash, status, verified),
            )
            db.execute(
                "INSERT INTO student_profiles (user_id, name, department, semester, section, bio, interests) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (uid, f"Student {uname}", "BCA", 6, "A", "Test bio", "Web Development"),
            )
            for sk in skills:
                db.execute("INSERT INTO student_skills (user_id, skill_name) VALUES (%s, %s)", (uid, sk))
            cls.students[uname] = {"id": uid, "email": email, "reg": reg}

        # Create 2 projects owned by different students
        cls.proj1_id = db.execute(
            "INSERT INTO projects (owner_id, title, domain, description, max_members, status) VALUES (%s, %s, %s, %s, 3, 'open')",
            (
                cls.students["owner1"]["id"],
                "Smart Campus Resource Management System",
                "Web Development",
                "Centralized booking platform for college labs, halls, and equipment.",
            ),
        )
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'owner')", (cls.proj1_id, cls.students["owner1"]["id"]))
        for sk in ["Python", "Flask", "MySQL", "HTML", "CSS", "JavaScript"]:
            db.execute("INSERT INTO project_required_skills (project_id, skill_name) VALUES (%s, %s)", (cls.proj1_id, sk))

        cls.proj2_id = db.execute(
            "INSERT INTO projects (owner_id, title, domain, description, max_members, status) VALUES (%s, %s, %s, %s, 3, 'open')",
            (
                cls.students["data3"]["id"],
                "Student Attendance and Academic Analytics System",
                "Data Analytics",
                "Analytics system to track attendance risks and performance trends.",
            ),
        )
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'owner')", (cls.proj2_id, cls.students["data3"]["id"]))
        for sk in ["Python", "Pandas", "MySQL", "Data Analysis", "Visualization"]:
            db.execute("INSERT INTO project_required_skills (project_id, skill_name) VALUES (%s, %s)", (cls.proj2_id, sk))

    @classmethod
    def tearDownClass(cls):
        db.is_mysql = cls._orig_is_mysql
        db.active_engine = cls._orig_engine
        Config.SQLITE_PATH = cls._orig_sqlite
        shutil.rmtree(cls._tmpdir, ignore_errors=True)

    def setUp(self):
        app_module._RATE_LIMIT_STORE.clear()

    def _login(self, client, email, password, path="/login"):
        with client.session_transaction() as sess:
            sess["csrf_token"] = TEST_CSRF
        return client.post(
            path,
            data={"identifier": email, "email": email, "password": password, "csrf_token": TEST_CSRF},
            follow_redirects=True,
        )

    def _csrf(self, client):
        with client.session_transaction() as sess:
            if "csrf_token" not in sess:
                sess["csrf_token"] = TEST_CSRF
            return sess["csrf_token"]

    def test_01_login_restrictions_and_admin_approval(self):
        # Pending blocked
        c_pend = app.test_client()
        r = self._login(c_pend, self.students["pend6"]["email"], self.pw)
        self.assertIn("awaiting Admin approval", r.get_data(as_text=True))

        # Rejected blocked
        c_rej = app.test_client()
        r = self._login(c_rej, self.students["rej7"]["email"], self.pw)
        self.assertIn("rejected by the Admin", r.get_data(as_text=True))

        # Admin approves pending student
        c_admin = app.test_client()
        r = self._login(c_admin, "admin.test@local.invalid", self.pw, path="/admin/login")
        self.assertIn("Administrator Executive Dashboard", r.get_data(as_text=True))
        r_app = c_admin.post(
            f"/admin/accounts/{self.students['pend6']['id']}/decide",
            data={"decision": "approve", "current_filter": "pending", "csrf_token": self._csrf(c_admin)},
            follow_redirects=True,
        )
        self.assertEqual(r_app.status_code, 200)
        self.assertEqual(db.query_one("SELECT status FROM users WHERE id = %s", (self.students["pend6"]["id"],))["status"], "approved")

        # Approved student can now sign in
        r_ok = self._login(c_pend, self.students["pend6"]["email"], self.pw)
        self.assertIn("Student pend6", r_ok.get_data(as_text=True))

    def test_02_explore_excludes_own_projects_at_backend_level(self):
        c_owner = app.test_client()
        self._login(c_owner, self.students["owner1"]["email"], self.pw)
        html = c_owner.get("/explore").get_data(as_text=True)
        # Must NOT show owner1's own project, MUST show data3's project
        self.assertNotIn("Smart Campus Resource Management System", html)
        self.assertIn("Student Attendance and Academic Analytics System", html)

        # Applying to own project directly via POST must be blocked
        r_self_apply = c_owner.post(
            f"/projects/{self.proj1_id}/apply",
            data={"message": "Trying self apply", "csrf_token": self._csrf(c_owner)},
            follow_redirects=True,
        )
        self.assertIn("cannot apply to join your own project", r_self_apply.get_data(as_text=True))

    def test_03_application_workflow_and_duplicate_prevention(self):
        c_dev = app.test_client()
        self._login(c_dev, self.students["dev2"]["email"], self.pw)

        r1 = c_dev.post(
            f"/projects/{self.proj1_id}/apply",
            data={"message": "Excited to contribute Flask APIs!", "csrf_token": self._csrf(c_dev)},
            follow_redirects=True,
        )
        self.assertIn("submitted successfully", r1.get_data(as_text=True))

        # Duplicate application blocked
        r2 = c_dev.post(
            f"/projects/{self.proj1_id}/apply",
            data={"message": "Duplicate apply", "csrf_token": self._csrf(c_dev)},
            follow_redirects=True,
        )
        self.assertIn("already have a pending application", r2.get_data(as_text=True))

        # Owner accepts application
        app_row = db.query_one(
            "SELECT id FROM project_applications WHERE project_id = %s AND applicant_id = %s",
            (self.proj1_id, self.students["dev2"]["id"]),
        )
        c_owner = app.test_client()
        self._login(c_owner, self.students["owner1"]["email"], self.pw)
        r_acc = c_owner.post(
            f"/applications/{app_row['id']}/decide",
            data={"action": "accept", "csrf_token": self._csrf(c_owner)},
            follow_redirects=True,
        )
        self.assertIn("Application accepted", r_acc.get_data(as_text=True))

        # Existing member cannot re-apply
        r3 = c_dev.post(
            f"/projects/{self.proj1_id}/apply",
            data={"message": "Re-apply as member", "csrf_token": self._csrf(c_dev)},
            follow_redirects=True,
        )
        self.assertIn("already a member", r3.get_data(as_text=True))

    def test_04_find_teammates_invitations_workspace_tasks(self):
        c_owner = app.test_client()
        self._login(c_owner, self.students["owner1"]["email"], self.pw)

        ft_html = c_owner.get(f"/projects/{self.proj1_id}/find-teammates").get_data(as_text=True)
        # Candidate roster section excludes owner1 and already-accepted dev2; shows ui5 with match %
        cand_section = ft_html.split('id="candidatesList"', 1)[1]
        self.assertNotIn("Student owner1", cand_section)
        self.assertNotIn("Student dev2", cand_section)
        self.assertIn("Student ui5", cand_section)
        self.assertIn("Missing Skills", cand_section)

        # Invite ui5 (capacity is 3: owner1 + dev2 + ui5 = 3)
        r_inv = c_owner.post(
            f"/projects/{self.proj1_id}/invite",
            data={"recipient_id": self.students["ui5"]["id"], "message": "Join for UI work!", "csrf_token": self._csrf(c_owner)},
            follow_redirects=True,
        )
        self.assertIn("Invitation successfully sent", r_inv.get_data(as_text=True))

        # Duplicate invite blocked
        r_dup = c_owner.post(
            f"/projects/{self.proj1_id}/invite",
            data={"recipient_id": self.students["ui5"]["id"], "message": "Dup!", "csrf_token": self._csrf(c_owner)},
            follow_redirects=True,
        )
        self.assertIn("pending invitation already exists", r_dup.get_data(as_text=True))

        # Invite sec4 as pending (to verify Admin dashboard pending_invitations stat)
        c_owner.post(
            f"/projects/{self.proj1_id}/invite",
            data={"recipient_id": self.students["sec4"]["id"], "message": "Backup security help!", "csrf_token": self._csrf(c_owner)},
            follow_redirects=True,
        )

        # ui5 accepts invitation -> team now at capacity (3/3)
        inv_ui = db.query_one(
            "SELECT id FROM invitations WHERE project_id = %s AND recipient_id = %s",
            (self.proj1_id, self.students["ui5"]["id"]),
        )
        c_ui = app.test_client()
        self._login(c_ui, self.students["ui5"]["email"], self.pw)
        r_ok = c_ui.post(
            f"/invitations/{inv_ui['id']}/respond",
            data={"action": "accept", "csrf_token": self._csrf(c_ui)},
            follow_redirects=True,
        )
        self.assertIn("You have joined", r_ok.get_data(as_text=True))

        # Capacity enforced: sec4 accepting must fail
        inv_sec = db.query_one(
            "SELECT id FROM invitations WHERE project_id = %s AND recipient_id = %s",
            (self.proj1_id, self.students["sec4"]["id"]),
        )
        c_sec = app.test_client()
        self._login(c_sec, self.students["sec4"]["email"], self.pw)
        r_full = c_sec.post(
            f"/invitations/{inv_sec['id']}/respond",
            data={"action": "accept", "csrf_token": self._csrf(c_sec)},
            follow_redirects=True,
        )
        self.assertIn("maximum capacity", r_full.get_data(as_text=True))

        # Workspace + task creation & status progress
        c_owner.post(
            f"/projects/{self.proj1_id}/tasks/create",
            data={
                "title": "Build Booking UI",
                "assigned_to": self.students["ui5"]["id"],
                "status": "to_do",
                "priority": "high",
                "csrf_token": self._csrf(c_owner),
            },
            follow_redirects=True,
        )
        task = db.query_one("SELECT id FROM tasks WHERE project_id = %s AND title = %s", (self.proj1_id, "Build Booking UI"))
        self.assertIsNotNone(task)
        c_ui.post(
            f"/tasks/{task['id']}/status",
            data={"status": "completed", "csrf_token": self._csrf(c_ui)},
            follow_redirects=True,
        )
        ws_html = c_ui.get(f"/projects/{self.proj1_id}/workspace").get_data(as_text=True)
        self.assertIn("100%", ws_html)

    def test_05_admin_dashboard_live_stats_and_persistence(self):
        c_admin = app.test_client()
        self._login(c_admin, "admin.test@local.invalid", self.pw, path="/admin/login")
        html = c_admin.get("/admin/dashboard").get_data(as_text=True)
        self.assertIn("Project Applications", html)
        self.assertIn("Team Memberships", html)
        self.assertIn("Pending Invitations", html)
        self.assertIn("Recent Project Activity", html)
        self.assertIn("2 Creators", html)

        # Simulate DB restart check (fresh connection directly via sqlite3)
        import sqlite3
        conn = sqlite3.connect(self._test_sqlite)
        cur = conn.cursor()
        self.assertEqual(cur.execute("SELECT COUNT(*) FROM projects").fetchone()[0], 2)
        self.assertEqual(cur.execute("SELECT COUNT(*) FROM tasks WHERE status='completed'").fetchone()[0], 1)
        self.assertEqual(cur.execute("SELECT COUNT(*) FROM team_members WHERE project_id=?", (self.proj1_id,)).fetchone()[0], 3)
        conn.close()

    def test_06_seed_real_data_validation_and_idempotency(self):
        # Default template MUST fail validation because 5 names, 4 USNs, and 24 emails are missing
        tmpl = seed_real_data.build_template_manifest()
        errs = seed_real_data.validate_manifest(tmpl, allow_partial=False)
        self.assertGreater(len(errs), 20)

        # Admin email collision detected cleanly without overwriting admin
        manifest_path = os.path.join(self._tmpdir, "conflict.json")
        conflict_manifest = {
            "students": [
                {
                    "name": "Pooja Test",
                    "register_number": "U18GH24S9999",
                    "email": "admin.test@local.invalid",
                    "department": "BCA",
                    "semester": 6,
                    "section": "A",
                    "skills": ["Python", "Flask"],
                    "status": "approved",
                }
            ],
            "projects": [],
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(conflict_manifest, f)
        res = seed_real_data.apply_manifest(manifest_path, dry_run=True, allow_partial=True)
        self.assertFalse(res["ok"])
        self.assertTrue(any("admin" in e.lower() for e in res["errors"]))

        # Partial clean apply is idempotent across re-runs
        clean_path = os.path.join(self._tmpdir, "clean.json")
        clean_manifest = {
            "students": [
                {
                    "name": "Clean Student",
                    "register_number": "U18GH24S9901",
                    "email": "clean.student@local.invalid",
                    "department": "BCA",
                    "semester": 6,
                    "section": "A",
                    "skills": ["py", "flask", "MySQL"],
                    "status": "approved",
                }
            ],
            "projects": [
                {
                    "title": "Clean Test Project",
                    "domain": "Web Development",
                    "description": "Idempotent verification project.",
                    "max_members": 4,
                    "status": "open",
                    "required_skills": ["Python", "Flask", "MySQL"],
                    "owner_register_number": "U18GH24S9901",
                }
            ],
        }
        with open(clean_path, "w", encoding="utf-8") as f:
            json.dump(clean_manifest, f)

        r1 = seed_real_data.apply_manifest(clean_path, dry_run=False, allow_partial=True, default_password="TempPassword@1")
        self.assertTrue(r1["ok"])
        self.assertEqual(r1["summary"]["students_inserted"], 1)
        self.assertEqual(r1["summary"]["projects_inserted"], 1)

        r2 = seed_real_data.apply_manifest(clean_path, dry_run=False, allow_partial=True, default_password="TempPassword@1")
        self.assertTrue(r2["ok"])
        self.assertEqual(r2["summary"]["students_inserted"], 0)
        self.assertEqual(r2["summary"]["students_skipped"], 1)
        self.assertEqual(r2["summary"]["projects_inserted"], 0)
        self.assertEqual(r2["summary"]["projects_skipped"], 1)


if __name__ == "__main__":
    unittest.main()
