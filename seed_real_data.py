"""
Controlled, repeatable data-initialization script for Student Project Finder & Originality Checker.

Design guarantees:
- NEVER runs automatically during application startup.
- NEVER invents college-issued register numbers, student names, or email addresses.
- NEVER stores or prints plaintext passwords.
- Uses the existing db.py connectivity layer and atomic transactions.
- Validates uniqueness (email, username, register_number), admin email collisions,
  required status distribution (22 approved / 1 pending / 2 rejected), and canonical
  skill normalization before inserting any record.
- Safe to re-run: skips existing users, skills, projects, applications, and invitations
  without overwriting genuine records.

Usage:
  1. Generate admin-fillable roster template:
       python seed_real_data.py --generate-template

  2. Fill in the missing 5 student names, missing register numbers, real emails,
     and exact status distribution in data/student_roster.json.

  3. Validate without modifying the database (default):
       python seed_real_data.py --manifest data/student_roster.json --dry-run

  4. Apply records safely inside a database transaction:
       set SEED_INITIAL_PASSWORD=<strong-temp-password>
       python seed_real_data.py --manifest data/student_roster.json --apply
"""
import argparse
import json
import os
import re
import sys
from typing import Any

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()

DEFAULT_TEMPLATE_PATH = os.path.join("data", "student_roster.template.json")

PROVIDED_STUDENT_NAMES = [
    "Pooja R",
    "Varshitha R",
    "Thanushree R",
    "Rashmi S",
    "Kushal Gowda G",
    "Balaji AJ",
    "Likith HS",
    "Naveen Kumar D",
    "Kavipriya",
    "Pragathi",
    "Vaishnavi",
    "Hamsa K",
    "Vasantha M",
    "Uday R",
    "Irfan A",
    "Ruqhaiya",
    "Sharan M",
    "Sachin LR",
    "Chethan R",
    "Priya Darshini",
    "Anagha HV",
    "Chinmayee N",
    "Roshan baig",
    "Rakshitha S",
]

PROVIDED_REGISTER_NUMBERS = [f"U18GH24S{n:04d}" for n in range(150, 174)]  # 24 sequential numbers

REQUIRED_STATUS_COUNTS = {
    "approved": 22,
    "pending": 1,
    "rejected": 2,
}

