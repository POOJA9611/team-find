"""
Focused regression tests for all strict bug fixes, security fixes,
transaction safety, concurrency enforcement, Smart Match accuracy,
originality enhancement relevance, and database reliability.

Runs against an isolated temporary SQLite file so the application's
existing database records are never modified or deleted.
"""
import importlib
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import config as config_module
from config import Config, _load_secret_key
from db import DatabaseManager, db
import app as app_module
from app import app, calculate_skill_match, generate_idea_enhancements, normalize_skill
from seed_admin import setup_admin
from werkzeug.security import check_password_hash, generate_password_hash

TEST_CSRF = "regression_csrf_token_2026"


class TestBugFixesRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.mkdtemp(prefix="spf_regtest_")
        cls._orig_sqlite_path = Config.SQLITE_PATH
        cls._orig_is_mysql = db.is_mysql
        cls._test_sqlite_path = os.path.join(cls._tmpdir, "test_regression.sqlite")

        # Point app/db cleanly at an isolated temp SQLite database
        Config.SQLITE_PATH = cls._test_sqlite_path
        db.is_mysql = False
        db.active_engine = "sqlite"
        db._init_sqlite()
        app.config["TESTING"] = True

    @classmethod
    def tearDownClass(cls):
        Config.SQLITE_PATH = cls._orig_sqlite_path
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

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _set_csrf(self, client=None):
        c = client or self.client
        with c.session_transaction() as sess:
            sess["csrf_token"] = TEST_CSRF
        return TEST_CSRF

    def _create_user(self, email, username, reg_no, password="Password@1", role="student", status="approved", verified=1, name="Test User", dept="BCA"):
        uid = db.execute(
            """INSERT INTO users (email, username, register_number, password_hash, role, status, email_verified)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (email, username, reg_no, generate_password_hash(password), role, status, verified),
        )
        if role == "student":
            db.execute(
                """INSERT INTO student_profiles (user_id, name, department, semester, section, bio)
                   VALUES (%s, %s, %s, 6, 'A', 'Bio')""",
                (uid, name, dept),
            )
        return uid

    def _login(self, email, password="Password@1", client=None, path="/login"):
        c = client or self.client
        csrf = self._set_csrf(c)
        return c.post(path, data={"email": email, "password": password, "csrf_token": csrf}, follow_redirects=False)

    def _create_project(self, owner_id, title="Team Finder App", desc="Collaborative project management platform for students.", domain="Web Development", max_members=3, status="open", skills=("Python", "Flask")):
        pid = db.execute(
            "INSERT INTO projects (owner_id, title, description, domain, max_members, status) VALUES (%s, %s, %s, %s, %s, %s)",
            (owner_id, title, desc, domain, max_members, status),
        )
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'owner')", (pid, owner_id))
        for sk in skills:
            db.execute("INSERT INTO project_required_skills (project_id, skill_name) VALUES (%s, %s)", (pid, sk))
        return pid

    # ------------------------------------------------------------------
    # FIX 1: Secret key & administrator credential security
    # ------------------------------------------------------------------
    def test_01_secret_key_fails_safely_in_production_when_missing(self):
        with patch.dict(os.environ, {"FLASK_ENV": "production", "SECRET_KEY": ""}, clear=False):
            with self.assertRaises(RuntimeError):
                _load_secret_key()
        with patch.dict(os.environ, {"FLASK_ENV": "production", "SECRET_KEY": "student_finder_super_secret_key_2026"}, clear=False):
            with self.assertRaises(RuntimeError):
                _load_secret_key()
        with patch.dict(os.environ, {"FLASK_ENV": "development", "SECRET_KEY": ""}, clear=False):
            k1 = _load_secret_key()
            k2 = _load_secret_key()
            self.assertGreaterEqual(len(k1), 32)
            self.assertNotEqual(k1, k2)
            self.assertNotEqual(k1, "student_finder_super_secret_key_2026")

    def test_02_setup_admin_preserves_existing_password_and_allows_explicit_reset(self):
        ok = setup_admin(email="secadmin@college.edu", password="InitialStrong@Password1")
        self.assertTrue(ok)
        row1 = db.query_one("SELECT password_hash, role FROM users WHERE email = 'secadmin@college.edu'")
        self.assertIsNotNone(row1)
        self.assertEqual(row1["role"], "admin")
        self.assertTrue(check_password_hash(row1["password_hash"], "InitialStrong@Password1"))

        # Running again WITHOUT reset_password must NOT overwrite existing password
        ok2 = setup_admin(email="secadmin@college.edu", password="Different@Password2", reset_password=False)
        self.assertTrue(ok2)
        row2 = db.query_one("SELECT password_hash FROM users WHERE email = 'secadmin@college.edu'")
        self.assertTrue(check_password_hash(row2["password_hash"], "InitialStrong@Password1"))
        self.assertFalse(check_password_hash(row2["password_hash"], "Different@Password2"))

        # Explicit reset_password=True updates it safely
        ok3 = setup_admin(email="secadmin@college.edu", password="Reset@Password3", reset_password=True)
        self.assertTrue(ok3)
        row3 = db.query_one("SELECT password_hash FROM users WHERE email = 'secadmin@college.edu'")
        self.assertTrue(check_password_hash(row3["password_hash"], "Reset@Password3"))

    def test_03_setup_admin_no_hardcoded_fallback_when_env_missing(self):
        with patch.dict(os.environ, {"ADMIN_EMAIL": "", "ADMIN_PASSWORD": ""}, clear=False):
            ok = setup_admin()
            self.assertFalse(ok)
            self.assertEqual(db.query_one("SELECT COUNT(*) as c FROM users WHERE role='admin'")["c"], 0)

    def test_04_admin_and_student_session_isolation(self):
        self._create_user("adm@test.edu", "adm_test", "ADM-1", "AdminPass@123", role="admin")
        self._create_user("stu@test.edu", "stu_test", "REG-1", "StudentPass@123", role="student")

        # Admin login -> cannot access student dashboard
        res_adm = self._login("adm@test.edu", "AdminPass@123", path="/admin/login")
        self.assertEqual(res_adm.status_code, 302)
        self.assertIn("/admin/dashboard", res_adm.headers["Location"])
        self.assertEqual(self.client.get("/student/dashboard").status_code, 302)

        # Switching to student clears admin session
        res_stu = self._login("stu@test.edu", "StudentPass@123", path="/login")
        self.assertEqual(res_stu.status_code, 302)
        self.assertIn("/student/dashboard", res_stu.headers["Location"])
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get("role"), "student")
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 302)

    # ------------------------------------------------------------------
    # FIX 2: Originality checker relevant enhancement suggestions
    # ------------------------------------------------------------------
    def test_05_originality_enhancements_relevant_and_no_unrelated_domains(self):
        res = generate_idea_enhancements(
            "Online Student Attendance System",
            "Track classroom roll-call with Python Flask and MySQL database reports.",
            college_matches=[{
                "id": 1,
                "title": "Classroom Attendance Tracker",
                "description": "Track classroom roll-call and student attendance percentage with Flask and MySQL.",
                "score": 62,
                "level": "Moderate Similarity",
            }],
            external_matches=[{"title": "AttendApp", "language": "Python", "url": "https://example.com"}],
        )
        # Verify exact contract keys preserved
        for key in ("unique_features", "revised_title", "revised_description", "differentiators", "differentiation_explanation"):
            self.assertIn(key, res)

        blob = str(res).lower()
        # No unrelated hardcoded domain buzzwords
        for forbidden in ("geofencing", "bluetooth beacon", "buddy punching", "blind evaluation", "ats parsing", "floorplan", "multilingual ui localization", "offline-first"):
            self.assertNotIn(forbidden, blob)
        # Must reference actual matched project and detected skills
        self.assertIn("classroom attendance tracker", blob)
        self.assertIn("python", blob)
        self.assertIn("flask", blob)
        self.assertIn("mysql", blob)
        self.assertIn("does not guarantee originality", blob)

        # Deterministic output (not random)
        res2 = generate_idea_enhancements(
            "Online Student Attendance System",
            "Track classroom roll-call with Python Flask and MySQL database reports.",
            college_matches=[{
                "id": 1,
                "title": "Classroom Attendance Tracker",
                "description": "Track classroom roll-call and student attendance percentage with Flask and MySQL.",
                "score": 62,
                "level": "Moderate Similarity",
            }],
            external_matches=[{"title": "AttendApp", "language": "Python", "url": "https://example.com"}],
        )
        self.assertEqual(res, res2)

    def test_06_originality_enhancements_insufficient_input_fallback(self):
        res = generate_idea_enhancements("Hi", "Short.", [], [])
        self.assertIn("Provide More Project Details", res["unique_features"][0]["feature"])
        self.assertIn("Not enough project detail", res["revised_description"])

    def test_07_originality_route_empty_input_and_github_failure(self):
        self._create_user("orig@test.edu", "orig_test", "REG-ORIG1")
        self._login("orig@test.edu")
        csrf = self._set_csrf()

        # Too-short title rejected safely
        r_short = self.client.post("/originality", data={"title": "ab", "description": "Valid longer description here.", "csrf_token": csrf})
        self.assertIn("at least 3 characters", r_short.get_data(as_text=True))

        # External GitHub API failure handled gracefully without leaking exception details
        with patch("app.urllib.request.urlopen", side_effect=OSError("raw socket secret failure")):
            r_ext_fail = self.client.post("/originality", data={
                "title": "Smart Team Task Tracker",
                "description": "A Flask and MySQL application for student project team collaboration and progress tracking.",
                "csrf_token": csrf,
            })
            html = r_ext_fail.get_data(as_text=True)
            self.assertEqual(r_ext_fail.status_code, 200)
            self.assertIn("Case E", html)
            self.assertNotIn("raw socket secret failure", html)

    # ------------------------------------------------------------------
    # FIX 3: Task management authorization
    # ------------------------------------------------------------------
    def test_08_task_authorization_owner_vs_member_vs_other_team(self):
        owner_id = self._create_user("owner@t.edu", "owner_t", "REG-O1", name="Owner")
        m1_id = self._create_user("m1@t.edu", "m1_t", "REG-M1", name="Member One")
        m2_id = self._create_user("m2@t.edu", "m2_t", "REG-M2", name="Member Two")
        outsider_id = self._create_user("out@t.edu", "out_t", "REG-OUT", name="Outsider")

        pid = self._create_project(owner_id)
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'member')", (pid, m1_id))
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'member')", (pid, m2_id))

        # Owner creates a task assigned to Member 1 -> allowed
        c_owner = app.test_client()
        self._login("owner@t.edu", client=c_owner)
        r_create_ok = c_owner.post(f"/projects/{pid}/tasks/create", data={
            "title": "Build API", "assigned_to": str(m1_id), "status": "to_do", "csrf_token": self._set_csrf(c_owner)
        }, follow_redirects=False)
        self.assertEqual(r_create_ok.status_code, 302)
        task = db.query_one("SELECT * FROM tasks WHERE project_id = %s AND title = 'Build API'", (pid,))
        self.assertIsNotNone(task)

        # Member 1 tries to create task -> 403 Forbidden
        c_m1 = app.test_client()
        self._login("m1@t.edu", client=c_m1)
        r_m1_create = c_m1.post(f"/projects/{pid}/tasks/create", data={
            "title": "Unauthorized Task", "status": "to_do", "csrf_token": self._set_csrf(c_m1)
        })
        self.assertEqual(r_m1_create.status_code, 403)
        self.assertIsNone(db.query_one("SELECT id FROM tasks WHERE title = 'Unauthorized Task'"))

        # Member 1 updates their OWN assigned task -> allowed
        r_m1_upd = c_m1.post(f"/tasks/{task['id']}/status", data={"status": "in_progress", "csrf_token": self._set_csrf(c_m1)})
        self.assertEqual(r_m1_upd.status_code, 302)
        self.assertEqual(db.query_one("SELECT status FROM tasks WHERE id = %s", (task["id"],))["status"], "in_progress")

        # Member 2 tries to update Member 1's task -> 403 Forbidden
        c_m2 = app.test_client()
        self._login("m2@t.edu", client=c_m2)
        r_m2_upd = c_m2.post(f"/tasks/{task['id']}/status", data={"status": "completed", "csrf_token": self._set_csrf(c_m2)})
        self.assertEqual(r_m2_upd.status_code, 403)
        self.assertEqual(db.query_one("SELECT status FROM tasks WHERE id = %s", (task["id"],))["status"], "in_progress")

        # Outsider (another team / non-member) tries to create or update -> 403 Forbidden
        c_out = app.test_client()
        self._login("out@t.edu", client=c_out)
        self.assertEqual(c_out.post(f"/projects/{pid}/tasks/create", data={"title": "Cross", "csrf_token": self._set_csrf(c_out)}).status_code, 403)
        self.assertEqual(c_out.post(f"/tasks/{task['id']}/status", data={"status": "completed", "csrf_token": self._set_csrf(c_out)}).status_code, 403)

        # Workspace UI hides Add New Task form for non-owners
        ws_m1 = c_m1.get(f"/projects/{pid}/workspace").get_data(as_text=True)
        self.assertNotIn("Add New Task", ws_m1)
        ws_owner = c_owner.get(f"/projects/{pid}/workspace").get_data(as_text=True)
        self.assertIn("Add New Task", ws_owner)

        # Owner can update any team task -> allowed
        r_own_upd = c_owner.post(f"/tasks/{task['id']}/status", data={"status": "completed", "csrf_token": self._set_csrf(c_owner)})
        self.assertEqual(r_own_upd.status_code, 302)
        self.assertEqual(db.query_one("SELECT status FROM tasks WHERE id = %s", (task["id"],))["status"], "completed")

    # ------------------------------------------------------------------
    # FIX 4: Student registration transaction rollback
    # ------------------------------------------------------------------
    def test_09_registration_profile_failure_rolls_back_user_record(self):
        csrf = self._set_csrf()
        orig_tx = db.transaction

        class FailingProfileTx:
            def __init__(self, inner):
                self._inner = inner

            def execute(self, sql, params=None):
                if "INSERT INTO student_profiles" in sql:
                    raise RuntimeError("Simulated profile insert failure")
                return self._inner.execute(sql, params)

            def query_one(self, sql, params=None):
                return self._inner.query_one(sql, params)

            def query_all(self, sql, params=None):
                return self._inner.query_all(sql, params)

        from contextlib import contextmanager

        @contextmanager
        def wrapped_tx():
            with orig_tx() as tx:
                yield FailingProfileTx(tx)

        with patch.object(db, "transaction", wrapped_tx):
            res = self.client.post("/register", data={
                "name": "Rollback Student",
                "email": "rollback@student.edu",
                "username": "rollback_stu",
                "register_number": "REG-RB001",
                "password": "Password@123",
                "confirm_password": "Password@123",
                "department": "BCA",
                "semester": "6",
                "csrf_token": csrf,
            })
            self.assertIn("An error occurred while saving your registration request", res.get_data(as_text=True))

        # No orphaned user or profile row may exist
        self.assertIsNone(db.query_one("SELECT id FROM users WHERE email = 'rollback@student.edu'"))
        self.assertIsNone(db.query_one("SELECT id FROM student_profiles WHERE name = 'Rollback Student'"))

    # ------------------------------------------------------------------
    # FIX 5: Project creation transaction rollback
    # ------------------------------------------------------------------
    def test_10_project_creation_rolls_back_on_partial_failure(self):
        owner_id = self._create_user("projowner@t.edu", "proj_owner", "REG-PO1")
        self._login("projowner@t.edu")
        csrf = self._set_csrf()
        orig_tx = db.transaction

        class FailingSkillTx:
            def __init__(self, inner):
                self._inner = inner

            def execute(self, sql, params=None):
                if "INSERT INTO project_required_skills" in sql:
                    raise RuntimeError("Simulated skill insert failure")
                return self._inner.execute(sql, params)

            def query_one(self, sql, params=None):
                return self._inner.query_one(sql, params)

            def query_all(self, sql, params=None):
                return self._inner.query_all(sql, params)

        from contextlib import contextmanager

        @contextmanager
        def wrapped_tx():
            with orig_tx() as tx:
                yield FailingSkillTx(tx)

        with patch.object(db, "transaction", wrapped_tx):
            res = self.client.post("/projects/create", data={
                "title": "Atomic Rollback Project",
                "description": "This project should roll back completely if skill insertion fails.",
                "domain": "Web Development",
                "max_members": "4",
                "required_skills": "Python, Flask",
                "csrf_token": csrf,
            })
            html = res.get_data(as_text=True)
            self.assertIn("No partial changes were saved", html)
            self.assertNotIn("Simulated skill insert failure", html)

        self.assertIsNone(db.query_one("SELECT id FROM projects WHERE title = 'Atomic Rollback Project'"))
        self.assertEqual(db.query_one("SELECT COUNT(*) as c FROM team_members WHERE student_id = %s", (owner_id,))["c"], 0)

    # ------------------------------------------------------------------
    # FIX 6: Registration-status privacy
    # ------------------------------------------------------------------
    def test_11_check_status_hides_personal_information(self):
        self._create_user(
            "priv@student.edu", "priv_user", "REG-SECRET-999",
            status="pending", verified=0, name="Confidential Student Name", dept="Hidden Computer Science"
        )
        res = self.client.get("/check-status?email=priv@student.edu")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        # Must show status
        self.assertIn("Pending", html)
        self.assertIn("awaiting Admin approval", html)
        # Must NOT expose personal details
        self.assertNotIn("Confidential Student Name", html)
        self.assertNotIn("REG-SECRET-999", html)
        self.assertNotIn("Hidden Computer Science", html)
        self.assertNotIn("priv_user", html)

        # Username lookup must also not reveal email in links
        res_u = self.client.get("/check-status?email=priv_user")
        html_u = res_u.get_data(as_text=True)
        self.assertNotIn("priv@student.edu", html_u)
        self.assertNotIn("Confidential Student Name", html_u)
        self.assertNotIn("REG-SECRET-999", html_u)

    # ------------------------------------------------------------------
    # FIX 7: Database schema initialization error handling
    # ------------------------------------------------------------------
    def test_12_mysql_schema_errors_are_not_silently_ignored(self):
        # Verify comment stripping handles schema.sql header properly
        self.assertEqual(
            DatabaseManager._strip_sql_comments("-- header\n-- line 2\nCREATE DATABASE foo"),
            "CREATE DATABASE foo"
        )

        # Verify _ensure_mysql_schema raises RuntimeError instead of swallowing SQL errors
        mgr = object.__new__(DatabaseManager)
        mgr.is_mysql = True
        mgr.schema_error = None

        fake_cur = MagicMock()
        fake_cur.execute.side_effect = RuntimeError("Syntax error in schema")
        fake_cur.fetchone.return_value = None
        fake_conn = MagicMock()
        fake_conn.__enter__.return_value = fake_conn
        fake_conn.__exit__.return_value = False
        fake_conn.cursor.return_value.__enter__.return_value = fake_cur
        fake_conn.cursor.return_value.__exit__.return_value = False
        mgr.get_connection = MagicMock(return_value=fake_conn)

        with self.assertRaises(RuntimeError):
            mgr._ensure_mysql_schema()
        self.assertIsNotNone(mgr.schema_error)

    # ------------------------------------------------------------------
    # FIX 8: Validate project status during editing
    # ------------------------------------------------------------------
    def test_13_edit_project_rejects_invalid_status_and_shrinking_capacity(self):
        owner_id = self._create_user("editown@t.edu", "edit_own", "REG-EO1")
        m_id = self._create_user("editmem@t.edu", "edit_mem", "REG-EM1")
        pid = self._create_project(owner_id, max_members=3)
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'member')", (pid, m_id))

        self._login("editown@t.edu")
        csrf = self._set_csrf()

        # Invalid status rejected with 400 and DB unchanged
        r_bad = self.client.post(f"/projects/{pid}/edit", data={
            "title": "Team Finder App",
            "description": "Valid longer project description text.",
            "domain": "Web Development",
            "max_members": "3",
            "status": "hacked_status",
            "required_skills": "Python",
            "csrf_token": csrf,
        })
        self.assertEqual(r_bad.status_code, 400)
        self.assertEqual(db.query_one("SELECT status FROM projects WHERE id = %s", (pid,))["status"], "open")

        # Valid status accepted
        r_ok = self.client.post(f"/projects/{pid}/edit", data={
            "title": "Team Finder App",
            "description": "Valid longer project description text.",
            "domain": "Web Development",
            "max_members": "3",
            "status": "closed",
            "required_skills": "Python",
            "csrf_token": csrf,
        })
        self.assertEqual(r_ok.status_code, 302)
        self.assertEqual(db.query_one("SELECT status FROM projects WHERE id = %s", (pid,))["status"], "closed")

        # Cannot shrink max_members below current team count (2)
        r_shrink = self.client.post(f"/projects/{pid}/edit", data={
            "title": "Team Finder App",
            "description": "Valid longer project description text.",
            "domain": "Web Development",
            "max_members": "1",
            "status": "closed",
            "required_skills": "Python",
            "csrf_token": csrf,
        })
        self.assertEqual(r_shrink.status_code, 400)
        self.assertEqual(db.query_one("SELECT max_members FROM projects WHERE id = %s", (pid,))["max_members"], 3)

    # ------------------------------------------------------------------
    # FIX 9: Concurrent team-capacity enforcement
    # ------------------------------------------------------------------
    def test_14_simultaneous_invitation_accepts_never_exceed_capacity(self):
        owner_id = self._create_user("cap_owner@t.edu", "cap_owner", "REG-CO1")
        s1_id = self._create_user("cap_s1@t.edu", "cap_s1", "REG-CS1", name="Student One")
        s2_id = self._create_user("cap_s2@t.edu", "cap_s2", "REG-CS2", name="Student Two")
        # Team capacity = 2 (owner already holds 1 slot, so only 1 slot remains!)
        pid = self._create_project(owner_id, max_members=2)

        inv1 = db.execute("INSERT INTO invitations (project_id, sender_id, recipient_id, message, status) VALUES (%s, %s, %s, 'hi', 'pending')", (pid, owner_id, s1_id))
        inv2 = db.execute("INSERT INTO invitations (project_id, sender_id, recipient_id, message, status) VALUES (%s, %s, %s, 'hi', 'pending')", (pid, owner_id, s2_id))

        barrier = threading.Barrier(2)
        results = []

        def accept(email, inv_id):
            c = app.test_client()
            self._login(email, client=c)
            csrf = self._set_csrf(c)
            barrier.wait()
            r = c.post(f"/invitations/{inv_id}/respond", data={"action": "accept", "csrf_token": csrf}, follow_redirects=True)
            results.append(r.get_data(as_text=True))

        t1 = threading.Thread(target=accept, args=("cap_s1@t.edu", inv1))
        t2 = threading.Thread(target=accept, args=("cap_s2@t.edu", inv2))
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        final_count = db.query_one("SELECT COUNT(*) as c FROM team_members WHERE project_id = %s", (pid,))["c"]
        self.assertEqual(final_count, 2, f"Team capacity exceeded! count={final_count}")
        accepted_invs = db.query_one("SELECT COUNT(*) as c FROM invitations WHERE project_id = %s AND status = 'accepted'", (pid,))["c"]
        self.assertEqual(accepted_invs, 1)

    def test_15_simultaneous_application_accepts_never_exceed_capacity(self):
        owner_id = self._create_user("app_owner@t.edu", "app_owner", "REG-AO1")
        s1_id = self._create_user("app_s1@t.edu", "app_s1", "REG-AS1", name="Applicant One")
        s2_id = self._create_user("app_s2@t.edu", "app_s2", "REG-AS2", name="Applicant Two")
        pid = self._create_project(owner_id, max_members=2)

        a1 = db.execute("INSERT INTO project_applications (project_id, applicant_id, owner_id, message, status) VALUES (%s, %s, %s, 'join', 'pending')", (pid, s1_id, owner_id))
        a2 = db.execute("INSERT INTO project_applications (project_id, applicant_id, owner_id, message, status) VALUES (%s, %s, %s, 'join', 'pending')", (pid, s2_id, owner_id))

        barrier = threading.Barrier(2)

        def decide(app_id):
            c = app.test_client()
            self._login("app_owner@t.edu", client=c)
            csrf = self._set_csrf(c)
            barrier.wait()
            c.post(f"/applications/{app_id}/decide", data={"action": "accept", "csrf_token": csrf}, follow_redirects=True)

        t1 = threading.Thread(target=decide, args=(a1,))
        t2 = threading.Thread(target=decide, args=(a2,))
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        final_count = db.query_one("SELECT COUNT(*) as c FROM team_members WHERE project_id = %s", (pid,))["c"]
        self.assertEqual(final_count, 2, f"Team capacity exceeded via applications! count={final_count}")
        accepted_apps = db.query_one("SELECT COUNT(*) as c FROM project_applications WHERE project_id = %s AND status = 'accepted'", (pid,))["c"]
        self.assertEqual(accepted_apps, 1)

    # ------------------------------------------------------------------
    # Smart Match correctness
    # ------------------------------------------------------------------
    def test_16_smart_match_normalization_aliases_duplicates_and_empty(self):
        # Empty / invalid inputs -> no division by zero
        empty = calculate_skill_match(["", "   ", None], ["Python"])
        self.assertIsNone(empty["match_percentage"])
        self.assertEqual(empty["match_rating"], "N/A")

        # Internal whitespace, casing, aliases, and duplicate required skills
        self.assertEqual(normalize_skill("  fast   api  "), "FastAPI")
        res = calculate_skill_match(
            ["  python ", "PYTHON", "js", "JavaScript", "fast  api", ""],
            ["py", "javascript", "FastAPI"],
        )
        self.assertEqual(res["total_required"], 3)
        self.assertEqual(res["match_percentage"], 100)
        self.assertEqual(res["match_rating"], "Excellent Match")
        self.assertEqual(res["missing_skills"], [])

        # Partial match
        res2 = calculate_skill_match(["Python", "Flask", "MySQL", "Docker"], ["py", "  mysql "])
        self.assertEqual(res2["total_required"], 4)
        self.assertEqual(res2["match_percentage"], 50)
        self.assertEqual(res2["match_rating"], "Partial Match")


if __name__ == "__main__":
    unittest.main(verbosity=2)
