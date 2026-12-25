"""
Comprehensive isolated verification tests for TEAM FINDER improvements.
Uses a temporary SQLite database so existing application data is never modified.
"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import app as app_module
from app import app, calculate_skill_match
from config import Config
from db import db
from werkzeug.security import generate_password_hash

TEST_CSRF = "improvements_test_csrf_2026"


class TestTeamFinderImprovements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.mkdtemp(prefix="tf_imp_")
        cls._orig_sqlite_path = Config.SQLITE_PATH
        cls._orig_is_mysql = db.is_mysql
        cls._test_sqlite_path = os.path.join(cls._tmpdir, "test_improvements.sqlite")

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

    def _set_csrf(self, client=None):
        c = client or self.client
        with c.session_transaction() as sess:
            sess["csrf_token"] = TEST_CSRF
        return TEST_CSRF

    def _create_user(
        self,
        email,
        username,
        reg_no,
        password="Password@1",
        role="student",
        status="approved",
        verified=1,
        name="Test Student",
        dept="Computer Science",
        semester=6,
        section="A",
        interests="Web Development, Databases",
        skills=None,
    ):
        uid = db.execute(
            """INSERT INTO users (email, username, register_number, password_hash, role, status, email_verified)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (email, username, reg_no, generate_password_hash(password), role, status, verified),
        )
        if role == "student":
            db.execute(
                """INSERT INTO student_profiles (user_id, name, department, semester, section, bio, interests)
                   VALUES (%s, %s, %s, %s, %s, 'Student bio', %s)""",
                (uid, name, dept, semester, section, interests),
            )
            for sk in (skills or []):
                db.execute("INSERT INTO student_skills (user_id, skill_name) VALUES (%s, %s)", (uid, sk))
        return uid

    def _login(self, identifier, password="Password@1", client=None, path="/login"):
        c = client or self.client
        csrf = self._set_csrf(c)
        field = "email" if path == "/admin/login" else "identifier"
        return c.post(path, data={field: identifier, "password": password, "csrf_token": csrf}, follow_redirects=False)

    def _create_project(
        self,
        owner_id,
        title="Campus Project Portal",
        desc="A collaborative web platform for academic project discovery and tracking.",
        domain="Web Development",
        max_members=3,
        status="open",
        skills=("Python", "MySQL", "HTML", "CSS", "JavaScript"),
    ):
        pid = db.execute(
            "INSERT INTO projects (owner_id, title, description, domain, max_members, status) VALUES (%s, %s, %s, %s, %s, %s)",
            (owner_id, title, desc, domain, max_members, status),
        )
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'owner')", (pid, owner_id))
        for sk in skills:
            db.execute("INSERT INTO project_required_skills (project_id, skill_name) VALUES (%s, %s)", (pid, sk))
        return pid

    # ------------------------------------------------------------------
    # 1. Authentication & Role/Profile Access Control
    # ------------------------------------------------------------------
    def test_01_auth_role_separation_and_pending_profile_isolation(self):
        self._create_user("adm@college.edu", "adm_main", "ADM-01", "AdminPass@1", role="admin")
        s_ok = self._create_user("s_ok@stu.edu", "s_ok", "REG-OK1", name="Approved Student")
        s_pend = self._create_user("s_pend@stu.edu", "s_pend", "REG-P1", status="pending", verified=1, name="Pending Student")

        # Pending student cannot log in or access protected routes
        r_pend_login = self._login("s_pend@stu.edu")
        self.assertEqual(r_pend_login.status_code, 200)
        self.assertIn("awaiting Admin approval", r_pend_login.get_data(as_text=True))

        # Approved student logs in -> cannot access admin dashboard, cannot view pending student's public profile
        self._login("s_ok@stu.edu")
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 302)
        self.assertEqual(self.client.get(f"/students/{s_pend}").status_code, 404)
        self.assertEqual(self.client.get(f"/students/{s_ok}").status_code, 200)

        # Admin logs in -> cannot access student routes
        c_adm = app.test_client()
        r_adm = self._login("adm@college.edu", "AdminPass@1", client=c_adm, path="/admin/login")
        self.assertEqual(r_adm.status_code, 302)
        self.assertIn("/admin/dashboard", r_adm.headers["Location"])
        self.assertEqual(c_adm.get("/student/dashboard").status_code, 302)

    # ------------------------------------------------------------------
    # 2. Originality Checker & Auditable History (Problems A & G)
    # ------------------------------------------------------------------
    def test_02_originality_history_immediate_display_and_ownership(self):
        s1 = self._create_user("orig1@stu.edu", "orig1", "REG-O1", name="Orig One")
        s2 = self._create_user("orig2@stu.edu", "orig2", "REG-O2", name="Orig Two")
        p1 = self._create_project(
            s1,
            title="Online Student Attendance Tracker",
            desc="Automate classroom roll call and monthly attendance analytics using Python and MySQL.",
        )

        # Student 2 runs originality check (with GitHub mocked cleanly)
        c2 = app.test_client()
        self._login("orig2@stu.edu", client=c2)
        csrf2 = self._set_csrf(c2)

        with patch("app.search_external_projects", return_value=([], None)):
            res = c2.post(
                "/originality",
                data={
                    "title": "Online Student Attendance Tracker",
                    "description": "Automate classroom roll call and monthly attendance analytics in college.",
                    "csrf_token": csrf2,
                },
            )
            html = res.get_data(as_text=True)
            self.assertEqual(res.status_code, 200)
            # Newly submitted check must appear immediately in Originality Check History
            self.assertIn("Originality Check History", html)
            self.assertIn("Online Student Attendance Tracker", html)
            self.assertIn("Similarity", html)
            self.assertIn(f"/projects/{p1}", html)

        chk = db.query_one("SELECT id FROM originality_checks WHERE student_id = %s", (s2,))
        self.assertIsNotNone(chk)

        # Student 2 can view their own report and sees real project domain/owner
        rep_res = c2.get(f"/originality/report/{chk['id']}")
        rep_html = rep_res.get_data(as_text=True)
        self.assertEqual(rep_res.status_code, 200)
        self.assertIn("Web Development", rep_html)
        self.assertIn("Orig One", rep_html)

        # Student 1 cannot view Student 2's originality report -> 403
        c1 = app.test_client()
        self._login("orig1@stu.edu", client=c1)
        self.assertEqual(c1.get(f"/originality/report/{chk['id']}").status_code, 403)

        # Student 2 cannot pass Student 1's project_id to exclude it -> 403
        with patch("app.search_external_projects", return_value=([], None)):
            res_forged_proj = c2.post(
                "/originality",
                data={
                    "title": "Some New Project Idea",
                    "description": "A sufficiently long description for validation checks.",
                    "project_id": str(p1),
                    "csrf_token": self._set_csrf(c2),
                },
            )
            self.assertEqual(res_forged_proj.status_code, 403)

    # ------------------------------------------------------------------
    # 3. Smart Teammate Matching & Cross-Section Discovery (Problems B & C)
    # ------------------------------------------------------------------
    def test_03_smart_matching_explanation_and_cross_section_fields(self):
        owner = self._create_user("lead@stu.edu", "lead_u", "REG-L1", name="Lead Student", skills=["Python"])
        cand = self._create_user(
            "cand@stu.edu",
            "cand_u",
            "REG-C1",
            name="Cross Section Cand",
            dept="BCA",
            semester=5,
            section="C",
            interests="Backend APIs, Database Optimization",
            skills=["Python", "MySQL", "HTML"],
        )
        member = self._create_user("mem@stu.edu", "mem_u", "REG-M1", name="Existing Member", skills=["CSS"])
        past_p = self._create_project(cand, title="Library Catalog System")

        proj = self._create_project(
            owner,
            title="College Team Portal",
            skills=("Python", "MySQL", "HTML", "CSS", "JavaScript"),
        )
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'member')", (proj, member))

        # Formula check: 3 of 5 = 60%
        m = calculate_skill_match(["Python", "MySQL", "HTML", "CSS", "JavaScript"], ["Python", "MySQL", "HTML"])
        self.assertEqual(m["match_percentage"], 60)
        self.assertEqual(m["matched_skills"], ["Python", "MySQL", "HTML"])
        self.assertEqual(m["missing_skills"], ["CSS", "JavaScript"])

        c_lead = app.test_client()
        self._login("lead@stu.edu", client=c_lead)
        res = c_lead.get(f"/projects/{proj}/find-teammates")
        html = res.get_data(as_text=True)
        self.assertEqual(res.status_code, 200)

        # Shows current team members & capacity & remaining open positions
        self.assertIn("Current Team Members (2 / 3)", html)
        self.assertIn("1 open position", html)
        self.assertIn("Existing Member", html)
        # Candidate appears with cross-section details, interests, previous project, matched & missing skills, 60%
        self.assertIn("Cross Section Cand", html)
        self.assertIn("Section C", html)
        self.assertIn("Backend APIs, Database Optimization", html)
        self.assertIn("Library Catalog System", html)
        self.assertIn("60% Matching Accuracy", html)
        # Existing member is excluded from candidate cards
        self.assertNotIn('id="invite-form-' + str(member) + '"', html)

    # ------------------------------------------------------------------
    # 4. Invitations, Applications & Capacity Validation (Problem D)
    # ------------------------------------------------------------------
    def test_04_invitations_applications_capacity_and_non_student_invite_block(self):
        adm = self._create_user("adm2@college.edu", "adm2", "ADM-02", "AdminPass@1", role="admin")
        owner = self._create_user("invown@stu.edu", "invown", "REG-IO1", name="Invite Owner")
        s1 = self._create_user("invs1@stu.edu", "invs1", "REG-IS1", name="Student One")
        s2 = self._create_user("invs2@stu.edu", "invs2", "REG-IS2", name="Student Two")
        proj = self._create_project(owner, max_members=2)

        c_own = app.test_client()
        self._login("invown@stu.edu", client=c_own)
        csrf_own = self._set_csrf(c_own)

        # Cannot invite an admin account
        r_adm_inv = c_own.post(
            f"/projects/{proj}/invite",
            data={"recipient_id": str(adm), "message": "Join", "csrf_token": csrf_own},
            follow_redirects=True,
        )
        self.assertIn("not eligible", r_adm_inv.get_data(as_text=True))
        self.assertIsNone(db.query_one("SELECT id FROM invitations WHERE recipient_id = %s", (adm,)))

        # Invite s1 and s2
        c_own.post(f"/projects/{proj}/invite", data={"recipient_id": str(s1), "message": "Hi s1", "csrf_token": csrf_own})
        c_own.post(f"/projects/{proj}/invite", data={"recipient_id": str(s2), "message": "Hi s2", "csrf_token": csrf_own})

        # Duplicate pending invite blocked
        r_dup = c_own.post(
            f"/projects/{proj}/invite",
            data={"recipient_id": str(s1), "message": "Dup", "csrf_token": csrf_own},
            follow_redirects=True,
        )
        self.assertIn("pending invitation already exists", r_dup.get_data(as_text=True))

        inv1 = db.query_one("SELECT id FROM invitations WHERE recipient_id = %s", (s1,))
        inv2 = db.query_one("SELECT id FROM invitations WHERE recipient_id = %s", (s2,))

        # s1 accepts -> team is now 2/2 (full)
        c_s1 = app.test_client()
        self._login("invs1@stu.edu", client=c_s1)
        r_acc1 = c_s1.post(f"/invitations/{inv1['id']}/respond", data={"action": "accept", "csrf_token": self._set_csrf(c_s1)}, follow_redirects=True)
        self.assertIn("Success! You have joined", r_acc1.get_data(as_text=True))

        # Repeated accept on already-processed invitation blocked
        r_repeat = c_s1.post(f"/invitations/{inv1['id']}/respond", data={"action": "accept", "csrf_token": self._set_csrf(c_s1)}, follow_redirects=True)
        self.assertIn("already been processed", r_repeat.get_data(as_text=True))

        # s2 tries to accept -> blocked by capacity (team size stays 2)
        c_s2 = app.test_client()
        self._login("invs2@stu.edu", client=c_s2)
        r_acc2 = c_s2.post(f"/invitations/{inv2['id']}/respond", data={"action": "accept", "csrf_token": self._set_csrf(c_s2)}, follow_redirects=True)
        self.assertIn("maximum capacity", r_acc2.get_data(as_text=True))
        self.assertEqual(db.query_one("SELECT COUNT(*) as c FROM team_members WHERE project_id = %s", (proj,))["c"], 2)

    # ------------------------------------------------------------------
    # 5. Workspace, Tasks, Deadline Validation & Permissions (Problem E)
    # ------------------------------------------------------------------
    def test_05_workspace_progress_zero_tasks_deadline_validation_and_permissions(self):
        owner = self._create_user("wsown@stu.edu", "wsown", "REG-WO1", name="WS Owner")
        m1 = self._create_user("wsm1@stu.edu", "wsm1", "REG-WM1", name="WS Member 1")
        m2 = self._create_user("wsm2@stu.edu", "wsm2", "REG-WM2", name="WS Member 2")
        outsider = self._create_user("wsout@stu.edu", "wsout", "REG-WOUT", name="WS Outsider")

        proj = self._create_project(owner, max_members=4)
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'member')", (proj, m1))
        db.execute("INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'member')", (proj, m2))

        c_own = app.test_client()
        self._login("wsown@stu.edu", client=c_own)

        # Zero tasks -> displays 0% (never 100%)
        ws0 = c_own.get(f"/projects/{proj}/workspace").get_data(as_text=True)
        self.assertIn("0 of 0 Tasks Completed (0%)", ws0)

        # Invalid deadline rejected cleanly
        r_bad_date = c_own.post(
            f"/projects/{proj}/tasks/create",
            data={"title": "Bad Date Task", "deadline": "not-a-date", "status": "to_do", "csrf_token": self._set_csrf(c_own)},
            follow_redirects=True,
        )
        self.assertIn("YYYY-MM-DD", r_bad_date.get_data(as_text=True))
        self.assertIsNone(db.query_one("SELECT id FROM tasks WHERE title = 'Bad Date Task'"))

        # Valid tasks created (1 assigned to m1, 1 assigned to m2)
        csrf_own = self._set_csrf(c_own)
        c_own.post(
            f"/projects/{proj}/tasks/create",
            data={"title": "Task A", "assigned_to": str(m1), "priority": "high", "deadline": "2026-12-30", "status": "to_do", "csrf_token": csrf_own},
        )
        c_own.post(
            f"/projects/{proj}/tasks/create",
            data={"title": "Task B", "assigned_to": str(m2), "priority": "low", "status": "to_do", "csrf_token": csrf_own},
        )
        t_a = db.query_one("SELECT id FROM tasks WHERE title = 'Task A'")

        # m1 updates their own task to completed -> 50% progress + owner receives notification
        c_m1 = app.test_client()
        self._login("wsm1@stu.edu", client=c_m1)
        c_m1.post(f"/tasks/{t_a['id']}/status", data={"status": "completed", "csrf_token": self._set_csrf(c_m1)})
        ws_after = c_own.get(f"/projects/{proj}/workspace").get_data(as_text=True)
        self.assertIn("1 of 2 Tasks Completed (50%)", ws_after)

        owner_notifs = db.query_all("SELECT message FROM notifications WHERE user_id = %s", (owner,))
        self.assertTrue(any("marked task 'Task A' as Completed" in n["message"] for n in owner_notifs))

        # m2 cannot modify m1's task (403); outsider cannot access workspace or modify task (403)
        c_m2 = app.test_client()
        self._login("wsm2@stu.edu", client=c_m2)
        self.assertEqual(c_m2.post(f"/tasks/{t_a['id']}/status", data={"status": "to_do", "csrf_token": self._set_csrf(c_m2)}).status_code, 403)

        c_out = app.test_client()
        self._login("wsout@stu.edu", client=c_out)
        self.assertEqual(c_out.get(f"/projects/{proj}/workspace").status_code, 403)
        self.assertEqual(c_out.post(f"/tasks/{t_a['id']}/status", data={"status": "to_do", "csrf_token": self._set_csrf(c_out)}).status_code, 403)

    # ------------------------------------------------------------------
    # 6. Admin Dashboard Summaries & Notifications Read/Unread (Problem F)
    # ------------------------------------------------------------------
    def test_06_admin_summaries_and_notification_read_unread(self):
        self._create_user("adm3@college.edu", "adm3", "ADM-03", "AdminPass@1", role="admin")
        s_app = self._create_user("sa@stu.edu", "sa", "REG-SA", status="approved", name="Stu Approved")
        self._create_user("sp@stu.edu", "sp", "REG-SP", status="pending", verified=1, name="Stu Pending")
        self._create_user("sr@stu.edu", "sr", "REG-SR", status="rejected", verified=1, name="Stu Rejected")

        self._create_project(s_app, title="Open Proj", status="open")
        self._create_project(s_app, title="Closed Proj", status="closed")

        c_adm = app.test_client()
        self._login("adm3@college.edu", "AdminPass@1", client=c_adm, path="/admin/login")
        dash_html = c_adm.get("/admin/dashboard").get_data(as_text=True)
        self.assertIn("3 total requests", dash_html)
        self.assertIn("1 Approved", dash_html)
        self.assertIn("1 Rejected", dash_html)
        self.assertIn("1 Open for Teammates", dash_html)
        self.assertIn("1 Closed", dash_html)

        # Notifications read/unread & cross-user protection
        n1 = db.execute("INSERT INTO notifications (user_id, message, is_read) VALUES (%s, 'Test unread notif', 0)", (s_app,))
        c_stu = app.test_client()
        self._login("sa@stu.edu", client=c_stu)
        stu_dash = c_stu.get("/student/dashboard").get_data(as_text=True)
        self.assertIn("1 Unread", stu_dash)
        self.assertIn("Test unread notif", stu_dash)

        c_stu.post(f"/notifications/{n1}/read", data={"csrf_token": self._set_csrf(c_stu)})
        row = db.query_one("SELECT is_read FROM notifications WHERE id = %s", (n1,))
        self.assertEqual(int(row["is_read"]), 1)

        # Mark all read
        db.execute("INSERT INTO notifications (user_id, message, is_read) VALUES (%s, 'Notif 2', 0)", (s_app,))
        c_stu.post("/notifications/read-all", data={"csrf_token": self._set_csrf(c_stu)})
        unread = db.query_one("SELECT COUNT(*) as c FROM notifications WHERE user_id = %s AND is_read = 0", (s_app,))["c"]
        self.assertEqual(unread, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