# 24 distinct, tailored skill combinations (3-6 skills each across all domains)
DISTINCT_STUDENT_PROFILES = [
    (["Python", "Flask", "MySQL", "HTML", "CSS", "JavaScript"], "Full-Stack Web Development"),          # 1 Pooja R
    (["HTML", "CSS", "JavaScript", "UI Design", "Figma"], "UI/UX & Frontend Design"),                  # 2 Varshitha R
    (["Python", "Pandas", "MySQL", "Data Analysis", "Visualization"], "Data Analytics"),               # 3 Thanushree R
    (["Python", "Flask", "Authentication", "Cryptography", "Network Security"], "Cyber Security"),     # 4 Rashmi S
    (["Java", "Data Structures", "SQL", "DBMS", "Git"], "Core Programming & Databases"),               # 5 Kushal Gowda G
    (["C", "Python", "Data Structures", "Debugging", "Testing"], "Systems & Quality Assurance"),       # 6 Balaji AJ
    (["HTML", "CSS", "Responsive Design", "JavaScript", "UX Design"], "Responsive Web Design"),        # 7 Likith HS
    (["Python", "MySQL", "API Development", "Flask", "Software Engineering"], "Backend Engineering"),  # 8 Naveen Kumar D
    (["Python", "Pandas", "Excel", "Data Visualization"], "Business Data Analytics"),                  # 9 Kavipriya
    (["UI Design", "UX Design", "Wireframing", "Figma", "CSS"], "Product Design & Prototyping"),       # 10 Pragathi
    (["MySQL", "SQL", "Database Design", "DBMS", "Python"], "Database Architecture"),                  # 11 Vaishnavi
    (["Python", "Machine Learning", "Pandas", "Flask"], "Applied Machine Learning"),                   # 12 Hamsa K
    (["Java", "Python", "Software Engineering", "Git", "Testing"], "Software Engineering"),            # 13 Vasantha M
    (["Cryptography", "Network Security", "Authentication", "MySQL", "Python"], "Application Security"), # 14 Uday R
    (["HTML", "CSS", "JavaScript", "REST API", "Git"], "Frontend & API Integration"),                  # 15 Irfan A
    (["Python", "Excel", "SQL", "Data Analysis", "Visualization"], "Reporting & BI Analytics"),        # 16 Ruqhaiya
    (["C", "Java", "Data Structures", "DBMS", "Debugging"], "Algorithms & Problem Solving"),           # 17 Sharan M
    (["Python", "Flask", "Docker", "Git", "API Development"], "DevOps & Backend Systems"),             # 18 Sachin LR
    (["HTML", "JavaScript", "Responsive Design", "UI Design", "MySQL"], "Interactive Web Apps"),       # 19 Chethan R
    (["Python", "NLP", "Pandas", "Data Visualization", "SQL"], "NLP & Text Analytics"),                # 20 Priya Darshini
    (["UI Design", "UX Design", "Figma", "HTML", "CSS", "JavaScript"], "Frontend & UX Engineering"),   # 21 Anagha HV
    (["Python", "Flask", "MySQL", "Testing", "Debugging", "Git"], "Full-Stack & QA Automation"),       # 22 Chinmayee N
    (["Java", "Python", "Network Security", "Authentication", "SQL"], "Security & Backend"),           # 23 Roshan baig
    (["Python", "Pandas", "Data Analysis", "Database Design", "Excel"], "Data Engineering & BI"),      # 24 Rakshitha S
]

REQUIRED_PROJECTS = [
    {
        "title": "Smart Campus Resource Management System",
        "domain": "Web Development",
        "description": (
            "Centralized campus resource booking and utilization tracker for laboratories, "
            "seminar halls, projectors, and equipment with conflict prevention and admin oversight."
        ),
        "max_members": 4,
        "status": "open",
        "required_skills": ["Python", "Flask", "MySQL", "HTML", "CSS", "JavaScript"],
        "owner_register_number": "",
        "is_published": False,
    },
    {
        "title": "Student Attendance and Academic Analytics System",
        "domain": "Data Analytics",
        "description": (
            "Analytics platform that processes attendance logs and internal assessment marks "
            "to surface trends, attendance risk alerts, and visual departmental reports."
        ),
        "max_members": 4,
        "status": "open",
        "required_skills": ["Python", "Pandas", "MySQL", "Data Analysis", "Visualization"],
        "owner_register_number": "",
        "is_published": False,
    },
    {
        "title": "Secure College Document Verification Platform",
        "domain": "Cyber Security",
        "description": (
            "Tamper-evident academic certificate and document verification workflow using "
            "cryptographic hashing, authenticated issuer controls, and verification audit logs."
        ),
        "max_members": 4,
        "status": "open",
        "required_skills": ["Python", "Flask", "MySQL", "Authentication", "Cryptography"],
        "owner_register_number": "",
        "is_published": False,
    },
    {
        "title": "Online Placement Preparation and Skill Assessment Portal",
        "domain": "Education Technology",
        "description": (
            "Structured campus placement readiness portal featuring aptitude practice modules, "
            "topic-wise skill assessments, progress tracking, and weak-area recommendations."
        ),
        "max_members": 4,
        "status": "open",
        "required_skills": ["HTML", "CSS", "JavaScript", "Python", "MySQL"],
        "owner_register_number": "",
        "is_published": False,
    },
    {
        "title": "College Event and Team Collaboration Management System",
        "domain": "Collaboration and Web Development",
        "description": (
            "Unified platform for announcing college technical events, managing student registrations, "
            "coordinating project teams, assigning tasks, and tracking event readiness."
        ),
        "max_members": 4,
        "status": "open",
        "required_skills": ["Python", "Flask", "MySQL", "JavaScript", "UI Design"],
        "owner_register_number": "",
        "is_published": False,
    },
]

_PLACEHOLDER_PATTERNS = ("todo", "example.com", "placeholder", "tbd", "changeme")


def _is_valid_email(email: str) -> bool:
    return bool(email and re.match(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$", email))


def _is_placeholder(val: str) -> bool:
    low = (val or "").strip().lower()
    if not low:
        return True
    return any(p in low for p in _PLACEHOLDER_PATTERNS)


def _username_from_name_or_email(name: str, email: str, reg_no: str) -> str:
    base = re.sub(r"[^a-zA-Z0-9_]", "_", (name or "").strip().lower())
    base = re.sub(r"_+", "_", base).strip("_")
    suffix = re.sub(r"[^a-z0-9]", "", (reg_no or "").lower())[-4:]
    candidate = f"{base}_{suffix}" if suffix else base
    if len(candidate) < 3 or not re.search(r"[a-zA-Z]", candidate):
        candidate = re.sub(r"[^a-zA-Z0-9_.\-]", "_", email.split("@")[0].lower())
    return candidate[:30]


def _normalize_skill_local(name: str) -> str:
    # Mirrors app.py SKILL_ALIASES so template generation does not trigger DB import.
    aliases = {
        "js": "JavaScript",
        "javascript": "JavaScript",
        "py": "Python",
        "python": "Python",
        "sql": "SQL",
        "mysql": "MySQL",
        "html": "HTML",
        "css": "CSS",
        "flask": "Flask",
        "git": "Git",
        "dbms": "DBMS",
        "pandas": "Pandas",
        "figma": "Figma",
        "ui design": "UI Design",
        "ux design": "UX Design",
    }
    clean = " ".join((name or "").strip().split())
    if not clean:
        return ""
    return aliases.get(clean.lower(), clean.title())


def build_template_manifest() -> dict[str, Any]:
    students = []
    for idx, name in enumerate(PROVIDED_STUDENT_NAMES):
        skills, track_interest = DISTINCT_STUDENT_PROFILES[idx]
        reg_no = PROVIDED_REGISTER_NUMBERS[idx]
        students.append({
            "name": name,
            "register_number": reg_no,
            "email": "bharadwajpoojar@gmail.com" if name == "Pooja R" else "",
            "username": "",
            "department": "BCA",
            "semester": 6,
            "section": "A",
            "bio": f"Student focused on {track_interest}. [Admin-provided onboarding record; pending identity/email confirmation]",
            "interests": track_interest,
            "skills": skills,
            "status": "approved" if idx < 22 else ("pending" if idx == 22 else "rejected"),
            "email_verified": False,
            "rejection_reason": "Pending administrator identity verification." if idx == 23 else None,
        })

    # Explicitly leave only the 25th student slot blank for the administrator to supply
    students.append({
        "name": "",  # Missing 25th student name (admin must provide)
        "register_number": "",  # Missing 25th register number (next in order: U18GH24S0174 — confirm with admin)
        "email": "",  # Real email (admin must provide)
        "username": "",
        "department": "BCA",
        "semester": 6,
        "section": "A",
        "bio": "[Admin-provided onboarding record; pending identity/email confirmation]",
        "interests": "Software Engineering & Web Development",
        "skills": ["Python", "SQL", "HTML", "CSS", "Git"],
        "status": "rejected",
        "email_verified": False,
        "rejection_reason": "Pending administrator identity verification.",
    })

    return {
        "notes": (
            "ADMINISTRATOR INPUT REQUIRED before running --apply: "
            "(1) Supply the 25th student name & confirm register number U18GH24S0174, "
            "(2) Supply real unique email addresses for the 23 students other than Pooja R "
            "(and resolve the bharadwajpoojar@gmail.com collision with the existing Admin account), "
            "(3) Confirm which 1 student is 'pending' and which 2 are 'rejected' (22 approved / 1 pending / 2 rejected total), "
            "(4) Assign an approved student's register_number as owner_register_number for each of the 5 projects."
        ),
        "students": students,
        "projects": REQUIRED_PROJECTS,
        "applications": [],
        "invitations": [],
        "tasks": [],
    }


def generate_template(output_path: str = DEFAULT_TEMPLATE_PATH) -> str:
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    manifest = build_template_manifest()
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"[+] Template manifest written to: {output_path}")
    print(f"    - Provided student names: {len(PROVIDED_STUDENT_NAMES)} (1 blank slot awaiting 25th name)")
    print(f"    - Provided register numbers: {len(PROVIDED_REGISTER_NUMBERS)} (U18GH24S0150..U18GH24S0173)")
    print(f"    - Distinct skill profiles assigned: {len(DISTINCT_STUDENT_PROFILES)}")
    print(f"    - Projects defined: {len(REQUIRED_PROJECTS)}")
    return output_path


def validate_manifest(manifest: dict[str, Any], allow_partial: bool = False) -> list[str]:
    errors: list[str] = []
    students = manifest.get("students") or []
    projects = manifest.get("projects") or []

    if not allow_partial and len(students) != 25:
        errors.append(f"Expected 25 student records, found {len(students)}. (Use --allow-partial only for explicitly approved subsets.)")

    seen_emails: set[str] = set()
    seen_regs: set[str] = set()
    seen_usernames: set[str] = set()
    status_counts = {"approved": 0, "pending": 0, "rejected": 0}
    approved_regs: set[str] = set()

    for idx, s in enumerate(students, start=1):
        name = (s.get("name") or "").strip()
        reg_no = (s.get("register_number") or "").strip().upper()
        email = (s.get("email") or "").strip().lower()
        status = (s.get("status") or "").strip().lower()
        uname = (s.get("username") or "").strip().lower() or _username_from_name_or_email(name, email, reg_no)
        skills = s.get("skills") or []

        if _is_placeholder(name):
            errors.append(f"Student #{idx}: missing or placeholder name.")
        if _is_placeholder(reg_no):
            errors.append(f"Student #{idx} ('{name or 'unnamed'}'): missing or placeholder register_number.")
        elif reg_no in seen_regs:
            errors.append(f"Student #{idx}: duplicate register_number '{reg_no}' in manifest.")
        else:
            seen_regs.add(reg_no)

        if _is_placeholder(email) or not _is_valid_email(email):
            errors.append(f"Student #{idx} ('{name or 'unnamed'}'): missing, placeholder, or invalid email '{email}'.")
        elif email in seen_emails:
            errors.append(f"Student #{idx}: duplicate email '{email}' in manifest.")
        else:
            seen_emails.add(email)

        if uname in seen_usernames:
            errors.append(f"Student #{idx}: duplicate username '{uname}' derived in manifest.")
        else:
            seen_usernames.add(uname)

        if status not in status_counts:
            errors.append(f"Student #{idx} ('{name or 'unnamed'}'): invalid status '{status}' (must be approved/pending/rejected).")
        else:
            status_counts[status] += 1
            if status == "approved" and reg_no:
                approved_regs.add(reg_no)

        if status == "rejected" and not (s.get("rejection_reason") or "").strip():
            errors.append(f"Student #{idx} ('{name or 'unnamed'}'): rejected accounts require a rejection_reason.")

        if not isinstance(skills, list) or len(skills) < 1:
            errors.append(f"Student #{idx} ('{name or 'unnamed'}'): must include at least 1 skill.")

    if not allow_partial:
        for st, required in REQUIRED_STATUS_COUNTS.items():
            if status_counts[st] != required:
                errors.append(
                    f"Status distribution mismatch for '{st}': expected {required}, got {status_counts[st]}."
                )

    seen_project_titles: set[str] = set()
    for pidx, p in enumerate(projects, start=1):
        title = (p.get("title") or "").strip()
        owner_reg = (p.get("owner_register_number") or "").strip().upper()
        if not title:
            errors.append(f"Project #{pidx}: missing title.")
        elif title.lower() in seen_project_titles:
            errors.append(f"Project #{pidx}: duplicate title '{title}' in manifest.")
        else:
            seen_project_titles.add(title.lower())
        if not owner_reg:
            errors.append(f"Project #{pidx} ('{title}'): missing owner_register_number.")
        elif owner_reg not in approved_regs:
            errors.append(f"Project #{pidx} ('{title}'): owner '{owner_reg}' must be an 'approved' student in the manifest.")

    return errors


def apply_manifest(
    manifest_path: str,
    dry_run: bool = True,
    allow_partial: bool = False,
    default_password: str | None = None,
) -> dict[str, Any]:
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    errors = validate_manifest(manifest, allow_partial=allow_partial)
    if errors:
        return {"ok": False, "errors": errors, "summary": {}}

    from db import db  # Imported lazily so --generate-template has zero DB side effects

    students = manifest.get("students") or []
    projects = manifest.get("projects") or []
    applications = manifest.get("applications") or []
    invitations = manifest.get("invitations") or []
    tasks = manifest.get("tasks") or []

    # Check admin email conflicts & existing duplicates before mutating anything
    conflict_errors: list[str] = []
    for s in students:
        email = s["email"].strip().lower()
        reg_no = s["register_number"].strip().upper()
        existing_email = db.query_one("SELECT id, role, register_number FROM users WHERE LOWER(email) = %s", (email,))
        if existing_email and (existing_email.get("role") or "").lower() != "student":
            conflict_errors.append(
                f"Email '{email}' for student '{s['name']}' is already registered to existing "
                f"{existing_email.get('role')} account (ID={existing_email['id']}). "
                "Supply a separate Admin or Student email before applying."
            )
        existing_reg = db.query_one("SELECT id, email FROM users WHERE UPPER(register_number) = %s", (reg_no,))
        if existing_reg and (existing_reg.get("email") or "").strip().lower() != email:
            conflict_errors.append(
                f"Register number '{reg_no}' is already assigned to a different email ('{existing_reg.get('email')}')."
            )

    if conflict_errors:
        return {"ok": False, "errors": conflict_errors, "summary": {}}

    if dry_run:
        return {
            "ok": True,
            "errors": [],
            "dry_run": True,
            "summary": {
                "students_validated": len(students),
                "projects_validated": len(projects),
                "applications_validated": len(applications),
                "invitations_validated": len(invitations),
                "tasks_validated": len(tasks),
            },
        }

    pw_secret = default_password or os.getenv("SEED_INITIAL_PASSWORD", "")
    if not pw_secret or len(pw_secret) < 8:
        return {
            "ok": False,
            "errors": [
                "SEED_INITIAL_PASSWORD environment variable (min 8 chars) is required for --apply "
                "when creating new student accounts. No passwords are hardcoded in this script."
            ],
            "summary": {},
        }

    summary = {
        "students_inserted": 0,
        "students_skipped": 0,
        "skills_inserted": 0,
        "projects_inserted": 0,
        "projects_skipped": 0,
        "applications_inserted": 0,
        "invitations_inserted": 0,
        "tasks_inserted": 0,
    }

    reg_to_uid: dict[str, int] = {}
    title_to_pid: dict[str, int] = {}

    with db.transaction() as tx:
        for s in students:
            name = s["name"].strip()  # Preserve exact spelling and capitalization
            reg_no = s["register_number"].strip().upper()
            email = s["email"].strip().lower()
            status = s["status"].strip().lower()
            uname = (s.get("username") or "").strip().lower() or _username_from_name_or_email(name, email, reg_no)
            email_verified = 1 if s.get("email_verified") else 0
            rejection_reason = (s.get("rejection_reason") or "").strip() or None

            existing = tx.query_one(
                "SELECT id, role FROM users WHERE LOWER(email) = %s OR UPPER(register_number) = %s",
                (email, reg_no),
            )
            if existing:
                uid = existing["id"]
                summary["students_skipped"] += 1
            else:
                # Never store plaintext passwords; use per-record Werkzeug hash
                pw_hash = generate_password_hash(s.get("password") or pw_secret)
                uid = tx.execute(
                    """INSERT INTO users
                       (email, username, register_number, password_hash, role, status, email_verified, rejection_reason)
                       VALUES (%s, %s, %s, %s, 'student', %s, %s, %s)""",
                    (email, uname, reg_no, pw_hash, status, email_verified, rejection_reason),
                )
                summary["students_inserted"] += 1

            reg_to_uid[reg_no] = uid

            prof = tx.query_one("SELECT id FROM student_profiles WHERE user_id = %s", (uid,))
            if not prof:
                tx.execute(
                    """INSERT INTO student_profiles (user_id, name, department, semester, section, bio, interests)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    (
                        uid,
                        name,
                        (s.get("department") or "BCA").strip(),
                        int(s.get("semester") or 6),
                        (s.get("section") or "").strip(),
                        (s.get("bio") or "").strip(),
                        (s.get("interests") or "").strip(),
                    ),
                )

            for raw_sk in (s.get("skills") or []):
                norm_sk = _normalize_skill_local(raw_sk)
                if not norm_sk:
                    continue
                exists_sk = tx.query_one(
                    "SELECT id FROM student_skills WHERE user_id = %s AND LOWER(skill_name) = %s",
                    (uid, norm_sk.lower()),
                )
                if not exists_sk:
                    tx.execute(
                        "INSERT INTO student_skills (user_id, skill_name) VALUES (%s, %s)",
                        (uid, norm_sk),
                    )
                    summary["skills_inserted"] += 1

        for p in projects:
            title = p["title"].strip()
            owner_reg = p["owner_register_number"].strip().upper()
            owner_id = reg_to_uid.get(owner_reg)
            if not owner_id:
                continue

            existing_p = tx.query_one("SELECT id FROM projects WHERE LOWER(title) = %s", (title.lower(),))
            if existing_p:
                pid = existing_p["id"]
                summary["projects_skipped"] += 1
            else:
                pid = tx.execute(
                    """INSERT INTO projects (owner_id, title, domain, description, max_members, status, is_published)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    (
                        owner_id,
                        title,
                        p["domain"].strip(),
                        p["description"].strip(),
                        int(p.get("max_members") or 4),
                        (p.get("status") or "open").strip().lower(),
                        1 if p.get("is_published") else 0,
                    ),
                )
                summary["projects_inserted"] += 1

            title_to_pid[title.lower()] = pid

            owner_tm = tx.query_one(
                "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
                (pid, owner_id),
            )
            if not owner_tm:
                tx.execute(
                    "INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'owner')",
                    (pid, owner_id),
                )

            for raw_req in (p.get("required_skills") or []):
                norm_req = _normalize_skill_local(raw_req)
                if not norm_req:
                    continue
                exists_req = tx.query_one(
                    "SELECT id FROM project_required_skills WHERE project_id = %s AND LOWER(skill_name) = %s",
                    (pid, norm_req.lower()),
                )
                if not exists_req:
                    tx.execute(
                        "INSERT INTO project_required_skills (project_id, skill_name) VALUES (%s, %s)",
                        (pid, norm_req),
                    )

        for app_row in applications:
            pid = title_to_pid.get((app_row.get("project_title") or "").strip().lower())
            applicant_uid = reg_to_uid.get((app_row.get("applicant_register_number") or "").strip().upper())
            if not pid or not applicant_uid:
                continue
            proj = tx.query_one("SELECT owner_id FROM projects WHERE id = %s", (pid,))
            if not proj or proj["owner_id"] == applicant_uid:
                continue
            dup = tx.query_one(
                "SELECT id FROM project_applications WHERE project_id = %s AND applicant_id = %s",
                (pid, applicant_uid),
            )
            if not dup:
                status = (app_row.get("status") or "pending").strip().lower()
                tx.execute(
                    """INSERT INTO project_applications (project_id, applicant_id, owner_id, message, status)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (pid, applicant_uid, proj["owner_id"], (app_row.get("message") or "").strip(), status),
                )
                summary["applications_inserted"] += 1

        for inv_row in invitations:
            pid = title_to_pid.get((inv_row.get("project_title") or "").strip().lower())
            recipient_uid = reg_to_uid.get((inv_row.get("recipient_register_number") or "").strip().upper())
            if not pid or not recipient_uid:
                continue
            proj = tx.query_one("SELECT owner_id FROM projects WHERE id = %s", (pid,))
            if not proj or proj["owner_id"] == recipient_uid:
                continue
            dup = tx.query_one(
                "SELECT id FROM invitations WHERE project_id = %s AND recipient_id = %s",
                (pid, recipient_uid),
            )
            if not dup:
                status = (inv_row.get("status") or "pending").strip().lower()
                tx.execute(
                    """INSERT INTO invitations (project_id, sender_id, recipient_id, message, status)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (pid, proj["owner_id"], recipient_uid, (inv_row.get("message") or "").strip(), status),
                )
                summary["invitations_inserted"] += 1

        for task_row in tasks:
            pid = title_to_pid.get((task_row.get("project_title") or "").strip().lower())
            if not pid:
                continue
            t_title = (task_row.get("title") or "").strip()
            if not t_title:
                continue
            dup = tx.query_one(
                "SELECT id FROM tasks WHERE project_id = %s AND LOWER(title) = %s",
                (pid, t_title.lower()),
            )
            if dup:
                continue
            proj = tx.query_one("SELECT owner_id FROM projects WHERE id = %s", (pid,))
            assignee_uid = reg_to_uid.get((task_row.get("assignee_register_number") or "").strip().upper())
            tx.execute(
                """INSERT INTO tasks (project_id, title, description, assigned_to, status, priority, created_by)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (
                    pid,
                    t_title,
                    (task_row.get("description") or "").strip(),
                    assignee_uid,
                    (task_row.get("status") or "to_do").strip().lower(),
                    (task_row.get("priority") or "medium").strip().lower(),
                    proj["owner_id"],
                ),
            )
            summary["tasks_inserted"] += 1

    return {"ok": True, "errors": [], "dry_run": False, "summary": summary}


def _main():
    parser = argparse.ArgumentParser(description="Controlled, idempotent student/project manifest loader.")
    parser.add_argument("--generate-template", action="store_true", help="Write admin-fillable roster template JSON.")
    parser.add_argument("--manifest", default=DEFAULT_TEMPLATE_PATH, help="Path to admin-verified roster JSON.")
    parser.add_argument("--apply", action="store_true", help="Commit validated records inside a DB transaction.")
    parser.add_argument("--dry-run", action="store_true", help="Validate manifest without writing to the database.")
    parser.add_argument("--allow-partial", action="store_true", help="Allow fewer than 25 students when explicitly approved.")
    args = parser.parse_args()

    if args.generate_template:
        generate_template(args.manifest)
        return

    if not os.path.exists(args.manifest):
        print(f"[!] Manifest file not found: {args.manifest}")
        print("    Run: python seed_real_data.py --generate-template")
        sys.exit(1)

    is_dry_run = not args.apply or args.dry_run
    result = apply_manifest(args.manifest, dry_run=is_dry_run, allow_partial=args.allow_partial)
    if not result["ok"]:
        print(f"[!] Validation failed with {len(result['errors'])} error(s):")
        for err in result["errors"]:
            print(f"    - {err}")
        sys.exit(1)

    mode_label = "DRY-RUN VALIDATION PASSED" if is_dry_run else "TRANSACTION COMMITTED"
    print(f"[+] {mode_label}: {json.dumps(result['summary'], indent=2)}")


if __name__ == "__main__":
    _main()
