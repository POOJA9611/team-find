import hashlib
import json
import logging
import os
import re
import secrets
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, abort, jsonify
)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config
from db import db
from seed_admin import setup_admin
from email_service import (
    is_smtp_configured,
    send_otp_email,
    send_account_approval_email,
    send_account_rejection_email,
    send_password_reset_email,
    send_password_changed_email,
    send_event_notification_email,
)

logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)
# Respect X-Forwarded-* headers behind Railway / reverse proxy TLS termination
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)


@app.route("/health")
def health_check():
    try:
        db.query_one("SELECT 1 AS ok")
        return jsonify({"status": "ok", "database": db.active_engine}), 200
    except Exception as exc:
        logger.error("Healthcheck failed: %s", type(exc).__name__)
        return jsonify({"status": "error"}), 503


@app.errorhandler(403)
def handle_forbidden(error):
    msg = getattr(error, "description", None) or "Access denied."
    return f"Forbidden: {msg}", 403


@app.errorhandler(404)
def handle_not_found(error):
    msg = getattr(error, "description", None) or "The requested page was not found."
    return f"Not Found: {msg}", 404


@app.errorhandler(500)
def handle_internal_error(error):
    logger.exception("Unhandled internal server error: %s", error)
    return "An unexpected error occurred. Please try again later.", 500

# In-memory sliding-window rate limiter store: {(bucket, key): [timestamps]}
_RATE_LIMIT_STORE = {}

def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def _parse_db_dt(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val.replace(tzinfo=None)
    s = str(val).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None

def _check_rate_limit(bucket: str, key: str, max_attempts: int, window_seconds: int, record: bool = True) -> bool:
    """Return True if allowed, False if rate-limit exceeded."""
    now = time.time()
    store_key = (bucket, (key or "").lower())
    entries = [t for t in _RATE_LIMIT_STORE.get(store_key, []) if now - t < window_seconds]
    if len(entries) >= max_attempts:
        _RATE_LIMIT_STORE[store_key] = entries
        return False
    if record:
        entries.append(now)
    _RATE_LIMIT_STORE[store_key] = entries
    return True

def _clear_rate_limit(bucket: str, key: str):
    _RATE_LIMIT_STORE.pop((bucket, (key or "").lower()), None)

def is_valid_email(email: str) -> bool:
    return bool(email and re.match(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$", email))

def is_valid_username(username: str) -> bool:
    return bool(username and re.match(r"^[a-zA-Z0-9_.\-]{3,30}$", username) and re.search(r"[a-zA-Z]", username))

def validate_password_strength(password: str):
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password) or not re.search(r"[a-z]", password):
        return False, "Password must contain both uppercase and lowercase letters."
    if not (re.search(r"[0-9]", password) or re.search(r"[^A-Za-z0-9]", password)):
        return False, "Password must include at least one number or special character."
    return True, None

def _hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()

def _send_verified_email_notification(user_id: int, subject: str, message_body: str):
    """Best-effort workflow email delivery to a verified user email; never replaces create_notification."""
    try:
        row = db.query_one(
            """SELECT u.email, u.email_verified, sp.name
               FROM users u
               LEFT JOIN student_profiles sp ON u.id = sp.user_id
               WHERE u.id = %s""",
            (user_id,)
        )
        if not row or not row.get("email") or not row.get("email_verified"):
            return
        send_event_notification_email(row["email"], subject, row.get("name") or "Student", message_body)
    except Exception as exc:
        print(f"Workflow email notification skipped ({type(exc).__name__})")

# =====================================================================
# Security Helpers & Decorators (Section 15)
# =====================================================================

def get_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(24)
    return session["csrf_token"]

@app.context_processor
def inject_csrf():
    return dict(csrf_token=get_csrf_token, get_csrf_token=get_csrf_token)

@app.after_request
def add_no_cache_headers(response):
    """Prevent browsers from caching authenticated pages or stale login forms across role switches."""
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

@app.before_request
def csrf_protect():
    if request.method == "POST":
        # Check CSRF token on all POST requests
        token = request.form.get("csrf_token")
        expected = session.get("csrf_token")
        if not expected or token != expected:
            abort(403, description="CSRF validation failed. Please refresh and try again.")

def _validate_deadline(deadline_raw: str):
    """Validate an optional YYYY-MM-DD deadline string. Returns (clean_str_or_none, error_or_none)."""
    val = (deadline_raw or "").strip()
    if not val:
        return None, None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", val):
        return None, "Task deadline must use YYYY-MM-DD format."
    try:
        datetime.strptime(val, "%Y-%m-%d")
    except ValueError:
        return None, "Invalid calendar date for task deadline."
    return val, None

def safe_int(val, default=0, min_val=None, max_val=None):
    """Safely parse integer inputs with optional min/max boundaries."""
    try:
        if val is None or val == "":
            return default
        num = int(val)
        if min_val is not None and num < min_val:
            num = min_val
        if max_val is not None and num > max_val:
            num = max_val
        return num
    except (ValueError, TypeError):
        return default

def safe_redirect_target(target, default_url):
    """Ensures redirect target is an internal relative path to prevent open redirects."""
    if not target or not isinstance(target, str):
        return default_url
    target = target.strip()
    if target.startswith("/") and not target.startswith("//") and not target.startswith("/\\"):
        return target
    return default_url

def _is_api_or_mutation_request():
    return (
        request.method != "GET"
        or request.is_json
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    )

def student_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("login"))
        session_role = (session.get("role") or "").strip().lower()
        if session_role != "student":
            if session_role == "admin":
                if _is_api_or_mutation_request():
                    abort(403, description="Access denied: Student account required.")
                flash("Access denied: Student account required.", "danger")
                return redirect(url_for("admin_dashboard"))
            session.clear()
            flash("Please sign in with a valid student account.", "warning")
            return redirect(url_for("login"))
        # Validate account role, email verification, and status on every protected request (Section 6)
        user = db.query_one("SELECT role, status, email_verified FROM users WHERE id = %s", (session["user_id"],))
        db_role = (user.get("role") or "").strip().lower() if user else ""
        if not user or db_role != "student":
            session.clear()
            if _is_api_or_mutation_request():
                abort(403, description="Access denied: Student account required.")
            flash("Access denied: Student account required.", "danger")
            return redirect(url_for("login"))
        if not user.get("email_verified"):
            pending_email = session.get("email")
            session.clear()
            if pending_email:
                session["pending_verify_email"] = pending_email
            if _is_api_or_mutation_request():
                abort(403, description="Email verification required.")
            flash("Please verify your email address with the OTP sent to your email.", "warning")
            return redirect(url_for("verify_otp"))
        if user["status"] != "approved":
            session.clear()
            if user["status"] == "pending":
                flash("Your account is awaiting Admin approval. You will be able to log in after your account is approved.", "warning")
            elif user["status"] == "rejected":
                flash("Your registration request was rejected by the Admin. Please contact the college project administrator for further information.", "error")
            else:
                flash("Account not found or access revoked.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("admin_login"))
        session_role = (session.get("role") or "").strip().lower()
        if session_role != "admin":
            if session_role == "student":
                if _is_api_or_mutation_request():
                    abort(403, description="Access denied: Administrator permissions required.")
                flash("Access denied: Administrator permissions required.", "danger")
                return redirect(url_for("student_dashboard"))
            session.clear()
            if _is_api_or_mutation_request():
                abort(403, description="Access denied: Administrator permissions required.")
            flash("Please sign in with an administrator account.", "warning")
            return redirect(url_for("admin_login"))
        user = db.query_one("SELECT role, status FROM users WHERE id = %s", (session["user_id"],))
        db_role = (user.get("role") or "").strip().lower() if user else ""
        if not user or db_role != "admin" or user.get("status") != "approved":
            session.clear()
            if _is_api_or_mutation_request():
                abort(403, description="Access denied: Unauthorized administrator session.")
            flash("Access denied: Unauthorized administrator session.", "danger")
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated


# =====================================================================
# Normalization & Utility Functions (Section 5 & 8)
# =====================================================================

SKILL_ALIASES = {
    "js": "JavaScript",
    "javascript": "JavaScript",
    "ts": "TypeScript",
    "typescript": "TypeScript",
    "py": "Python",
    "python": "Python",
    "reactjs": "React",
    "react.js": "React",
    "react": "React",
    "vuejs": "Vue",
    "vue.js": "Vue",
    "vue": "Vue",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "node": "Node.js",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "mongo": "MongoDB",
    "mongodb": "MongoDB",
    "fast api": "FastAPI",
    "fastapi": "FastAPI",
    "cpp": "C++",
    "c++": "C++",
    "csharp": "C#",
    "c#": "C#",
    "golang": "Go",
    "go": "Go",
    "ml": "Machine Learning",
    "ai": "Artificial Intelligence",
    "nlp": "NLP",
    "sql": "SQL",
    "mysql": "MySQL",
    "sqlite": "SQLite",
    "html": "HTML",
    "css": "CSS",
    "iot": "IoT",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "flask": "Flask",
    "django": "Django",
    "git": "Git",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "opencv": "OpenCV",
    "rest api": "REST API",
}

STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and", "any", "are",
    "as", "at", "be", "because", "been", "before", "being", "below", "between", "both", "but",
    "by", "can", "did", "do", "does", "doing", "don", "down", "during", "each", "few", "for",
    "from", "further", "had", "has", "have", "having", "he", "her", "here", "hers", "herself",
    "him", "himself", "his", "how", "if", "in", "into", "is", "it", "its", "itself", "just",
    "me", "more", "most", "my", "myself", "no", "nor", "not", "now", "of", "off", "on", "once",
    "only", "or", "other", "our", "ours", "ourselves", "out", "over", "own", "s", "same", "she",
    "should", "so", "some", "such", "t", "than", "that", "the", "their", "theirs", "them",
    "themselves", "then", "there", "these", "they", "this", "those", "through", "to", "too",
    "under", "until", "up", "very", "was", "we", "were", "what", "when", "where", "which",
    "while", "who", "whom", "why", "will", "with", "you", "your", "yours", "yourself",
    "system", "project", "based", "using", "application", "platform", "app"
}

def normalize_skill(name: str) -> str:
    """Normalize skill name: trim, collapse internal whitespace, alias check, proper title casing."""
    if not name or not isinstance(name, str):
        return ""
    clean = " ".join(name.strip().split())
    if not clean:
        return ""
    key = clean.lower()
    return SKILL_ALIASES.get(key, clean.title())

def parse_and_normalize_skills(skills_input) -> list:
    """Parse comma/newline separated skills and normalize into a deduplicated list."""
    if isinstance(skills_input, list):
        items = skills_input
    else:
        items = re.split(r"[,;\n\r]+", str(skills_input or ""))
    seen = set()
    result = []
    for item in items:
        norm = normalize_skill(str(item) if item is not None else "")
        if norm and norm.lower() not in seen:
            seen.add(norm.lower())
            result.append(norm)
    return result

def calculate_skill_match(required_skills: list, candidate_skills: list) -> dict:
    """
    Calculate Smart Match percentage using the existing formula:
        (matched distinct required skills / total distinct required skills) * 100
    Safely normalizes whitespace, casing, aliases, empty values, duplicates, and zero division.
    """
    req_map = {}
    for raw in (required_skills or []):
        if raw is None:
            continue
        norm = normalize_skill(str(raw))
        if norm:
            key = norm.lower()
            if key not in req_map:
                req_map[key] = norm

    cand_keys = set()
    for raw in (candidate_skills or []):
        if raw is None:
            continue
        norm = normalize_skill(str(raw))
        if norm:
            cand_keys.add(norm.lower())

    total_req = len(req_map)
    if total_req == 0:
        return {
            "total_required": 0,
            "matched_skills": [],
            "missing_skills": [],
            "match_percentage": None,
            "match_rating": "N/A",
        }

    matched_skills = [label for key, label in req_map.items() if key in cand_keys]
    missing_skills = [label for key, label in req_map.items() if key not in cand_keys]
    match_pct = int(round((len(matched_skills) / total_req) * 100))

    if match_pct >= 80:
        rating = "Excellent Match"
    elif match_pct >= 60:
        rating = "Good Match"
    elif match_pct >= 40:
        rating = "Partial Match"
    else:
        rating = "Low Match"

    return {
        "total_required": total_req,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "match_percentage": match_pct,
        "match_rating": rating,
    }

def tokenize_text(text: str) -> set:
    """Extract clean normalized unique word tokens for Jaccard similarity."""
    if not text:
        return set()
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if len(w) > 1 and w not in STOPWORDS}


# =====================================================================
# Notification Helper (Section 12)
# =====================================================================

def create_notification(user_id: int, message: str):
    """Store real notification in database."""
    try:
        db.execute(
            "INSERT INTO notifications (user_id, message, is_read) VALUES (%s, %s, 0)",
            (user_id, message.strip())
        )
    except Exception as e:
        print(f"Notification create error: {e}")


def run_project_originality_check(project_id: int, trigger_event: str = "team_formed") -> dict:
    """
    Runs Jaccard originality check for a project against all other projects in MySQL/SQLite.
    Stores the result in project_originality_checks table.
    Notifies owner if high similarity (>= 70%) is found.
    """
    project = db.query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    if not project:
        return None

    # Exclude current project from comparisons (never compare project against itself)
    other_projects = db.query_all(
        """SELECT p.*, COALESCE(sp.name, 'Historical Senior Project Archive') as owner_name
           FROM projects p
           JOIN users u ON p.owner_id = u.id
           LEFT JOIN student_profiles sp ON u.id = sp.user_id
           WHERE p.id != %s
           ORDER BY p.created_at DESC""",
        (project_id,)
    )

    combined_input = (project.get("title") or "") + " " + (project.get("description") or "")
    input_tokens = tokenize_text(combined_input)

    matches = []
    highest_score = 0
    closest_project_id = None
    closest_project_title = None
    similarity_category = "Low Similarity"

    for other in other_projects:
        other_combined = (other.get("title") or "") + " " + (other.get("description") or "")
        other_tokens = tokenize_text(other_combined)
        union_tokens = input_tokens.union(other_tokens)
        union_len = len(union_tokens)

        if union_len > 0:
            intersection_len = len(input_tokens.intersection(other_tokens))
            jaccard = intersection_len / union_len
        else:
            jaccard = 0.0

        score_pct = int(round(jaccard * 100))

        # Ratings:
        # 70-100%: High Similarity
        # 40-69%: Moderate Similarity
        # Below 40%: Low Similarity
        if score_pct >= 70:
            cat = "High Similarity"
        elif score_pct >= 40:
            cat = "Moderate Similarity"
        else:
            cat = "Low Similarity"

        matches.append({
            "project_id": other["id"],
            "title": other["title"],
            "owner_name": other["owner_name"],
            "domain": other["domain"],
            "similarity_percentage": score_pct,
            "category": cat
        })

        if score_pct > highest_score:
            highest_score = score_pct
            closest_project_id = other["id"]
            closest_project_title = other["title"]
            similarity_category = cat

    # Sort matches descending by score
    matches.sort(key=lambda m: -m["similarity_percentage"])
    results_json = json.dumps(matches)

    check_id = db.execute(
        """INSERT INTO project_originality_checks
           (project_id, checked_by, trigger_event, compared_count, highest_similarity,
            closest_project_id, closest_project_title, similarity_category, results_json)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (
            project_id,
            project["owner_id"],
            trigger_event,
            len(other_projects),
            float(highest_score),
            closest_project_id,
            closest_project_title,
            similarity_category,
            results_json
        )
    )

    if highest_score >= 70:
        create_notification(
            project["owner_id"],
            f"Originality Review Recommended: Your project '{project['title']}' shows {highest_score}% similarity ({similarity_category}) with '{closest_project_title}'. We recommend reviewing similar projects to refine your proposal."
        )
    elif trigger_event == "team_formed":
        create_notification(
            project["owner_id"],
            f"Team Formed & Originality Verified: Automatic originality check completed for '{project['title']}' ({highest_score}% similarity - {similarity_category})."
        )

    return {
        "id": check_id,
        "project_id": project_id,
        "trigger_event": trigger_event,
        "compared_count": len(other_projects),
        "highest_similarity": highest_score,
        "closest_project_id": closest_project_id,
        "closest_project_title": closest_project_title,
        "similarity_category": similarity_category,
        "matches": matches
    }


def check_and_trigger_team_formation_originality(project_id: int):
    """
    Verifies if project team has reached maximum capacity / required team size.
    If full, automatically ensures project idea is saved in MySQL and triggers
    originality check exactly once per team-formation event.
    """
    project = db.query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    if not project:
        return

    member_count_row = db.query_one(
        "SELECT COUNT(*) as count FROM team_members WHERE project_id = %s",
        (project_id,)
    )
    member_count = member_count_row["count"] if member_count_row else 0

    if member_count >= project["max_members"]:
        existing = db.query_one(
            "SELECT id FROM project_originality_checks WHERE project_id = %s AND trigger_event = 'team_formed'",
            (project_id,)
        )
        if not existing:
            run_project_originality_check(project_id, trigger_event="team_formed")


# =====================================================================
# 1. Authentication Routes (Module 1 & 2)
# =====================================================================

@app.route("/")
def index():
    if "user_id" in session:
        session_role = (session.get("role") or "").strip().lower()
        if session_role == "admin":
            return redirect(url_for("admin_dashboard"))
        elif session_role == "student":
            return redirect(url_for("student_dashboard"))
        session.clear()
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET" and "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        # Never allow a new login attempt to inherit a previous session (e.g. an Admin session)
        for key in ("user_id", "role", "email", "username", "name"):
            session.pop(key, None)

        identifier = (request.form.get("identifier") or request.form.get("email") or "").strip().lower()
        password = request.form.get("password", "")
        rate_key = f"{request.remote_addr or 'local'}:{identifier}"

        if not _check_rate_limit("login", rate_key, max_attempts=15, window_seconds=300, record=False):
            flash("Too many failed login attempts. Please wait a few minutes and try again.", "error")
            return render_template("login.html", last_identifier=identifier), 429

        if not identifier or not password:
            flash("Please enter your email address or username and password.", "error")
            return render_template("login.html", last_identifier=identifier)

        user = db.query_one(
            "SELECT * FROM users WHERE LOWER(email) = %s OR LOWER(username) = %s",
            (identifier, identifier)
        )
        if not user or not check_password_hash(user["password_hash"], password):
            _check_rate_limit("login", rate_key, max_attempts=15, window_seconds=300, record=True)
            flash("Invalid email/username or password. Please verify your credentials.", "error")
            return render_template("login.html", last_identifier=identifier)

        _clear_rate_limit("login", rate_key)
        user_role = (user.get("role") or "").strip().lower()

        if user_role == "student":
            # Step 1 & 2 Separation: Rejected check -> Email Verification check -> Admin Approval check
            if user.get("status") == "rejected":
                reason = (user.get("rejection_reason") or "").strip()
                if reason:
                    flash(f"Your registration request was rejected by the Admin. Reason: {reason}", "error")
                else:
                    flash("Your registration request was rejected by the Admin. Please contact the college project administrator for further information.", "error")
                return render_template("login.html", rejected_email=user["email"], last_identifier=identifier)

            if not user.get("email_verified"):
                session["pending_verify_email"] = user["email"]
                flash("Your email address is not verified yet. Please complete OTP verification before signing in.", "warning")
                return redirect(url_for("verify_otp", email=user["email"]))

            if user.get("status") == "pending":
                flash("Your email is verified, and your account is awaiting Admin approval. You will be able to log in after your account is approved.", "warning")
                return render_template("login.html", pending_email=user["email"], last_identifier=identifier)
            elif user.get("status") != "approved":
                flash("Your student account is not active. Please contact the administrator.", "error")
                return render_template("login.html", last_identifier=identifier)

            session.clear()
            session["user_id"] = user["id"]
            session["role"] = "student"
            session["email"] = user["email"]
            session["username"] = user.get("username")
            profile = db.query_one("SELECT name FROM student_profiles WHERE user_id = %s", (user["id"],))
            session["name"] = profile["name"] if profile else user["email"]
            flash(f"Welcome back, {session['name']}!", "success")
            return redirect(url_for("student_dashboard"))

        elif user_role == "admin":
            if user.get("status") != "approved":
                flash("Administrator account is inactive. Please contact system support.", "error")
                return render_template("login.html", last_identifier=identifier)

            session.clear()
            session["user_id"] = user["id"]
            session["role"] = "admin"
            session["email"] = user["email"]
            session["username"] = user.get("username")
            session["name"] = "Administrator"
            flash("Logged in successfully to Admin Dashboard.", "success")
            return redirect(url_for("admin_dashboard"))

        else:
            # Never default missing or unknown roles to Admin
            session.clear()
            flash("Invalid account role configuration. Please contact the system administrator.", "error")
            return render_template("login.html", last_identifier=identifier)

    return render_template("login.html")

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    """Dedicated administrative login endpoint accessed via the discreet icon."""
    if "user_id" in session:
        session_role = (session.get("role") or "").strip().lower()
        if session_role == "admin":
            return redirect(url_for("admin_dashboard"))
        elif session_role == "student":
            flash("Access denied: You are signed in with a student account. Please sign out before accessing the Admin Portal.", "danger")
            return redirect(url_for("student_dashboard"))
        session.clear()

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        rate_key = f"{request.remote_addr or 'local'}:{email}"

        if not _check_rate_limit("admin_login", rate_key, max_attempts=15, window_seconds=300, record=False):
            flash("Too many failed administrator login attempts. Please wait a few minutes and try again.", "error")
            return render_template("admin/login.html"), 429

        if not email or not password:
            flash("Please enter both administrator email/username and password.", "error")
            return render_template("admin/login.html")

        user = db.query_one("SELECT * FROM users WHERE LOWER(email) = %s OR LOWER(username) = %s", (email, email))
        if not user or not check_password_hash(user["password_hash"], password):
            _check_rate_limit("admin_login", rate_key, max_attempts=15, window_seconds=300, record=True)
            flash("Invalid administrator credentials. Please verify your email/username and password.", "error")
            return render_template("admin/login.html")

        user_role = (user.get("role") or "").strip().lower()
        if user_role != "admin":
            _check_rate_limit("admin_login", rate_key, max_attempts=15, window_seconds=300, record=True)
            flash("Access denied: This portal is restricted to authorized administrators.", "error")
            return render_template("admin/login.html")

        if user.get("status") != "approved":
            flash("Administrator account is inactive. Please contact system support.", "error")
            return render_template("admin/login.html")

        _clear_rate_limit("admin_login", rate_key)
        # Establish authenticated admin session
        session.clear()
        session["user_id"] = user["id"]
        session["role"] = "admin"
        session["email"] = user["email"]
        session["username"] = user.get("username")
        session["name"] = "Administrator"
        flash("Logged in successfully to Administrator Portal.", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("admin/login.html")

def _build_verify_otp_context(email: str):
    """Build safe template context for the OTP verification screen without exposing OTP hashes or secrets."""
    email_clean = (email or "").strip().lower()
    smtp_ok, smtp_err = is_smtp_configured()
    ctx = {
        "email_value": email_clean,
        "account_found": False,
        "email_verified": False,
        "account_status": None,
        "expiry_seconds_left": 0,
        "cooldown_seconds_left": 0,
        "attempts_used": 0,
        "max_attempts": Config.OTP_MAX_ATTEMPTS,
        "smtp_configured": smtp_ok,
        "smtp_error": smtp_err,
    }
    if not email_clean:
        return ctx

    user = db.query_one(
        """SELECT id, email, status, email_verified, otp_hash, otp_expiry, otp_attempt_count, otp_last_sent_at
           FROM users WHERE LOWER(email) = %s AND role = 'student'""",
        (email_clean,)
    )
    if not user:
        return ctx

    now = _utcnow()
    expiry_left = 0
    exp_dt = _parse_db_dt(user.get("otp_expiry"))
    if exp_dt and user.get("otp_hash") and exp_dt > now:
        expiry_left = int((exp_dt - now).total_seconds())

    cooldown_left = 0
    last_sent_dt = _parse_db_dt(user.get("otp_last_sent_at"))
    if last_sent_dt:
        elapsed = (now - last_sent_dt).total_seconds()
        if elapsed < Config.OTP_RESEND_COOLDOWN_SECONDS:
            cooldown_left = int(Config.OTP_RESEND_COOLDOWN_SECONDS - elapsed) + 1

    ctx.update({
        "email_value": user["email"],
        "account_found": True,
        "email_verified": bool(user.get("email_verified")),
        "account_status": user.get("status"),
        "expiry_seconds_left": max(0, expiry_left),
        "cooldown_seconds_left": max(0, cooldown_left),
        "attempts_used": int(user.get("otp_attempt_count") or 0),
    })
    return ctx

@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        username = request.form.get("username", "").strip().lower()
        register_number = request.form.get("register_number", "").strip().upper()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        department = request.form.get("department", "").strip()
        semester = safe_int(request.form.get("semester"), default=1, min_val=1, max_val=8)
        section = request.form.get("section", "").strip()
        bio = request.form.get("bio", "").strip()

        form_data = {
            "name": name,
            "email": email,
            "username": username,
            "register_number": register_number,
            "department": department,
            "semester": semester,
            "section": section,
            "bio": bio,
        }

        rate_key = f"{request.remote_addr or 'local'}:register"
        if not _check_rate_limit("register", rate_key, max_attempts=20, window_seconds=300, record=True):
            flash("Too many registration attempts. Please wait a few minutes and try again.", "error")
            return render_template("register.html", form_data=form_data), 429

        # Validate all required fields
        if not name or not email or not username or not register_number or not password or not confirm_password or not department:
            flash("Please fill in all required fields marked with an asterisk (*), including Username and Confirm Password.", "error")
            return render_template("register.html", form_data=form_data)

        if not is_valid_email(email):
            flash("Please enter a valid email address.", "error")
            return render_template("register.html", form_data=form_data)

        if not is_valid_username(username):
            flash("Username must be 3–30 characters, contain at least one letter, and use only letters, digits, '_', '-', or '.'.", "error")
            return render_template("register.html", form_data=form_data)

        if len(register_number) < 3:
            flash("Please enter a valid College Register Number.", "error")
            return render_template("register.html", form_data=form_data)

        if password != confirm_password:
            flash("Password and Confirm Password do not match.", "error")
            return render_template("register.html", form_data=form_data)

        pw_ok, pw_error = validate_password_strength(password)
        if not pw_ok:
            flash(pw_error, "error")
            return render_template("register.html", form_data=form_data)

        # Prevent duplicate email
        existing_email = db.query_one("SELECT id FROM users WHERE LOWER(email) = %s", (email,))
        if existing_email:
            flash("An account or pending request with this email address already exists. Please sign in, verify your email, or check your registration status.", "error")
            return render_template("register.html", form_data=form_data)

        # Prevent duplicate username
        existing_username = db.query_one("SELECT id FROM users WHERE LOWER(username) = %s", (username,))
        if existing_username:
            flash("That username is already taken. Please choose a different username.", "error")
            return render_template("register.html", form_data=form_data)

        # Prevent duplicate register number
        existing_reg = db.query_one("SELECT id FROM users WHERE UPPER(register_number) = %s", (register_number,))
        if existing_reg:
            flash(f"A registration request or account with College Register Number '{register_number}' already exists.", "error")
            return render_template("register.html", form_data=form_data)

        pw_hash = generate_password_hash(password)
        otp = f"{secrets.randbelow(1000000):06d}"
        otp_hash = generate_password_hash(otp)
        now = _utcnow()
        otp_expiry_str = (now + timedelta(seconds=Config.OTP_EXPIRY_SECONDS)).strftime("%Y-%m-%d %H:%M:%S")
        otp_sent_str = now.strftime("%Y-%m-%d %H:%M:%S")

        try:
            with db.transaction() as tx:
                # Create user in 'pending' status with Student role locked on the backend and email_verified=0
                user_id = tx.execute(
                    """INSERT INTO users
                       (email, username, register_number, password_hash, role, status, email_verified,
                        otp_hash, otp_expiry, otp_attempt_count, otp_last_sent_at)
                       VALUES (%s, %s, %s, %s, 'student', 'pending', 0, %s, %s, 0, NULL)""",
                    (email, username, register_number, pw_hash, otp_hash, otp_expiry_str)
                )
                # Create associated profile
                tx.execute(
                    """INSERT INTO student_profiles (user_id, name, department, semester, section, bio)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    (user_id, name, department, semester, section, bio)
                )
        except Exception as e:
            logger.exception("Registration database transaction failed (%s)", type(e).__name__)
            flash("An error occurred while saving your registration request. Please verify your details and try again.", "error")
            return render_template("register.html", form_data=form_data)

        session["pending_verify_email"] = email
        sent_ok, smtp_err = send_otp_email(email, otp)
        if sent_ok:
            db.execute("UPDATE users SET otp_last_sent_at = %s WHERE id = %s", (otp_sent_str, user_id))
            flash("Registration details saved! A 6-digit verification OTP has been sent to your email address. Please verify within 5 minutes.", "success")
        else:
            # Do not claim OTP was sent and invalidate unused OTP hash until resend succeeds
            db.execute(
                "UPDATE users SET otp_hash = NULL, otp_expiry = NULL, otp_last_sent_at = NULL WHERE id = %s",
                (user_id,)
            )
            flash(
                f"Your registration request was saved, but the OTP email could not be sent ({smtp_err}). "
                "Your email is not verified yet. Once email settings are configured, click Resend OTP below.",
                "error"
            )
        return redirect(url_for("verify_otp", email=email))

    return render_template("register.html", form_data={})

@app.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        email = (request.form.get("email") or session.get("pending_verify_email") or "").strip().lower()
        otp_input = request.form.get("otp", "").strip()
        session["pending_verify_email"] = email

        if not _check_rate_limit("otp_verify_ip", request.remote_addr or "local", max_attempts=30, window_seconds=300, record=True):
            flash("Too many verification attempts. Please wait a few minutes and try again.", "error")
            return render_template("verify_otp.html", **_build_verify_otp_context(email)), 429

        if not email or not is_valid_email(email):
            flash("Please provide your registered email address.", "error")
            return render_template("verify_otp.html", **_build_verify_otp_context(email))

        if not re.fullmatch(r"\d{6}", otp_input):
            flash("Please enter a valid 6-digit numeric OTP.", "error")
            return render_template("verify_otp.html", **_build_verify_otp_context(email))

        user = db.query_one("SELECT * FROM users WHERE LOWER(email) = %s AND role = 'student'", (email,))
        if not user:
            flash("No pending student registration found for that email address.", "error")
            return render_template("verify_otp.html", **_build_verify_otp_context(email))

        if user.get("email_verified"):
            flash("Your email address is already verified.", "info")
            return redirect(url_for("check_registration_status", email=user["email"]))

        if user.get("status") == "rejected":
            flash("This registration request has been rejected by the administrator.", "error")
            return redirect(url_for("check_registration_status", email=user["email"]))

        attempts = int(user.get("otp_attempt_count") or 0)
        if attempts >= Config.OTP_MAX_ATTEMPTS:
            flash("Maximum incorrect OTP attempts reached. Please click Resend OTP to receive a new verification code.", "error")
            return render_template("verify_otp.html", **_build_verify_otp_context(email))

        otp_hash = user.get("otp_hash")
        exp_dt = _parse_db_dt(user.get("otp_expiry"))
        if not otp_hash or not exp_dt:
            flash("No active OTP found. Please click Resend OTP to generate and send a fresh code.", "error")
            return render_template("verify_otp.html", **_build_verify_otp_context(email))

        if _utcnow() > exp_dt:
            db.execute("UPDATE users SET otp_hash = NULL, otp_expiry = NULL WHERE id = %s", (user["id"],))
            flash("This OTP has expired (valid for 5 minutes). Please click Resend OTP to receive a new code.", "error")
            return render_template("verify_otp.html", **_build_verify_otp_context(email))

        if not check_password_hash(otp_hash, otp_input):
            new_attempts = attempts + 1
            db.execute("UPDATE users SET otp_attempt_count = %s WHERE id = %s", (new_attempts, user["id"]))
            remaining = max(0, Config.OTP_MAX_ATTEMPTS - new_attempts)
            if remaining == 0:
                db.execute("UPDATE users SET otp_hash = NULL, otp_expiry = NULL WHERE id = %s", (user["id"],))
                flash("Incorrect OTP. Maximum attempts reached—this code has been invalidated. Please click Resend OTP.", "error")
            else:
                flash(f"Incorrect OTP. You have {remaining} attempt(s) remaining.", "error")
            return render_template("verify_otp.html", **_build_verify_otp_context(email))

        # Valid OTP: mark email_verified=1 ONLY while keeping status='pending' for manual Admin approval
        with db.transaction() as tx:
            tx.execute(
                """UPDATE users
                   SET email_verified = 1,
                       otp_hash = NULL,
                       otp_expiry = NULL,
                       otp_attempt_count = 0,
                       updated_at = CURRENT_TIMESTAMP
                   WHERE id = %s AND email_verified = 0""",
                (user["id"],)
            )

        session.pop("pending_verify_email", None)
        flash("Email verified successfully! Your registration is now awaiting Admin approval.", "success")
        return redirect(url_for("check_registration_status", email=user["email"]))

    email = (request.args.get("email") or session.get("pending_verify_email") or "").strip().lower()
    if email:
        session["pending_verify_email"] = email
    return render_template("verify_otp.html", **_build_verify_otp_context(email))

@app.route("/verify-otp/resend", methods=["POST"])
def resend_otp():
    if "user_id" in session:
        return redirect(url_for("index"))

    email = (request.form.get("email") or session.get("pending_verify_email") or "").strip().lower()
    if not email or not is_valid_email(email):
        flash("Please enter your registered email address before requesting a new OTP.", "error")
        return redirect(url_for("verify_otp"))

    session["pending_verify_email"] = email
    user = db.query_one("SELECT * FROM users WHERE LOWER(email) = %s AND role = 'student'", (email,))
    if not user:
        flash("No pending student registration found for that email address.", "error")
        return redirect(url_for("verify_otp", email=email))

    if user.get("email_verified"):
        flash("This email address is already verified. Please check your registration status or sign in.", "info")
        return redirect(url_for("check_registration_status", email=user["email"]))

    if user.get("status") == "rejected":
        flash("This registration request was rejected and cannot request a new OTP.", "error")
        return redirect(url_for("check_registration_status", email=user["email"]))

    now = _utcnow()
    last_sent_dt = _parse_db_dt(user.get("otp_last_sent_at"))
    if last_sent_dt:
        elapsed = (now - last_sent_dt).total_seconds()
        if elapsed < Config.OTP_RESEND_COOLDOWN_SECONDS:
            wait_sec = int(Config.OTP_RESEND_COOLDOWN_SECONDS - elapsed) + 1
            flash(f"Please wait {wait_sec} seconds before requesting another OTP.", "warning")
            return redirect(url_for("verify_otp", email=email))

    rate_key = f"{request.remote_addr or 'local'}:{email}"
    if not _check_rate_limit("otp_resend", rate_key, max_attempts=5, window_seconds=900, record=False):
        flash("Too many OTP resend requests. Please wait 15 minutes before trying again.", "error")
        return redirect(url_for("verify_otp", email=email))

    otp = f"{secrets.randbelow(1000000):06d}"
    otp_hash = generate_password_hash(otp)
    otp_expiry_str = (now + timedelta(seconds=Config.OTP_EXPIRY_SECONDS)).strftime("%Y-%m-%d %H:%M:%S")
    otp_sent_str = now.strftime("%Y-%m-%d %H:%M:%S")

    # Overwrite previous OTP immediately so previous code cannot be reused
    db.execute(
        """UPDATE users
           SET otp_hash = %s,
               otp_expiry = %s,
               otp_attempt_count = 0
           WHERE id = %s""",
        (otp_hash, otp_expiry_str, user["id"])
    )

    sent_ok, smtp_err = send_otp_email(email, otp)
    if sent_ok:
        _check_rate_limit("otp_resend", rate_key, max_attempts=5, window_seconds=900, record=True)
        db.execute("UPDATE users SET otp_last_sent_at = %s WHERE id = %s", (otp_sent_str, user["id"]))
        flash("A new 6-digit verification OTP has been sent to your email. Previous OTPs are now invalid.", "success")
    else:
        db.execute(
            "UPDATE users SET otp_hash = NULL, otp_expiry = NULL, otp_last_sent_at = NULL WHERE id = %s",
            (user["id"],)
        )
        flash(
            f"Unable to send verification email ({smtp_err}). Your email remains unverified; please try again once SMTP delivery is working.",
            "error"
        )

    return redirect(url_for("verify_otp", email=email))

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if "user_id" in session:
        return redirect(url_for("index"))

    smtp_ok, smtp_err = is_smtp_configured()

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if not is_valid_email(email):
            flash("Please enter a valid email address.", "error")
            return render_template("forgot_password.html", smtp_configured=smtp_ok, smtp_error=smtp_err)

        rate_key = f"{request.remote_addr or 'local'}:{email}"
        if not _check_rate_limit("forgot_password", rate_key, max_attempts=5, window_seconds=900, record=True):
            flash("Too many password reset requests. Please wait 15 minutes before trying again.", "error")
            return render_template("forgot_password.html", smtp_configured=smtp_ok, smtp_error=smtp_err), 429

        if not smtp_ok:
            flash(f"Password reset email delivery is unavailable ({smtp_err}). Please contact the administrator.", "error")
            return render_template("forgot_password.html", smtp_configured=smtp_ok, smtp_error=smtp_err)

        # Always avoid revealing whether an email belongs to an existing account
        generic_msg = "If an account with that email address exists, a password reset link has been sent. Please check your inbox."
        user = db.query_one("SELECT id, email, role, status, email_verified FROM users WHERE LOWER(email) = %s", (email,))
        if user and (user.get("email_verified") or (user.get("role") or "").lower() == "admin") and user.get("status") != "rejected":
            raw_token = secrets.token_urlsafe(32)
            token_hash = _hash_reset_token(raw_token)
            expiry_str = (_utcnow() + timedelta(seconds=Config.PASSWORD_RESET_EXPIRY_SECONDS)).strftime("%Y-%m-%d %H:%M:%S")
            db.execute(
                "UPDATE users SET password_reset_token_hash = %s, password_reset_expiry = %s WHERE id = %s",
                (token_hash, expiry_str, user["id"])
            )
            reset_url = url_for("reset_password", token=raw_token, _external=True)
            sent_ok, send_err = send_password_reset_email(
                user["email"],
                reset_url,
                expiry_minutes=max(1, Config.PASSWORD_RESET_EXPIRY_SECONDS // 60)
            )
            if not sent_ok:
                db.execute(
                    "UPDATE users SET password_reset_token_hash = NULL, password_reset_expiry = NULL WHERE id = %s",
                    (user["id"],)
                )
                flash(f"Could not deliver password reset email ({send_err}). Please try again later.", "error")
                return render_template("forgot_password.html", smtp_configured=smtp_ok, smtp_error=smtp_err)

        flash(generic_msg, "success")
        return redirect(url_for("login"))

    return render_template("forgot_password.html", smtp_configured=smtp_ok, smtp_error=smtp_err)

@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if "user_id" in session:
        return redirect(url_for("index"))

    token_hash = _hash_reset_token(token)
    user = db.query_one(
        """SELECT u.id, u.email, u.role, u.password_reset_expiry, sp.name
           FROM users u
           LEFT JOIN student_profiles sp ON u.id = sp.user_id
           WHERE u.password_reset_token_hash = %s""",
        (token_hash,)
    )
    exp_dt = _parse_db_dt(user.get("password_reset_expiry")) if user else None
    if not user or not exp_dt or _utcnow() > exp_dt:
        if user:
            db.execute(
                "UPDATE users SET password_reset_token_hash = NULL, password_reset_expiry = NULL WHERE id = %s",
                (user["id"],)
            )
        flash("This password reset link is invalid or has expired. Please request a new reset link.", "error")
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not password or not confirm_password:
            flash("Please enter and confirm your new password.", "error")
            return render_template("reset_password.html", token=token)

        if password != confirm_password:
            flash("Password and Confirm Password do not match.", "error")
            return render_template("reset_password.html", token=token)

        pw_ok, pw_error = validate_password_strength(password)
        if not pw_ok:
            flash(pw_error, "error")
            return render_template("reset_password.html", token=token)

        new_hash = generate_password_hash(password)
        with db.transaction() as tx:
            tx.execute(
                """UPDATE users
                   SET password_hash = %s,
                       password_reset_token_hash = NULL,
                       password_reset_expiry = NULL,
                       updated_at = CURRENT_TIMESTAMP
                   WHERE id = %s AND password_reset_token_hash = %s""",
                (new_hash, user["id"], token_hash)
            )

        recipient_name = user.get("name") or ("Administrator" if (user.get("role") or "").lower() == "admin" else "Student")
        send_password_changed_email(user["email"], recipient_name)
        flash("Your password has been updated successfully. You can now sign in with your new password.", "success")
        return redirect(url_for("login"))

    return render_template("reset_password.html", token=token)

@app.route("/check-status", methods=["GET", "POST"])
def check_registration_status():
    if "user_id" in session:
        if session.get("role") == "student":
            return redirect(url_for("student_dashboard"))
        elif session.get("role") == "admin":
            return redirect(url_for("admin_dashboard"))

    searched = False
    status_info = None
    email_query = ""

    if request.method == "POST":
        email_query = request.form.get("email", "").strip().lower()
    else:
        email_query = request.args.get("email", "").strip().lower()

    if email_query:
        searched = True
        rate_key = f"{request.remote_addr or 'local'}:check_status"
        if not _check_rate_limit("check_status", rate_key, max_attempts=30, window_seconds=300, record=True):
            flash("Too many status check requests. Please wait a few minutes and try again.", "error")
            return render_template(
                "check_status.html",
                searched=False,
                status_info=None,
                email_query=""
            ), 429

        if len(email_query) > 255 or not (is_valid_email(email_query) or is_valid_username(email_query)):
            flash("Please enter a valid registered email address or username.", "warning")
            return render_template(
                "check_status.html",
                searched=False,
                status_info=None,
                email_query=email_query
            )

        try:
            # Return ONLY minimum status information needed; do not expose personal details
            # such as student name, register number, department, or account username.
            user = db.query_one(
                """SELECT status, email_verified, rejection_reason, created_at, updated_at
                   FROM users
                   WHERE (LOWER(email) = %s OR LOWER(username) = %s) AND role = 'student'""",
                (email_query, email_query)
            )
            if user:
                status_info = {
                    "lookup_email": email_query if is_valid_email(email_query) else "",
                    "status": user["status"],
                    "email_verified": bool(user.get("email_verified")),
                    "rejection_reason": user.get("rejection_reason") if user.get("status") == "rejected" else None,
                    "submitted_at": user["created_at"],
                    "updated_at": user.get("updated_at"),
                }
            else:
                flash("If a registration request matches the details provided, its status is displayed. Please double-check your email address or submit a new request.", "info")
        except Exception as e:
            logger.exception("Error during registration status lookup (%s)", type(e).__name__)
            flash("Unable to check registration status right now. Please try again later.", "error")

    return render_template(
        "check_status.html",
        searched=searched,
        status_info=status_info,
        email_query=email_query
    )

@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("login"))


# =====================================================================
# 2. Student Profile & Skills (Module 3 & Section 5)
# =====================================================================

@app.route("/student/profile", methods=["GET", "POST"])
@student_required
def student_profile():
    user_id = session["user_id"]

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        department = request.form.get("department", "").strip()
        semester = safe_int(request.form.get("semester"), default=1, min_val=1, max_val=8)
        section = request.form.get("section", "").strip()
        interests = request.form.get("interests", "").strip()
        bio = request.form.get("bio", "").strip()

        if not name or not department:
            flash("Name and department are required.", "error")
        else:
            db.execute(
                """UPDATE student_profiles
                   SET name = %s, department = %s, semester = %s, section = %s,
                       interests = %s, bio = %s, updated_at = CURRENT_TIMESTAMP
                   WHERE user_id = %s""",
                (name, department, semester, section, interests, bio, user_id)
            )
            session["name"] = name
            flash("Profile details updated successfully.", "success")
            return redirect(url_for("student_profile"))

    user = db.query_one("SELECT * FROM users WHERE id = %s", (user_id,))
    profile = db.query_one("SELECT * FROM student_profiles WHERE user_id = %s", (user_id,))
    skills = db.query_all("SELECT * FROM student_skills WHERE user_id = %s ORDER BY skill_name ASC", (user_id,))

    # Published projects where this student participated (as leader or member)
    published_projects = db.query_all(
        """SELECT p.id, p.title, p.description, p.domain, p.status, p.published_at, p.owner_id,
                  tm.role as my_role
           FROM projects p
           JOIN team_members tm ON p.id = tm.project_id
           WHERE tm.student_id = %s AND p.is_published = 1
           ORDER BY p.published_at DESC, p.created_at DESC""",
        (user_id,)
    )
    for p in published_projects:
        # Full team roster with their assigned roles
        p["team"] = db.query_all(
            """SELECT tm.student_id, tm.role, sp.name, sp.department
               FROM team_members tm
               JOIN student_profiles sp ON tm.student_id = sp.user_id
               WHERE tm.project_id = %s
               ORDER BY (tm.student_id = %s) DESC, sp.name ASC""",
            (p["id"], p["owner_id"])
        )
        # Specific tasks assigned to this student
        p["my_tasks"] = db.query_all(
            """SELECT id, title, description, status, priority, deadline
               FROM tasks
               WHERE project_id = %s AND assigned_to = %s
               ORDER BY created_at DESC""",
            (p["id"], user_id)
        )
        s_rows = db.query_all("SELECT skill_name FROM project_required_skills WHERE project_id = %s", (p["id"],))
        p["required_skills"] = [s["skill_name"] for s in s_rows]

    return render_template(
        "student/profile.html",
        user=user,
        profile=profile,
        skills=skills,
        published_projects=published_projects
    )

@app.route("/student/skills/add", methods=["POST"])
@student_required
def add_student_skill():
    user_id = session["user_id"]
    skill_input = request.form.get("skill_name", "")
    normalized_list = parse_and_normalize_skills(skill_input)

    if not normalized_list:
        flash("Please enter a valid skill.", "warning")
        return redirect(url_for("student_profile"))

    added_count = 0
    for skill_name in normalized_list:
        try:
            db.execute(
                "INSERT INTO student_skills (user_id, skill_name) VALUES (%s, %s)",
                (user_id, skill_name)
            )
            added_count += 1
        except Exception:
            # Duplicate skill for this user ignored safely
            pass

    if added_count > 0:
        flash(f"Added {added_count} skill(s) to your profile.", "success")
    else:
        flash("Skill already exists in your profile.", "info")

    return redirect(url_for("student_profile"))

@app.route("/student/skills/<int:skill_id>/delete", methods=["POST"])
@student_required
def delete_student_skill(skill_id):
    user_id = session["user_id"]
    db.execute("DELETE FROM student_skills WHERE id = %s AND user_id = %s", (skill_id, user_id))
    flash("Skill removed from your profile.", "info")
    return redirect(url_for("student_profile"))


# =====================================================================
# 3. Project Management (Module 4 & Section 6)
# =====================================================================

@app.route("/projects/create", methods=["GET", "POST"])
@student_required
def create_project():
    user_id = session["user_id"]

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        domain = request.form.get("domain", "").strip()
        max_members = safe_int(request.form.get("max_members"), default=4, min_val=2, max_val=10)
        required_skills_input = request.form.get("required_skills", "")

        if len(title) < 3:
            flash("Project title must be at least 3 characters long.", "error")
            return render_template(
                "student/project_create.html",
                prefill_title=title,
                prefill_description=description,
                prefill_skills=required_skills_input,
            )

        if len(description) < 10:
            flash("Project description must be at least 10 characters long.", "error")
            return render_template(
                "student/project_create.html",
                prefill_title=title,
                prefill_description=description,
                prefill_skills=required_skills_input,
            )

        if not domain:
            flash("Project domain is required.", "error")
            return render_template(
                "student/project_create.html",
                prefill_title=title,
                prefill_description=description,
                prefill_skills=required_skills_input,
            )

        # Prevent duplicate project creation caused by repeated submissions (Section 3)
        existing_dup = db.query_one(
            "SELECT id, title FROM projects WHERE owner_id = %s AND LOWER(title) = %s",
            (user_id, title.lower())
        )
        if existing_dup:
            flash(f"You have already created a project titled '{existing_dup['title']}'.", "warning")
            return redirect(url_for("find_teammates", project_id=existing_dup["id"]))

        try:
            skills_list = parse_and_normalize_skills(required_skills_input)
            with db.transaction() as tx:
                # 1. Insert Project record
                project_id = tx.execute(
                    """INSERT INTO projects (owner_id, title, description, domain, max_members, status)
                       VALUES (%s, %s, %s, %s, %s, 'open')""",
                    (user_id, title, description, domain, max_members)
                )

                # 2. Add owner as member (creator counts as 1 team member)
                tx.execute(
                    "INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'owner')",
                    (project_id, user_id)
                )

                # 3. Insert required skills as normalized individual records
                for sk in skills_list:
                    tx.execute(
                        "INSERT INTO project_required_skills (project_id, skill_name) VALUES (%s, %s)",
                        (project_id, sk)
                    )

            flash(f"Project '{title}' created successfully! You are now the project owner.", "success")
            return redirect(url_for("find_teammates", project_id=project_id))
        except Exception as e:
            logger.exception("Project creation transaction failed (%s)", type(e).__name__)
            flash("Failed to create project. No partial changes were saved. Please try again.", "error")

    # Prefill from Originality Checker if passed
    prefill_title = request.args.get("title", "")
    prefill_desc = request.args.get("description", "")
    prefill_skills = request.args.get("skills", "")

    return render_template(
        "student/project_create.html",
        prefill_title=prefill_title,
        prefill_description=prefill_desc,
        prefill_skills=prefill_skills
    )

@app.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
@student_required
def edit_project(project_id):
    user_id = session["user_id"]
    project = db.query_one("SELECT * FROM projects WHERE id = %s", (project_id,))

    if not project:
        abort(404, description="Project not found.")

    # Strictly check ownership (Section 6)
    if project["owner_id"] != user_id:
        abort(403, description="Only the project owner can edit this project.")

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        domain = request.form.get("domain", "").strip()
        status = request.form.get("status", "").strip().lower()
        required_skills_input = request.form.get("required_skills", "")

        req_skills_current = db.query_all("SELECT skill_name FROM project_required_skills WHERE project_id = %s", (project_id,))
        req_skills_str_current = ", ".join(s["skill_name"] for s in req_skills_current)

        raw_max_members = request.form.get("max_members", "").strip()
        try:
            max_members = int(raw_max_members) if raw_max_members != "" else 4
        except (ValueError, TypeError):
            flash("Max team size must be a valid whole number between 2 and 10.", "error")
            return render_template(
                "student/project_edit.html",
                project=project,
                req_skills_str=req_skills_str_current
            ), 400

        if max_members < 2 or max_members > 10:
            flash("Max team size must be between 2 and 10 members.", "error")
            return render_template(
                "student/project_edit.html",
                project=project,
                req_skills_str=req_skills_str_current
            ), 400

        if status not in ("open", "closed"):
            flash("Invalid project status. Allowed values are 'open' or 'closed'.", "error")
            return render_template(
                "student/project_edit.html",
                project=project,
                req_skills_str=req_skills_str_current
            ), 400

        if len(title) < 3 or len(description) < 10:
            flash("Please provide valid title and description lengths.", "error")
        else:
            member_count_row = db.query_one(
                "SELECT COUNT(*) as count FROM team_members WHERE project_id = %s",
                (project_id,)
            )
            current_members = member_count_row["count"] if member_count_row else 0
            if max_members < current_members:
                flash(f"Max team size cannot be smaller than the current number of members ({current_members}).", "error")
                return render_template(
                    "student/project_edit.html",
                    project=project,
                    req_skills_str=req_skills_str_current
                ), 400

            try:
                new_skills = parse_and_normalize_skills(required_skills_input)
                with db.transaction() as tx:
                    tx.execute(
                        """UPDATE projects
                           SET title = %s, description = %s, domain = %s, max_members = %s,
                               status = %s, updated_at = CURRENT_TIMESTAMP
                           WHERE id = %s""",
                        (title, description, domain, max_members, status, project_id)
                    )

                    # Update required skills atomically: clear and re-insert normalized
                    tx.execute("DELETE FROM project_required_skills WHERE project_id = %s", (project_id,))
                    for sk in new_skills:
                        tx.execute(
                            "INSERT INTO project_required_skills (project_id, skill_name) VALUES (%s, %s)",
                            (project_id, sk)
                        )
            except Exception as e:
                logger.exception("Project edit transaction failed (%s)", type(e).__name__)
                flash("Failed to save project changes. Please try again.", "error")
                return render_template(
                    "student/project_edit.html",
                    project=project,
                    req_skills_str=req_skills_str_current
                )

            if status != project["status"]:
                members = db.query_all(
                    "SELECT student_id FROM team_members WHERE project_id = %s AND student_id != %s",
                    (project_id, user_id)
                )
                status_msg = f"The status of project '{title}' was updated from '{project['status']}' to '{status}'."
                for m in members:
                    create_notification(m["student_id"], status_msg)
                    _send_verified_email_notification(
                        m["student_id"],
                        f"Project Status Updated: {title}",
                        status_msg
                    )

            flash("Project settings and required skills updated successfully.", "success")
            return redirect(url_for("find_teammates", project_id=project_id))

    req_skills = db.query_all("SELECT skill_name FROM project_required_skills WHERE project_id = %s", (project_id,))
    req_skills_str = ", ".join(s["skill_name"] for s in req_skills)

    return render_template(
        "student/project_edit.html",
        project=project,
        req_skills_str=req_skills_str
    )


# =====================================================================
# 4. Explore Projects (Module 5 & Section 7)
# =====================================================================

@app.route("/explore")
@student_required
def explore_projects():
    user_id = session["user_id"]
    query_search = request.args.get("q", "").strip()
    query_domain = request.args.get("domain", "").strip()

    sql = """
        SELECT p.*, sp.name as owner_name
        FROM projects p
        JOIN users u ON p.owner_id = u.id
        JOIN student_profiles sp ON u.id = sp.user_id
        WHERE p.status = 'open' AND p.owner_id != %s
    """
    params = [user_id]

    if query_search:
        sql += " AND (p.title LIKE %s OR p.description LIKE %s)"
        params.extend([f"%{query_search}%", f"%{query_search}%"])

    if query_domain:
        sql += " AND p.domain = %s"
        params.append(query_domain)

    sql += " ORDER BY p.created_at DESC"
    projects = db.query_all(sql, params)

    # Student's skills for calculating matching accuracy against projects
    my_skills_rows = db.query_all("SELECT skill_name FROM student_skills WHERE user_id = %s", (user_id,))
    my_skills_list = [s["skill_name"] for s in my_skills_rows]

    # Attach required skills, members list, capacity, application status, and matching accuracy
    for p in projects:
        skills = db.query_all("SELECT skill_name FROM project_required_skills WHERE project_id = %s", (p["id"],))
        req_skills = [s["skill_name"] for s in skills]
        p["required_skills"] = req_skills

        members = db.query_all(
            """SELECT tm.*, sp.name, sp.department
               FROM team_members tm
               JOIN student_profiles sp ON tm.student_id = sp.user_id
               WHERE tm.project_id = %s
               ORDER BY tm.joined_at ASC""",
            (p["id"],)
        )
        p["members"] = members
        p["member_count"] = len(members)
        p["available_slots"] = max(0, p["max_members"] - len(members))
        p["is_full"] = (p["member_count"] >= p["max_members"])

        p["is_owner"] = (p["owner_id"] == user_id)
        p["is_member"] = any(m["student_id"] == user_id for m in members)

        # Pending application status
        app_row = db.query_one(
            "SELECT status FROM project_applications WHERE project_id = %s AND applicant_id = %s ORDER BY created_at DESC LIMIT 1",
            (p["id"], user_id)
        )
        p["application_status"] = app_row["status"] if app_row else None
        p["has_pending_application"] = (p["application_status"] == "pending")

        # Matching accuracy calculation (normalized, deduplicated, alias-aware, div-by-zero safe)
        match_result = calculate_skill_match(req_skills, my_skills_list)
        p["matching_percentage"] = match_result["match_percentage"]
        p["match_rating"] = match_result["match_rating"]
        p["matched_skills"] = match_result["matched_skills"]
        p["missing_skills"] = match_result["missing_skills"]

    # Sort projects by matching percentage from highest to lowest (Personalized Project Recommendations)
    projects.sort(key=lambda p: (-(p["matching_percentage"] or 0), p["title"]))

    return render_template(
        "student/explore.html",
        projects=projects,
        query_search=query_search,
        query_domain=query_domain
    )


@app.route("/projects/<int:project_id>")
@student_required
def view_project_details(project_id):
    user_id = session["user_id"]
    project = db.query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    if not project:
        abort(404, description="Project not found.")

    # Retrieve creator profile
    creator = db.query_one(
        """SELECT u.id as user_id, u.email, sp.name, sp.department, sp.semester, sp.section, sp.bio, sp.interests
           FROM users u
           JOIN student_profiles sp ON u.id = sp.user_id
           WHERE u.id = %s""",
        (project["owner_id"],)
    )
    if creator:
        creator_skills_rows = db.query_all(
            "SELECT skill_name FROM student_skills WHERE user_id = %s ORDER BY skill_name ASC",
            (project["owner_id"],)
        )
        creator["skills"] = [s["skill_name"] for s in creator_skills_rows]

    # Required skills
    req_skills_rows = db.query_all(
        "SELECT skill_name FROM project_required_skills WHERE project_id = %s ORDER BY skill_name ASC",
        (project_id,)
    )
    required_skills = [s["skill_name"] for s in req_skills_rows]

    # Members roster
    members = db.query_all(
        """SELECT tm.*, sp.name, sp.department, sp.semester, sp.section
           FROM team_members tm
           JOIN student_profiles sp ON tm.student_id = sp.user_id
           WHERE tm.project_id = %s
           ORDER BY tm.joined_at ASC""",
        (project_id,)
    )
    member_count = len(members)
    available_slots = max(0, project["max_members"] - member_count)
    is_full = (member_count >= project["max_members"])

    # Logged-in student's matching accuracy
    my_skills_rows = db.query_all(
        "SELECT skill_name FROM student_skills WHERE user_id = %s ORDER BY skill_name ASC",
        (user_id,)
    )
    match_result = calculate_skill_match(required_skills, [s["skill_name"] for s in my_skills_rows])
    matched_skills = match_result["matched_skills"]
    missing_skills = match_result["missing_skills"]
    match_pct = match_result["match_percentage"]
    match_rating = match_result["match_rating"]

    is_owner = (project["owner_id"] == user_id)
    is_member = any(m["student_id"] == user_id for m in members)

    my_application = db.query_one(
        "SELECT * FROM project_applications WHERE project_id = %s AND applicant_id = %s ORDER BY created_at DESC LIMIT 1",
        (project_id, user_id)
    )
    has_pending_application = bool(my_application and my_application["status"] == "pending")

    return render_template(
        "student/project_details.html",
        project=project,
        creator=creator,
        required_skills=required_skills,
        members=members,
        member_count=member_count,
        available_slots=available_slots,
        is_full=is_full,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        match_pct=match_pct,
        match_rating=match_rating,
        is_owner=is_owner,
        is_member=is_member,
        my_application=my_application,
        has_pending_application=has_pending_application
    )


@app.route("/students/<int:user_id>")
@student_required
def view_student_profile(user_id):
    current_user_id = session["user_id"]
    if user_id == current_user_id:
        student_user = db.query_one(
            "SELECT id, role, status, created_at FROM users WHERE id = %s AND role = 'student'",
            (user_id,)
        )
    else:
        student_user = db.query_one(
            "SELECT id, role, status, created_at FROM users WHERE id = %s AND role = 'student' AND status = 'approved'",
            (user_id,)
        )
    if not student_user:
        abort(404, description="Student profile not found.")

    profile = db.query_one(
        "SELECT * FROM student_profiles WHERE user_id = %s",
        (user_id,)
    )
    if not profile:
        abort(404, description="Student profile details not available.")

    skills_rows = db.query_all(
        "SELECT skill_name FROM student_skills WHERE user_id = %s ORDER BY skill_name ASC",
        (user_id,)
    )
    skills = [s["skill_name"] for s in skills_rows]

    # Projects led by this student
    projects_led = db.query_all(
        """SELECT p.*,
                  (SELECT COUNT(*) FROM team_members WHERE project_id = p.id) as member_count
           FROM projects p
           WHERE p.owner_id = %s
           ORDER BY p.created_at DESC""",
        (user_id,)
    )
    for p in projects_led:
        s_rows = db.query_all("SELECT skill_name FROM project_required_skills WHERE project_id = %s", (p["id"],))
        p["required_skills"] = [s["skill_name"] for s in s_rows]

    from_project_id = request.args.get("from_project", type=int)
    from_project = None
    if from_project_id:
        from_project = db.query_one("SELECT id, title FROM projects WHERE id = %s", (from_project_id,))

    # Published projects where this student participated (as leader or member)
    published_projects = db.query_all(
        """SELECT p.id, p.title, p.description, p.domain, p.status, p.published_at, p.owner_id,
                  tm.role as member_role
           FROM projects p
           JOIN team_members tm ON p.id = tm.project_id
           WHERE tm.student_id = %s AND p.is_published = 1
           ORDER BY p.published_at DESC, p.created_at DESC""",
        (user_id,)
    )
    for p in published_projects:
        p["team"] = db.query_all(
            """SELECT tm.student_id, tm.role, sp.name, sp.department
               FROM team_members tm
               JOIN student_profiles sp ON tm.student_id = sp.user_id
               WHERE tm.project_id = %s
               ORDER BY (tm.student_id = %s) DESC, sp.name ASC""",
            (p["id"], p["owner_id"])
        )
        p["assigned_tasks"] = db.query_all(
            """SELECT id, title, description, status, priority, deadline
               FROM tasks
               WHERE project_id = %s AND assigned_to = %s
               ORDER BY created_at DESC""",
            (p["id"], user_id)
        )
        s_rows = db.query_all("SELECT skill_name FROM project_required_skills WHERE project_id = %s", (p["id"],))
        p["required_skills"] = [s["skill_name"] for s in s_rows]

    return render_template(
        "student/public_profile.html",
        student_user=student_user,
        profile=profile,
        skills=skills,
        projects_led=projects_led,
        published_projects=published_projects,
        from_project=from_project
    )


@app.route("/projects/<int:project_id>/apply", methods=["POST"])
@student_required
def apply_to_project(project_id):
    user_id = session["user_id"]
    fallback = url_for("view_project_details", project_id=project_id)
    next_page = safe_redirect_target(request.form.get("next") or request.referrer, fallback)
    project = db.query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    if not project:
        abort(404, description="Project not found.")

    # Student cannot apply to their own project
    if project["owner_id"] == user_id:
        flash("You cannot apply to join your own project.", "warning")
        return redirect(next_page)

    # Student cannot apply to closed project
    if project["status"] != "open":
        flash("This project is closed and not accepting applications.", "error")
        return redirect(next_page)

    # Student cannot apply to full project
    member_count_row = db.query_one(
        "SELECT COUNT(*) as count FROM team_members WHERE project_id = %s",
        (project_id,)
    )
    member_count = member_count_row["count"] if member_count_row else 0
    if member_count >= project["max_members"]:
        flash("This project team has reached maximum capacity.", "error")
        return redirect(next_page)

    # Existing team members cannot apply
    existing_member = db.query_one(
        "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
        (project_id, user_id)
    )
    if existing_member:
        flash("You are already a member of this project team.", "info")
        return redirect(next_page)

    # Students cannot submit duplicate pending applications for the same project
    pending_app = db.query_one(
        "SELECT id FROM project_applications WHERE project_id = %s AND applicant_id = %s AND status = 'pending'",
        (project_id, user_id)
    )
    if pending_app:
        flash("You already have a pending application for this project.", "warning")
        return redirect(next_page)

    message = request.form.get("message", "").strip()[:1000]
    if not message:
        flash("Please provide a brief application message explaining your interest and relevant skills.", "warning")
        return redirect(next_page)

    lock_suffix = " FOR UPDATE" if db.is_mysql else ""
    try:
        with db.transaction() as tx:
            locked_project = tx.query_one(
                f"SELECT id, title, owner_id, max_members, status FROM projects WHERE id = %s{lock_suffix}",
                (project_id,)
            )
            if not locked_project:
                abort(404, description="Project not found.")
            if locked_project["owner_id"] == user_id:
                outcome = ("warning", "You cannot apply to join your own project.")
            elif locked_project["status"] != "open":
                outcome = ("error", "This project is closed and not accepting applications.")
            else:
                existing_member = tx.query_one(
                    "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
                    (project_id, user_id)
                )
                if existing_member:
                    outcome = ("info", "You are already a member of this project team.")
                else:
                    pending_app = tx.query_one(
                        "SELECT id FROM project_applications WHERE project_id = %s AND applicant_id = %s AND status = 'pending'",
                        (project_id, user_id)
                    )
                    if pending_app:
                        outcome = ("warning", "You already have a pending application for this project.")
                    else:
                        member_count_row = tx.query_one(
                            "SELECT COUNT(*) as count FROM team_members WHERE project_id = %s",
                            (project_id,)
                        )
                        member_count = member_count_row["count"] if member_count_row else 0
                        if member_count >= locked_project["max_members"]:
                            outcome = ("error", "This project team has reached maximum capacity.")
                        else:
                            tx.execute(
                                """INSERT INTO project_applications (project_id, applicant_id, owner_id, message, status)
                                   VALUES (%s, %s, %s, %s, 'pending')""",
                                (project_id, user_id, locked_project["owner_id"], message)
                            )
                            outcome = ("created", locked_project["title"])
    except Exception as e:
        logger.exception("Error submitting application for project %s (%s)", project_id, type(e).__name__)
        flash("Could not submit application right now. Please try again.", "error")
        return redirect(next_page)

    if outcome[0] != "created":
        flash(outcome[1], outcome[0])
        return redirect(next_page)

    applicant_name = session.get("name", "A student")
    app_msg = f"{applicant_name} applied to join your project '{project['title']}'."
    create_notification(project["owner_id"], app_msg)
    _send_verified_email_notification(
        project["owner_id"],
        f"New Project Application: {project['title']}",
        app_msg
    )
    flash(f"Application submitted successfully for '{project['title']}'. The project owner will review it.", "success")
    return redirect(next_page)


# =====================================================================
# 5. Project-Specific Find Teammates (Module 6 & Section 8)
# =====================================================================

@app.route("/projects/<int:project_id>/find-teammates")
@student_required
def find_teammates(project_id):
    user_id = session["user_id"]
    project = db.query_one("SELECT * FROM projects WHERE id = %s", (project_id,))

    if not project:
        abort(404, description="Project not found.")

    # Strictly check ownership (Section 8)
    if project["owner_id"] != user_id:
        abort(403, description="Only the project owner can find teammates for this project.")

    # 1. Retrieve project required skills (normalized & deduplicated for accurate Smart Match)
    req_skills_rows = db.query_all(
        "SELECT skill_name FROM project_required_skills WHERE project_id = %s",
        (project_id,)
    )
    required_skills = parse_and_normalize_skills([s["skill_name"] for s in req_skills_rows])
    total_required = len(required_skills)

    # 2. Retrieve current members & check capacity
    members = db.query_all(
        """SELECT tm.*, sp.name, sp.department, sp.semester, sp.section
           FROM team_members tm
           JOIN student_profiles sp ON tm.student_id = sp.user_id
           WHERE tm.project_id = %s
           ORDER BY (tm.student_id = %s) DESC, sp.name ASC""",
        (project_id, project["owner_id"])
    )
    current_count = len(members)
    available_slots = max(0, project["max_members"] - current_count)
    is_full = (current_count >= project["max_members"])

    # Calculate team-level required skill coverage from existing confirmed members
    team_skills_raw = []
    for m in members:
        m_rows = db.query_all(
            "SELECT skill_name FROM student_skills WHERE user_id = %s ORDER BY skill_name ASC",
            (m["student_id"],)
        )
        m_skills = [r["skill_name"] for r in m_rows]
        m["skills"] = m_skills
        team_skills_raw.extend(m_skills)
    team_skill_coverage = calculate_skill_match(required_skills, team_skills_raw)

    # 3. Retrieve pending invitations & pending/accepted applications for this project
    pending_invites = db.query_all(
        "SELECT recipient_id FROM invitations WHERE project_id = %s AND status = 'pending'",
        (project_id,)
    )
    pending_recipient_ids = {pi["recipient_id"] for pi in pending_invites}
    excluded_apps = db.query_all(
        "SELECT applicant_id FROM project_applications WHERE project_id = %s AND status IN ('pending', 'accepted')",
        (project_id,)
    )
    excluded_applicant_ids = {pa["applicant_id"] for pa in excluded_apps}
    member_ids = {m["student_id"] for m in members}

    candidates = []

    # Project context tokens (title, description, domain, and required technologies) for profile relevance scoring
    project_context_tokens = tokenize_text(
        f"{project['title']} {project['description']} {project['domain']} {' '.join(required_skills)}"
    )

    # If project has required skills and is not closed/full, calculate top 5 match recommendations
    if total_required > 0 and not is_full and project["status"] == "open":
        # Retrieve approved, verified students only (exclude owner, pending, rejected, unverified)
        candidate_users = db.query_all(
            """SELECT u.id as user_id, sp.name, sp.department, sp.semester, sp.section, sp.bio, sp.interests
               FROM users u
               JOIN student_profiles sp ON u.id = sp.user_id
               WHERE u.role = 'student'
                 AND u.status = 'approved'
                 AND COALESCE(u.email_verified, 1) = 1
                 AND u.id != %s""",
            (user_id,)
        )

        seen_candidate_ids = set()

        for cand in candidate_users:
            cid = cand["user_id"]
            if cid in member_ids or cid in excluded_applicant_ids or cid in seen_candidate_ids:
                continue  # Exclude team members, pending/accepted applicants, and duplicate rows
            seen_candidate_ids.add(cid)

            has_pending = cid in pending_recipient_ids

            # Retrieve candidate's saved skills / languages / technologies
            cand_skills_rows = db.query_all(
                "SELECT skill_name FROM student_skills WHERE user_id = %s ORDER BY skill_name ASC",
                (cid,)
            )
            cand_skills = parse_and_normalize_skills([s["skill_name"] for s in cand_skills_rows])
            match_result = calculate_skill_match(required_skills, cand_skills)
            match_pct = match_result["match_percentage"] if match_result["match_percentage"] is not None else 0

            req_keys = {s.lower() for s in required_skills}
            additional_skills = [s for s in cand_skills if s.lower() not in req_keys]

            # Previous project experience (projects led or confirmed team memberships excluding this project)
            prev_projects = db.query_all(
                """SELECT DISTINCT p.id, p.title, p.domain, p.created_at,
                          CASE WHEN p.owner_id = %s THEN 'Lead' ELSE 'Member' END as exp_role
                   FROM projects p
                   LEFT JOIN team_members tm ON p.id = tm.project_id AND tm.student_id = %s
                   WHERE (p.owner_id = %s OR tm.student_id = %s) AND p.id != %s
                   ORDER BY p.created_at DESC LIMIT 3""",
                (cid, cid, cid, cid, project_id)
            )

            cand_interest_tokens = tokenize_text(f"{cand.get('interests') or ''} {cand.get('bio') or ''}")
            prev_proj_tokens = tokenize_text(" ".join(f"{pp['title']} {pp['domain']}" for pp in prev_projects))
            context_overlap = sorted((cand_interest_tokens | prev_proj_tokens) & project_context_tokens)

            reason_parts = [
                f"Matches {len(match_result['matched_skills'])} of {total_required} required skill(s)"
                + (f" ({', '.join(match_result['matched_skills'])})" if match_result["matched_skills"] else "")
            ]
            if context_overlap:
                reason_parts.append(f"profile interests/history align with {', '.join(context_overlap[:4])}")
            if prev_projects:
                reason_parts.append(f"{len(prev_projects)} previous project(s) recorded")
            if additional_skills:
                reason_parts.append(f"additional skills: {', '.join(additional_skills[:3])}")
            recommendation_explanation = (
                "; ".join(reason_parts)
                + ". Based on stored profile information only, not a measure of actual ability."
            )

            candidates.append({
                "user_id": cid,
                "name": cand["name"],
                "department": cand["department"],
                "semester": cand["semester"],
                "section": cand["section"],
                "bio": cand["bio"],
                "interests": (cand.get("interests") or "").strip(),
                "technical_skills": cand_skills,
                "additional_skills": additional_skills,
                "previous_projects": prev_projects,
                "context_overlap": context_overlap,
                "match_percentage": match_pct,
                "match_category": match_result["match_rating"],
                "matched_skills": match_result["matched_skills"],
                "missing_skills": match_result["missing_skills"],
                "recommendation_explanation": recommendation_explanation,
                "has_pending_invitation": has_pending,
                "has_pending_application": False,
            })

        # Sort deterministically using stored skills, aligned interests/experience, and name, then keep Top 5
        candidates.sort(
            key=lambda c: (
                -c["match_percentage"],
                -len(c["context_overlap"]),
                -len(c["previous_projects"]),
                -len(c["additional_skills"]),
                c["name"],
            )
        )
        candidates = candidates[:5]

    return render_template(
        "student/find_teammates.html",
        project=project,
        required_skills=required_skills,
        members=members,
        available_slots=available_slots,
        is_full=is_full,
        team_skill_coverage=team_skill_coverage,
        candidates=candidates
    )


# =====================================================================
# 6. Invitations & Team Membership (Module 7 & Section 9)
# =====================================================================

@app.route("/projects/<int:project_id>/invite", methods=["POST"])
@student_required
def send_invitation(project_id):
    user_id = session["user_id"]
    recipient_id = safe_int(request.form.get("recipient_id"), default=0)
    message = request.form.get("message", "").strip()[:1000]

    project = db.query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    if not project or project["owner_id"] != user_id:
        abort(403, description="Only the project owner can send invitations.")

    if recipient_id <= 0:
        flash("Please select a valid student to invite.", "error")
        return redirect(url_for("find_teammates", project_id=project_id))

    lock_suffix = " FOR UPDATE" if db.is_mysql else ""
    recipient_name = "Student"
    try:
        with db.transaction() as tx:
            locked_project = tx.query_one(
                f"SELECT id, title, owner_id, max_members, status FROM projects WHERE id = %s{lock_suffix}",
                (project_id,)
            )
            if not locked_project or locked_project["owner_id"] != user_id:
                abort(403, description="Only the project owner can send invitations.")
            if locked_project["status"] != "open":
                outcome = ("error", "Cannot invite: This project is currently closed.")
            else:
                member_count_row = tx.query_one(
                    "SELECT COUNT(*) as count FROM team_members WHERE project_id = %s",
                    (project_id,)
                )
                member_count = member_count_row["count"] if member_count_row else 0
                if member_count >= locked_project["max_members"]:
                    outcome = ("error", "Cannot invite: Project team has reached maximum capacity.")
                else:
                    recipient = tx.query_one(
                        """SELECT u.id, u.role, u.status, sp.name
                           FROM users u
                           JOIN student_profiles sp ON u.id = sp.user_id
                           WHERE u.id = %s AND u.role = 'student'""",
                        (recipient_id,)
                    )
                    if not recipient or recipient["status"] != "approved":
                        outcome = ("error", "Selected student account is not eligible.")
                    else:
                        recipient_name = recipient["name"]
                        existing_member = tx.query_one(
                            "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
                            (project_id, recipient_id)
                        )
                        if existing_member:
                            outcome = ("warning", "Student is already a member of this project.")
                        else:
                            existing_inv = tx.query_one(
                                "SELECT id FROM invitations WHERE project_id = %s AND recipient_id = %s AND status = 'pending'",
                                (project_id, recipient_id)
                            )
                            if existing_inv:
                                outcome = ("warning", "A pending invitation already exists for this student.")
                            else:
                                tx.execute(
                                    """INSERT INTO invitations (project_id, sender_id, recipient_id, message, status)
                                       VALUES (%s, %s, %s, %s, 'pending')""",
                                    (project_id, user_id, recipient_id, message)
                                )
                                outcome = ("sent", locked_project["title"])
    except Exception as e:
        logger.exception("Error sending invitation for project %s (%s)", project_id, type(e).__name__)
        flash("Could not send invitation right now. Please try again.", "error")
        return redirect(url_for("find_teammates", project_id=project_id))

    if outcome[0] != "sent":
        flash(outcome[1], outcome[0])
        return redirect(url_for("find_teammates", project_id=project_id))

    # Real notification (Section 12)
    owner_name = session.get("name", "Project Owner")
    inv_msg = f"You have received an invitation from {owner_name} to join project '{project['title']}'."
    create_notification(recipient_id, inv_msg)
    _send_verified_email_notification(
        recipient_id,
        f"Project Team Invitation: {project['title']}",
        inv_msg
    )

    flash(f"Invitation successfully sent to {recipient_name}!", "success")
    return redirect(url_for("find_teammates", project_id=project_id))

@app.route("/invitations/<int:invitation_id>/respond", methods=["POST"])
@student_required
def respond_invitation(invitation_id):
    user_id = session["user_id"]
    action = request.form.get("action", "").strip().lower()
    fallback = url_for("received_invitations")
    next_page = safe_redirect_target(request.form.get("next") or request.referrer, fallback)

    if action not in ("accept", "reject"):
        flash("Invalid invitation response action.", "error")
        return redirect(next_page)

    invitation = db.query_one("SELECT * FROM invitations WHERE id = %s", (invitation_id,))
    if not invitation:
        abort(404, description="Invitation not found.")

    # A recipient can accept or reject only their own invitation (Section 9)
    if invitation["recipient_id"] != user_id:
        abort(403, description="Unauthorized response to this invitation.")

    if invitation["status"] != "pending":
        flash("This invitation has already been processed.", "info")
        return redirect(next_page)

    project = db.query_one("SELECT * FROM projects WHERE id = %s", (invitation["project_id"],))
    student_name = session.get("name", "Student")

    if action == "reject":
        db.execute(
            "UPDATE invitations SET status = 'rejected', decided_at = CURRENT_TIMESTAMP WHERE id = %s",
            (invitation_id,)
        )
        decline_msg = f"{student_name} declined your invitation to join '{project['title']}'."
        create_notification(invitation["sender_id"], decline_msg)
        _send_verified_email_notification(
            invitation["sender_id"],
            f"Invitation Declined: {project['title']}",
            decline_msg
        )
        flash("Invitation rejected.", "info")
        return redirect(next_page)

    # Acceptance Workflow (Section 9: Atomic capacity, status, and duplicate membership enforcement)
    lock_suffix = " FOR UPDATE" if db.is_mysql else ""
    try:
        with db.transaction() as tx:
            locked_inv = tx.query_one(
                f"SELECT id, project_id, sender_id, recipient_id, status FROM invitations WHERE id = %s{lock_suffix}",
                (invitation_id,)
            )
            if not locked_inv or locked_inv["recipient_id"] != user_id:
                abort(403, description="Unauthorized response to this invitation.")
            if locked_inv["status"] != "pending":
                outcome = ("info", "This invitation has already been processed.")
            else:
                locked_project = tx.query_one(
                    f"SELECT id, title, status, max_members FROM projects WHERE id = %s{lock_suffix}",
                    (locked_inv["project_id"],)
                )
                if not locked_project:
                    outcome = ("error", "Project no longer exists.")
                elif locked_project["status"] != "open":
                    outcome = ("error", "Cannot join: This project has been closed by the owner.")
                else:
                    existing_member = tx.query_one(
                        "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
                        (locked_project["id"], user_id)
                    )
                    if existing_member:
                        tx.execute(
                            "UPDATE invitations SET status = 'accepted', decided_at = CURRENT_TIMESTAMP WHERE id = %s AND status = 'pending'",
                            (invitation_id,)
                        )
                        outcome = ("info", "You are already a member of this project.")
                    else:
                        member_count_row = tx.query_one(
                            "SELECT COUNT(*) as count FROM team_members WHERE project_id = %s",
                            (locked_project["id"],)
                        )
                        member_count = member_count_row["count"] if member_count_row else 0
                        if member_count >= locked_project["max_members"]:
                            outcome = ("error", "Cannot join: This project team has reached maximum capacity.")
                        else:
                            tx.execute(
                                "INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'member')",
                                (locked_project["id"], user_id)
                            )
                            tx.execute(
                                "UPDATE invitations SET status = 'accepted', decided_at = CURRENT_TIMESTAMP WHERE id = %s AND status = 'pending'",
                                (invitation_id,)
                            )
                            if tx.last_rowcount != 1:
                                raise RuntimeError("Invitation was already processed concurrently.")
                            outcome = ("accepted", locked_project["title"])

        if outcome[0] == "accepted":
            project_title = outcome[1]
            accept_inv_msg = f"{student_name} accepted your invitation and joined '{project_title}'!"
            create_notification(invitation["sender_id"], accept_inv_msg)
            _send_verified_email_notification(
                invitation["sender_id"],
                f"Invitation Accepted: {project_title}",
                accept_inv_msg
            )
            flash(f"Success! You have joined '{project_title}'.", "success")
        else:
            flash(outcome[1], outcome[0])
    except Exception as e:
        logger.exception("Error accepting invitation %s (%s)", invitation_id, type(e).__name__)
        flash("Could not join this project right now. Please try again.", "error")

    return redirect(next_page)


@app.route("/invitations")
@app.route("/invitations/received")
@student_required
def received_invitations():
    user_id = session["user_id"]
    status_filter = request.args.get("status", "").strip().lower()
    if status_filter not in ("pending", "accepted", "rejected"):
        status_filter = "all"

    # Base query for invitations addressed to the logged-in student
    base_sql = """
        SELECT i.*, p.title as project_title, p.domain as project_domain,
               p.description as project_description, p.max_members, p.status as project_status,
               sp.name as owner_name, sp.department as owner_department,
               (SELECT COUNT(*) FROM team_members WHERE project_id = p.id) as current_member_count
        FROM invitations i
        JOIN projects p ON i.project_id = p.id
        JOIN users u ON i.sender_id = u.id
        JOIN student_profiles sp ON u.id = sp.user_id
        WHERE i.recipient_id = %s
    """
    params = [user_id]
    if status_filter in ("pending", "accepted", "rejected"):
        base_sql += " AND i.status = %s"
        params.append(status_filter)

    base_sql += " ORDER BY (CASE WHEN i.status = 'pending' THEN 1 ELSE 2 END), i.created_at DESC"
    invitations = db.query_all(base_sql, params)

    for inv in invitations:
        req_rows = db.query_all(
            "SELECT skill_name FROM project_required_skills WHERE project_id = %s",
            (inv["project_id"],)
        )
        inv["required_skills"] = [r["skill_name"] for r in req_rows]
        inv["available_slots"] = max(0, inv["max_members"] - inv["current_member_count"])
        inv["is_full"] = (inv["current_member_count"] >= inv["max_members"])

    # Query counts for all 3 filters + total
    counts_raw = db.query_all(
        """SELECT status, COUNT(*) as cnt
           FROM invitations
           WHERE recipient_id = %s
           GROUP BY status""",
        (user_id,)
    )
    counts = {"all": 0, "pending": 0, "accepted": 0, "rejected": 0}
    for r in counts_raw:
        st = r["status"]
        if st in counts:
            counts[st] = r["cnt"]
        counts["all"] += r["cnt"]

    return render_template(
        "student/received_invitations.html",
        invitations=invitations,
        status_filter=status_filter,
        counts=counts
    )


@app.route("/invitations/sent")
@student_required
def sent_invitations():
    user_id = session["user_id"]
    status_filter = request.args.get("status", "").strip().lower()
    if status_filter not in ("pending", "accepted", "rejected"):
        status_filter = "all"

    # Base query for invitations sent by the logged-in student
    base_sql = """
        SELECT i.*, p.title as project_title, p.domain as project_domain,
               p.description as project_description, p.max_members,
               sp.name as recipient_name, sp.department as recipient_department,
               sp.semester as recipient_semester, sp.section as recipient_section,
               sp.bio as recipient_bio,
               (SELECT COUNT(*) FROM team_members WHERE project_id = p.id) as current_member_count
        FROM invitations i
        JOIN projects p ON i.project_id = p.id
        JOIN users u ON i.recipient_id = u.id
        JOIN student_profiles sp ON u.id = sp.user_id
        WHERE i.sender_id = %s
    """
    params = [user_id]
    if status_filter in ("pending", "accepted", "rejected"):
        base_sql += " AND i.status = %s"
        params.append(status_filter)

    base_sql += " ORDER BY (CASE WHEN i.status = 'pending' THEN 1 ELSE 2 END), i.created_at DESC"
    invitations = db.query_all(base_sql, params)

    for inv in invitations:
        skills_rows = db.query_all(
            "SELECT skill_name FROM student_skills WHERE user_id = %s ORDER BY skill_name ASC",
            (inv["recipient_id"],)
        )
        inv["recipient_skills"] = [s["skill_name"] for s in skills_rows]
        inv["available_slots"] = max(0, inv["max_members"] - inv["current_member_count"])
        inv["is_full"] = (inv["current_member_count"] >= inv["max_members"])

    # Query counts for all 3 filters + total
    counts_raw = db.query_all(
        """SELECT status, COUNT(*) as cnt
           FROM invitations
           WHERE sender_id = %s
           GROUP BY status""",
        (user_id,)
    )
    counts = {"all": 0, "pending": 0, "accepted": 0, "rejected": 0}
    for r in counts_raw:
        st = r["status"]
        if st in counts:
            counts[st] = r["cnt"]
        counts["all"] += r["cnt"]

    return render_template(
        "student/sent_invitations.html",
        invitations=invitations,
        status_filter=status_filter,
        counts=counts
    )


@app.route("/applications/<int:application_id>/decide", methods=["POST"])
@student_required
def decide_project_application(application_id):
    user_id = session["user_id"]
    action = request.form.get("action", "").strip().lower()

    if action not in ("accept", "reject"):
        flash("Invalid application decision.", "error")
        return redirect(url_for("student_dashboard"))

    app_record = db.query_one("SELECT * FROM project_applications WHERE id = %s", (application_id,))
    if not app_record:
        abort(404, description="Application not found.")

    # Only the project owner can accept or reject applications for their project
    if app_record["owner_id"] != user_id:
        abort(403, description="Only the project creator can accept or reject applications for this project.")

    if app_record["status"] != "pending":
        flash("This application has already been processed.", "info")
        return redirect(url_for("student_dashboard"))

    project = db.query_one("SELECT * FROM projects WHERE id = %s", (app_record["project_id"],))
    applicant_profile = db.query_one("SELECT * FROM student_profiles WHERE user_id = %s", (app_record["applicant_id"],))
    applicant_name = applicant_profile["name"] if applicant_profile else "Applicant"

    if action == "reject":
        db.execute(
            "UPDATE project_applications SET status = 'rejected', decided_at = CURRENT_TIMESTAMP WHERE id = %s",
            (application_id,)
        )
        decline_app_msg = f"Your application to join '{project['title']}' was declined by the project owner."
        create_notification(app_record["applicant_id"], decline_app_msg)
        _send_verified_email_notification(
            app_record["applicant_id"],
            f"Application Update: {project['title']}",
            decline_app_msg
        )
        flash("Application rejected.", "info")
        return redirect(url_for("student_dashboard"))

    # Accept applicant atomically with row locking (MySQL FOR UPDATE / SQLite BEGIN IMMEDIATE)
    lock_suffix = " FOR UPDATE" if db.is_mysql else ""
    try:
        with db.transaction() as tx:
            locked_app = tx.query_one(
                f"SELECT id, project_id, applicant_id, owner_id, status FROM project_applications WHERE id = %s{lock_suffix}",
                (application_id,)
            )
            if not locked_app or locked_app["owner_id"] != user_id:
                abort(403, description="Only the project creator can accept or reject applications for this project.")
            if locked_app["status"] != "pending":
                outcome = ("info", "This application has already been processed.")
            else:
                locked_project = tx.query_one(
                    f"SELECT id, title, status, max_members FROM projects WHERE id = %s{lock_suffix}",
                    (locked_app["project_id"],)
                )
                if not locked_project:
                    outcome = ("error", "Project no longer exists.")
                elif locked_project["status"] != "open":
                    outcome = ("error", "Cannot accept applicant: This project is closed.")
                else:
                    existing_member = tx.query_one(
                        "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
                        (locked_project["id"], locked_app["applicant_id"])
                    )
                    if existing_member:
                        tx.execute(
                            "UPDATE project_applications SET status = 'accepted', decided_at = CURRENT_TIMESTAMP WHERE id = %s AND status = 'pending'",
                            (application_id,)
                        )
                        outcome = ("info", f"{applicant_name} is already a member of this project.")
                    else:
                        member_count_row = tx.query_one(
                            "SELECT COUNT(*) as count FROM team_members WHERE project_id = %s",
                            (locked_project["id"],)
                        )
                        member_count = member_count_row["count"] if member_count_row else 0
                        if member_count >= locked_project["max_members"]:
                            outcome = ("error", "Cannot accept applicant: This project team has reached maximum capacity.")
                        else:
                            tx.execute(
                                "INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'member')",
                                (locked_project["id"], locked_app["applicant_id"])
                            )
                            tx.execute(
                                "UPDATE project_applications SET status = 'accepted', decided_at = CURRENT_TIMESTAMP WHERE id = %s AND status = 'pending'",
                                (application_id,)
                            )
                            if tx.last_rowcount != 1:
                                raise RuntimeError("Application was already processed concurrently.")
                            outcome = ("accepted", locked_project["title"])

        if outcome[0] == "accepted":
            project_title = outcome[1]
            accept_app_msg = f"Congratulations! Your application to join '{project_title}' was accepted by the project owner!"
            create_notification(app_record["applicant_id"], accept_app_msg)
            _send_verified_email_notification(
                app_record["applicant_id"],
                f"Application Accepted: {project_title}",
                accept_app_msg
            )
            flash(f"Application accepted! {applicant_name} has been added to '{project_title}'.", "success")
        else:
            flash(outcome[1], outcome[0])
    except Exception as e:
        logger.exception("Error accepting application %s (%s)", application_id, type(e).__name__)
        flash("Could not process this application right now. Please try again.", "error")

    return redirect(url_for("student_dashboard"))


@app.route("/projects/<int:project_id>/originality-check", methods=["GET", "POST"])
@student_required
def recheck_project_originality(project_id):
    user_id = session["user_id"]
    project = db.query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    if not project:
        abort(404, description="Project not found.")

    if project["owner_id"] != user_id:
        abort(403, description="Only the project owner can check originality for this project.")

    # Redirect to the main originality checker prefilled with this project, excluding it from self-comparison
    return redirect(url_for("originality_checker", project_id=project_id, title=project["title"], description=project["description"]))


# =====================================================================
# 7. Student Dashboard (Module 8 & Section 10)
# =====================================================================

@app.route("/student/dashboard")
@student_required
def student_dashboard():
    user_id = session["user_id"]
    profile = db.query_one("SELECT * FROM student_profiles WHERE user_id = %s", (user_id,))

    # 1. Projects I Lead
    projects_lead = db.query_all(
        """SELECT p.*,
                  (SELECT COUNT(*) FROM team_members WHERE project_id = p.id) as member_count
           FROM projects p
           WHERE p.owner_id = %s
           ORDER BY p.created_at DESC""",
        (user_id,)
    )
    for p in projects_lead:
        s_rows = db.query_all("SELECT skill_name FROM project_required_skills WHERE project_id = %s", (p["id"],))
        p["required_skills"] = [s["skill_name"] for s in s_rows]
        p["available_slots"] = max(0, p["max_members"] - p["member_count"])
        p["is_full"] = (p["member_count"] >= p["max_members"])

    # 2. Projects I've Joined (show all non-owner memberships regardless of role casing/customization)
    projects_joined = db.query_all(
        """SELECT p.*, sp.name as owner_name,
                  (SELECT COUNT(*) FROM team_members WHERE project_id = p.id) as member_count
           FROM team_members tm
           JOIN projects p ON tm.project_id = p.id
           JOIN users u ON p.owner_id = u.id
           JOIN student_profiles sp ON u.id = sp.user_id
           WHERE tm.student_id = %s AND p.owner_id != %s
           ORDER BY tm.joined_at DESC""",
        (user_id, user_id)
    )
    for p in projects_joined:
        p["available_slots"] = max(0, p["max_members"] - p["member_count"])
        p["is_full"] = (p["member_count"] >= p["max_members"])

    # 3. Project Applications Received
    applications_received = db.query_all(
        """SELECT a.*, p.title as project_title, p.max_members,
                  sp.name as applicant_name, sp.department as applicant_department,
                  sp.semester as applicant_semester, sp.section as applicant_section,
                  (SELECT COUNT(*) FROM team_members WHERE project_id = p.id) as current_member_count
           FROM project_applications a
           JOIN projects p ON a.project_id = p.id
           JOIN users u ON a.applicant_id = u.id
           JOIN student_profiles sp ON u.id = sp.user_id
           WHERE a.owner_id = %s
           ORDER BY (CASE WHEN a.status = 'pending' THEN 1 ELSE 2 END), a.created_at DESC""",
        (user_id,)
    )
    received_app_counts = {"all": len(applications_received), "pending": 0, "accepted": 0, "rejected": 0}
    for app_item in applications_received:
        st = app_item.get("status")
        if st in received_app_counts:
            received_app_counts[st] += 1
        app_item["available_slots"] = max(0, app_item["max_members"] - app_item["current_member_count"])
        app_item["is_full"] = (app_item["current_member_count"] >= app_item["max_members"])
        app_skills_rows = db.query_all(
            "SELECT skill_name FROM student_skills WHERE user_id = %s ORDER BY skill_name ASC",
            (app_item["applicant_id"],)
        )
        app_skills = [s["skill_name"] for s in app_skills_rows]
        app_item["applicant_skills"] = app_skills

        req_rows = db.query_all(
            "SELECT skill_name FROM project_required_skills WHERE project_id = %s",
            (app_item["project_id"],)
        )
        match_result = calculate_skill_match([r["skill_name"] for r in req_rows], app_skills)
        app_item["match_percentage"] = match_result["match_percentage"] if match_result["match_percentage"] is not None else 0
        app_item["match_rating"] = match_result["match_rating"]
        app_item["matched_skills"] = match_result["matched_skills"]
        app_item["missing_skills"] = match_result["missing_skills"]

    # 4. My Submitted Applications
    my_applications = db.query_all(
        """SELECT a.*, p.title as project_title, sp.name as owner_name
           FROM project_applications a
           JOIN projects p ON a.project_id = p.id
           JOIN users u ON a.owner_id = u.id
           JOIN student_profiles sp ON u.id = sp.user_id
           WHERE a.applicant_id = %s
           ORDER BY a.created_at DESC""",
        (user_id,)
    )
    my_app_counts = {"all": len(my_applications), "pending": 0, "accepted": 0, "rejected": 0}
    for app_sub in my_applications:
        st = app_sub.get("status")
        if st in my_app_counts:
            my_app_counts[st] += 1

    # 5. Invitations Received
    invitations = db.query_all(
        """SELECT i.*, p.title as project_title, sp.name as sender_name
           FROM invitations i
           JOIN projects p ON i.project_id = p.id
           JOIN users u ON i.sender_id = u.id
           JOIN student_profiles sp ON u.id = sp.user_id
           WHERE i.recipient_id = %s
           ORDER BY i.created_at DESC""",
        (user_id,)
    )

    # 6. Automatic Originality Check Results for Projects I Lead
    originality_checks = db.query_all(
        """SELECT oc.*, p.title as project_title
           FROM project_originality_checks oc
           JOIN projects p ON oc.project_id = p.id
           WHERE oc.checked_by = %s
           ORDER BY oc.created_at DESC""",
        (user_id,)
    )

    # 7. Notifications (with unread count from existing is_read column)
    notifications = db.query_all(
        "SELECT * FROM notifications WHERE user_id = %s ORDER BY created_at DESC LIMIT 20",
        (user_id,)
    )
    unread_row = db.query_one(
        "SELECT COUNT(*) as count FROM notifications WHERE user_id = %s AND is_read = 0",
        (user_id,)
    )
    unread_notification_count = unread_row["count"] if unread_row else 0

    # 8. Task Progress for authorized projects
    my_tasks = db.query_all(
        """SELECT t.*, p.title as project_title, sp.name as assignee_name
           FROM tasks t
           JOIN projects p ON t.project_id = p.id
           JOIN team_members tm ON p.id = tm.project_id
           LEFT JOIN users u ON t.assigned_to = u.id
           LEFT JOIN student_profiles sp ON u.id = sp.user_id
           WHERE tm.student_id = %s
           ORDER BY t.created_at DESC LIMIT 10""",
        (user_id,)
    )

    return render_template(
        "student/dashboard.html",
        profile=profile,
        projects_lead=projects_lead,
        projects_joined=projects_joined,
        applications_received=applications_received,
        received_app_counts=received_app_counts,
        my_applications=my_applications,
        my_app_counts=my_app_counts,
        originality_checks=originality_checks,
        invitations=invitations,
        notifications=notifications,
        unread_notification_count=unread_notification_count,
        my_tasks=my_tasks
    )


@app.route("/notifications/<int:notification_id>/read", methods=["POST"])
@student_required
def mark_notification_read(notification_id):
    user_id = session["user_id"]
    notif = db.query_one("SELECT id, user_id FROM notifications WHERE id = %s", (notification_id,))
    if not notif:
        abort(404, description="Notification not found.")
    if notif["user_id"] != user_id:
        abort(403, description="Unauthorized to modify this notification.")
    db.execute("UPDATE notifications SET is_read = 1 WHERE id = %s AND user_id = %s", (notification_id, user_id))
    return redirect(url_for("student_dashboard"))


@app.route("/notifications/read-all", methods=["POST"])
@student_required
def mark_all_notifications_read():
    user_id = session["user_id"]
    db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = %s AND is_read = 0", (user_id,))
    flash("All notifications marked as read.", "info")
    return redirect(url_for("student_dashboard"))


# =====================================================================
# 8. Project Workspace & Tasks (Module 9 & Section 11)
# =====================================================================

@app.route("/projects/<int:project_id>/workspace")
@student_required
def project_workspace(project_id):
    user_id = session["user_id"]

    # Only authorized project members may view the workspace (Section 11)
    membership = db.query_one(
        "SELECT * FROM team_members WHERE project_id = %s AND student_id = %s",
        (project_id, user_id)
    )
    if not membership:
        abort(403, description="Access restricted: You are not an accepted member of this project.")

    project = db.query_one(
        """SELECT p.*, sp.name as owner_name
           FROM projects p
           JOIN users u ON p.owner_id = u.id
           JOIN student_profiles sp ON u.id = sp.user_id
           WHERE p.id = %s""",
        (project_id,)
    )
    if not project:
        abort(404, description="Project not found.")

    is_owner = (project["owner_id"] == user_id)

    # Team members
    members = db.query_all(
        """SELECT tm.*, sp.name, sp.department, sp.semester
           FROM team_members tm
           JOIN student_profiles sp ON tm.student_id = sp.user_id
           WHERE tm.project_id = %s
           ORDER BY (tm.student_id = %s) DESC, sp.name ASC""",
        (project_id, project["owner_id"])
    )

    # Required skills
    req_skills = [
        r["skill_name"] for r in
        db.query_all("SELECT skill_name FROM project_required_skills WHERE project_id = %s", (project_id,))
    ]

    # Tasks
    tasks = db.query_all(
        """SELECT t.*, sp.name as assignee_name
           FROM tasks t
           LEFT JOIN users u ON t.assigned_to = u.id
           LEFT JOIN student_profiles sp ON u.id = sp.user_id
           WHERE t.project_id = %s
           ORDER BY t.created_at DESC""",
        (project_id,)
    )

    total_tasks = len(tasks)
    todo_tasks = sum(1 for t in tasks if t["status"] == "to_do")
    in_progress_tasks = sum(1 for t in tasks if t["status"] == "in_progress")
    completed_tasks = sum(1 for t in tasks if t["status"] == "completed")
    progress_pct = int(round((completed_tasks / total_tasks) * 100)) if total_tasks > 0 else 0
    available_slots = max(0, project["max_members"] - len(members))
    is_full = (len(members) >= project["max_members"])

    return render_template(
        "student/workspace.html",
        project=project,
        is_owner=is_owner,
        members=members,
        available_slots=available_slots,
        is_full=is_full,
        required_skills=req_skills,
        tasks=tasks,
        total_tasks=total_tasks,
        todo_tasks=todo_tasks,
        in_progress_tasks=in_progress_tasks,
        completed_tasks=completed_tasks,
        progress_pct=progress_pct
    )

@app.route("/projects/<int:project_id>/finalize-team", methods=["GET", "POST"])
@student_required
def finalize_team(project_id):
    user_id = session["user_id"]

    project = db.query_one(
        """SELECT p.*, sp.name as owner_name
           FROM projects p
           JOIN users u ON p.owner_id = u.id
           JOIN student_profiles sp ON u.id = sp.user_id
           WHERE p.id = %s""",
        (project_id,)
    )
    if not project:
        abort(404, description="Project not found.")

    if project["owner_id"] != user_id:
        flash("Only the project leader can finalize the team and assign roles.", "error")
        return redirect(url_for("project_workspace", project_id=project_id))

    if request.method == "POST":
        # 1. Team Completed: retrieve confirmed members belonging to this team
        member_rows = db.query_all(
            "SELECT student_id FROM team_members WHERE project_id = %s",
            (project_id,)
        )
        valid_member_ids = {m["student_id"] for m in member_rows}

        if not valid_member_ids:
            flash("No confirmed team members found for this project.", "error")
            return redirect(url_for("project_workspace", project_id=project_id))

        # 2. Assign Roles: validate and save role assignments to MySQL
        for s_id in valid_member_ids:
            role_choice = request.form.get(f"role_{s_id}", "").strip()
            custom_role = request.form.get(f"custom_role_{s_id}", "").strip()

            if role_choice == "Custom":
                assigned_role = custom_role if custom_role else "Specialist"
            elif role_choice:
                assigned_role = role_choice
            else:
                assigned_role = "Member"

            db.execute(
                "UPDATE team_members SET role = %s WHERE project_id = %s AND student_id = %s",
                (assigned_role, project_id, s_id)
            )

        # 3. Assign Tasks: validate and save new tasks with priority and deadline
        titles = request.form.getlist("new_task_title[]")
        assignees = request.form.getlist("new_task_assignee[]")
        priorities = request.form.getlist("new_task_priority[]")
        deadlines = request.form.getlist("new_task_deadline[]")
        descs = request.form.getlist("new_task_desc[]")

        created_tasks_count = 0
        for i in range(len(titles)):
            task_title = titles[i].strip() if i < len(titles) else ""
            if not task_title:
                continue

            assignee_val = assignees[i].strip() if i < len(assignees) else ""
            assignee_id = None
            if assignee_val:
                try:
                    aid = int(assignee_val)
                    if aid in valid_member_ids:
                        assignee_id = aid
                except (ValueError, TypeError):
                    assignee_id = None

            priority_val = priorities[i].strip().lower() if i < len(priorities) else "medium"
            if priority_val not in ("low", "medium", "high"):
                priority_val = "medium"

            deadline_val = deadlines[i].strip() if i < len(deadlines) else ""
            deadline_str, deadline_err = _validate_deadline(deadline_val)
            if deadline_err:
                deadline_str = None

            task_desc = descs[i].strip() if i < len(descs) else ""

            db.execute(
                """INSERT INTO tasks (project_id, title, description, assigned_to, status, priority, deadline, created_by)
                   VALUES (%s, %s, %s, %s, 'to_do', %s, %s, %s)""",
                (project_id, task_title, task_desc, assignee_id, priority_val, deadline_str, user_id)
            )
            created_tasks_count += 1

            if assignee_id and assignee_id != user_id:
                task_msg = f"You have been assigned task '{task_title}' for project '{project['title']}'."
                create_notification(assignee_id, task_msg)
                _send_verified_email_notification(
                    assignee_id,
                    f"New Task Assigned: {project['title']}",
                    task_msg
                )

        # 4. Save to MySQL & Publish Project
        publish_now = request.form.get("publish_now", "0") in ("1", "true", "True")
        if publish_now:
            db.execute(
                "UPDATE projects SET is_published = 1, published_at = CURRENT_TIMESTAMP WHERE id = %s",
                (project_id,)
            )
            for s_id in valid_member_ids:
                if s_id != user_id:
                    pub_msg = f"Project '{project['title']}' has been finalized and published! It is now featured on your student profile."
                    create_notification(s_id, pub_msg)
                    _send_verified_email_notification(
                        s_id,
                        f"Project Published: {project['title']}",
                        pub_msg
                    )
            success_msg = f"Project '{project['title']}' has been finalized, saved to the database, and successfully published to participating students' profiles!"
        else:
            success_msg = f"Roles and tasks for '{project['title']}' have been saved as draft."

        is_ajax = (request.headers.get("X-Requested-With") == "XMLHttpRequest" or
                   request.content_type == "application/json" or
                   request.accept_mimetypes.best == "application/json")

        if is_ajax:
            return jsonify({
                "success": True,
                "message": success_msg,
                "redirect_url": url_for("project_workspace", project_id=project_id)
            })
        else:
            flash(success_msg, "success")
            return redirect(url_for("project_workspace", project_id=project_id))

    # GET: Retrieve confirmed members & existing tasks
    members = db.query_all(
        """SELECT tm.*, sp.name, sp.department, sp.semester
           FROM team_members tm
           JOIN student_profiles sp ON tm.student_id = sp.user_id
           WHERE tm.project_id = %s
           ORDER BY (tm.student_id = %s) DESC, sp.name ASC""",
        (project_id, user_id)
    )

    existing_tasks = db.query_all(
        """SELECT t.*, sp.name as assignee_name
           FROM tasks t
           LEFT JOIN users u ON t.assigned_to = u.id
           LEFT JOIN student_profiles sp ON u.id = sp.user_id
           WHERE t.project_id = %s
           ORDER BY t.created_at DESC""",
        (project_id,)
    )

    return render_template(
        "student/finalize_team.html",
        project=project,
        members=members,
        existing_tasks=existing_tasks
    )

@app.route("/projects/<int:project_id>/tasks/create", methods=["POST"])
@student_required
def create_task(project_id):
    user_id = session["user_id"]

    project = db.query_one("SELECT id, title, owner_id FROM projects WHERE id = %s", (project_id,))
    if not project:
        abort(404, description="Project not found.")

    # Only the project owner / team lead may create and assign tasks
    if project["owner_id"] != user_id:
        abort(403, description="Only the project owner / team lead can create and assign tasks.")

    # Verify owner membership record exists on this project
    membership = db.query_one(
        "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
        (project_id, user_id)
    )
    if not membership:
        abort(403, description="Unauthorized to add tasks to this project.")

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    assigned_to_raw = request.form.get("assigned_to", "").strip()
    status = request.form.get("status", "to_do").strip().lower()
    if status not in ("to_do", "in_progress", "completed"):
        flash("Invalid task status.", "error")
        return redirect(url_for("project_workspace", project_id=project_id))

    priority = request.form.get("priority", "medium").strip().lower()
    if priority not in ("low", "medium", "high"):
        priority = "medium"
    deadline_raw = request.form.get("deadline", "").strip()
    deadline, deadline_err = _validate_deadline(deadline_raw)
    if deadline_err:
        flash(deadline_err, "error")
        return redirect(url_for("project_workspace", project_id=project_id))

    if not title:
        flash("Task title is required.", "error")
        return redirect(url_for("project_workspace", project_id=project_id))

    assigned_to = None
    if assigned_to_raw:
        assigned_to = safe_int(assigned_to_raw, default=None)
        if assigned_to is None:
            flash("Invalid task assignee selected.", "error")
            return redirect(url_for("project_workspace", project_id=project_id))
        # Verify assignee is an authorized member of this project
        assignee_member = db.query_one(
            "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
            (project_id, assigned_to)
        )
        if not assignee_member:
            flash("Selected assignee is not an authorized project member.", "error")
            return redirect(url_for("project_workspace", project_id=project_id))

    db.execute(
        """INSERT INTO tasks (project_id, title, description, assigned_to, status, priority, deadline, created_by)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (project_id, title, description, assigned_to, status, priority, deadline, user_id)
    )

    # Real notification on assignment (Section 12)
    if assigned_to and assigned_to != user_id:
        task_msg = f"You were assigned task '{title}' in project '{project['title']}'."
        create_notification(assigned_to, task_msg)
        _send_verified_email_notification(
            assigned_to,
            f"New Task Assigned: {project['title']}",
            task_msg
        )

    flash("Task created successfully.", "success")
    return redirect(url_for("project_workspace", project_id=project_id))

@app.route("/tasks/<int:task_id>/status", methods=["POST"])
@student_required
def update_task_status(task_id):
    user_id = session["user_id"]
    new_status = request.form.get("status", "").strip().lower()

    if new_status not in ("to_do", "in_progress", "completed"):
        flash("Invalid task status.", "error")
        return redirect(url_for("student_dashboard"))

    task = db.query_one("SELECT * FROM tasks WHERE id = %s", (task_id,))
    if not task:
        abort(404, description="Task not found.")

    project = db.query_one("SELECT id, title, owner_id FROM projects WHERE id = %s", (task["project_id"],))
    if not project:
        abort(404, description="Project not found.")

    # Verify team membership (blocks cross-team task modification)
    membership = db.query_one(
        "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
        (task["project_id"], user_id)
    )
    if not membership:
        abort(403, description="Unauthorized to update this task.")

    # Only the project owner / team lead or the assigned member may update task status
    is_owner = (project["owner_id"] == user_id)
    is_assignee = (task["assigned_to"] is not None and task["assigned_to"] == user_id)
    if not (is_owner or is_assignee):
        abort(403, description="You can only update the status of tasks assigned to you.")

    db.execute(
        "UPDATE tasks SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
        (new_status, task_id)
    )
    if new_status == "completed" and task["status"] != "completed" and user_id != project["owner_id"]:
        member_name = session.get("name", "A team member")
        create_notification(
            project["owner_id"],
            f"{member_name} marked task '{task['title']}' as Completed in '{project['title']}'."
        )
    flash("Task status updated.", "info")
    return redirect(url_for("project_workspace", project_id=task["project_id"]))


# =====================================================================
# 9. Originality Checker & Web Evidence Engine (Modules 10 & 13)
# =====================================================================

def search_college_projects(title: str, description: str = "", exclude_project_id: int = None) -> list:
    """
    Compares the submitted project concept against all eligible student project records stored in MySQL/SQLite.
    - Excludes exclude_project_id if specified (no self-comparison).
    - Includes projects across all academic years, whether open, in-progress, or closed.
    - Compares titles, descriptions, categories/domains, and technical stacks.
    - Never exposes source code, private team discussions, or confidential student details.
    """
    if exclude_project_id:
        projects = db.query_all(
            """SELECT p.id, p.title, p.description, p.domain, p.status, p.created_at,
                      COALESCE(sp.name, 'Historical Senior Project Archive') as owner_name,
                      u.role as owner_role
               FROM projects p
               JOIN users u ON p.owner_id = u.id
               LEFT JOIN student_profiles sp ON u.id = sp.user_id
               WHERE p.id != %s
               ORDER BY p.created_at DESC""",
            (exclude_project_id,)
        )
    else:
        projects = db.query_all(
            """SELECT p.id, p.title, p.description, p.domain, p.status, p.created_at,
                      COALESCE(sp.name, 'Historical Senior Project Archive') as owner_name,
                      u.role as owner_role
               FROM projects p
               JOIN users u ON p.owner_id = u.id
               LEFT JOIN student_profiles sp ON u.id = sp.user_id
               ORDER BY p.created_at DESC"""
        )

    input_tokens = tokenize_text(title + " " + (description or ""))
    input_skills_lower = {sk.lower(): sk for sk in _extract_mentioned_skills((title or "") + " " + (description or ""))}
    college_matches = []

    for p in projects:
        skills = db.query_all(
            "SELECT skill_name FROM project_required_skills WHERE project_id = %s",
            (p["id"],)
        )
        tech_list = [s["skill_name"] for s in skills]
        tech_str = ", ".join(tech_list)

        combined_target = p["title"] + " " + (p["description"] or "") + " " + (p["domain"] or "") + " " + tech_str
        target_tokens = tokenize_text(combined_target)

        union_tokens = input_tokens.union(target_tokens)
        intersection_tokens = input_tokens.intersection(target_tokens)
        if union_tokens:
            jaccard = len(intersection_tokens) / len(union_tokens)
            score_pct = int(round(jaccard * 100))
        else:
            score_pct = 0

        # Explainable breakdown: shared keywords, common technologies, and key differences
        common_tech = [
            t for t in tech_list
            if t.lower() in input_skills_lower or t.lower() in (title + " " + (description or "")).lower()
        ]
        matched_keywords = sorted(intersection_tokens)[:12]
        submitted_diff_keywords = sorted(input_tokens.difference(target_tokens))[:10]
        existing_diff_keywords = sorted(target_tokens.difference(input_tokens))[:10]

        # Ratings (70-100 High, 40-69 Moderate, 0-39 Low)
        if score_pct >= 70:
            level = "High Similarity"
        elif score_pct >= 40:
            level = "Moderate Similarity"
        else:
            level = "Low Similarity"

        is_reference = ((p.get("owner_role") or "").strip().lower() == "admin") or (
            "[Historical Reference]" in (p.get("description") or "")
        )

        college_matches.append({
            "id": p["id"],
            "title": p["title"],
            "description": p["description"],
            "domain": p["domain"],
            "technologies": tech_str,
            "status": p["status"],
            "owner_name": p["owner_name"],
            "is_reference": is_reference,
            "score": score_pct,
            "level": level,
            "matched_keywords": matched_keywords,
            "common_technologies": common_tech,
            "submitted_diff_keywords": submitted_diff_keywords,
            "existing_diff_keywords": existing_diff_keywords,
        })

    # Sort descending by similarity score
    college_matches.sort(key=lambda m: (-m["score"], m["title"]))
    return college_matches


def search_external_projects(title: str, description: str = "", max_results: int = 5) -> tuple:
    """
    Searches external sources (public open-source software project repositories and configurable search APIs)
    using the submitted title and key descriptive phrases.
    Returns (results_list, error_message).
    """
    raw_words = re.findall(r"[a-zA-Z0-9]+", title.lower())
    kw = [w for w in raw_words if w not in STOPWORDS and len(w) > 2]
    if not kw:
        desc_words = re.findall(r"[a-zA-Z0-9]+", (description or "").lower())
        kw = [w for w in desc_words if w not in STOPWORDS and len(w) > 2][:4]

    query_str = " ".join(kw[:5]) if kw else title.strip()
    q = urllib.parse.quote_plus(query_str)
    url = f"https://api.github.com/search/repositories?q={q}+in:name,description&sort=stars&order=desc&per_page={max_results}"

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "StudentProjectFinder/2.0 (Academic Idea Originality Checker)",
            "Accept": "application/vnd.github.v3+json"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            items = data.get("items", [])
            results = []
            input_tokens = tokenize_text(title + " " + (description or ""))

            for item in items[:max_results]:
                name = item.get("name", "").replace("-", " ").replace("_", " ").title()
                raw_desc = (item.get("description") or "").strip()
                desc = raw_desc[:280] if raw_desc else f"Public open-source repository ({item.get('language') or 'Software Architecture'})."

                # Calculate Jaccard similarity estimate only when sufficient text is retrieved
                ext_tokens = tokenize_text(name + " " + desc)
                if len(ext_tokens) >= 3 and len(input_tokens) > 0:
                    union_len = len(input_tokens.union(ext_tokens))
                    intersection_len = len(input_tokens.intersection(ext_tokens))
                    sim_pct = int(round((intersection_len / union_len) * 100)) if union_len > 0 else 0
                else:
                    sim_pct = None

                results.append({
                    "title": name,
                    "source_website": "GitHub Public Repositories",
                    "domain": "github.com",
                    "url": item.get("html_url", ""),
                    "snippet": desc,
                    "stars": item.get("stargazers_count", 0),
                    "language": item.get("language") or "General",
                    "similarity_percentage": sim_pct
                })
            return (results, None)
    except Exception as e:
        logger.warning("External repository search failed (%s): %s", type(e).__name__, e)
        return ([], "External repository search is temporarily unavailable.")


def _extract_mentioned_skills(text: str) -> list:
    """Deterministically extract recognizable skills referenced in the submitted project text."""
    lowered = (text or "").lower()
    found = []
    seen = set()
    for alias, canonical in SKILL_ALIASES.items():
        if canonical.lower() in seen:
            continue
        pattern = r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            seen.add(canonical.lower())
            found.append(canonical)
    # Also detect a small set of core stack terms common in student projects
    for term, label in (
        ("flask", "Flask"),
        ("django", "Django"),
        ("mysql", "MySQL"),
        ("sqlite", "SQLite"),
        ("rest api", "REST API"),
        ("api", "API Development"),
        ("bootstrap", "Bootstrap"),
        ("git", "Git"),
        ("testing", "Testing"),
        ("security", "Security"),
        ("database", "Database Design"),
    ):
        if label.lower() in seen:
            continue
        pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            seen.add(label.lower())
            found.append(label)
    return found


def generate_idea_enhancements(title: str, description: str, college_matches: list, external_matches: list) -> dict:
    """
    Deterministically generates practical, relevant project-improvement and team-readiness
    suggestions derived from the submitted project title, description, college comparisons,
    and external repository results. Does not use random output, external AI APIs, or
    unrelated domain templates, and never claims to guarantee originality or detect plagiarism.
    """
    clean_title = (title or "").strip()
    clean_desc = (description or "").strip()
    combined_text = f"{clean_title} {clean_desc}".strip()
    title_tokens = tokenize_text(clean_title)
    desc_tokens = tokenize_text(clean_desc)
    all_tokens = title_tokens.union(desc_tokens)

    # Helpful fallback when there is not enough detail to generate meaningful suggestions
    if len(clean_title) < 3 or len(all_tokens) < 3:
        fallback_title = clean_title if clean_title else "Submitted Project Concept"
        return {
            "unique_features": [
                {
                    "feature": "Provide More Project Details for Tailored Suggestions",
                    "motivation": "The submitted title and description do not contain enough specific information to compare effectively or identify needed skills and roles.",
                    "uniqueness": "Adding the problem statement, target users, core modules, and planned technologies helps generate relevant improvement ideas.",
                    "user_relevance": "A clearer problem scope helps classmates understand your project when applying or accepting team invitations.",
                    "feasibility": "Update the title and description above and run the check again."
                }
            ],
            "revised_title": f"{fallback_title} (Add Scope & Core Features)",
            "revised_description": (
                "Not enough project detail was provided to suggest a refined description. "
                "Please include the specific problem you are solving, who will use the system, "
                "its main features, and the technologies or skills required."
            ),
            "differentiators": [
                "State the specific problem and target users your project addresses.",
                "List the main modules or workflows you plan to build.",
                "Identify the required technical skills so Smart Match can recommend balanced teammates."
            ],
            "differentiation_explanation": (
                "These fallback guidelines are shown because the submitted input lacks enough descriptive keywords. "
                "This tool compares textual overlap as an advisory aid and does not guarantee originality or detect plagiarism."
            )
        }

    detected_skills = _extract_mentioned_skills(combined_text)
    sorted_college = sorted(
        (college_matches or []),
        key=lambda m: -(m.get("score") or 0)
    )
    top_college = sorted_college[0] if sorted_college else None
    top_college_score = int(top_college.get("score") or 0) if top_college else 0
    close_college = top_college if (top_college and top_college_score >= 40) else None

    ext_list = external_matches or []
    ext_languages = []
    seen_langs = set()
    for em in ext_list:
        lang = (em.get("language") or "").strip()
        if lang and lang.lower() not in ("general", "none") and lang.lower() not in seen_langs:
            seen_langs.add(lang.lower())
            ext_languages.append(lang)

    # Identify concrete focus keywords from the submitted description
    focus_terms = sorted(all_tokens)[:5]
    focus_summary = ", ".join(focus_terms)

    unique_features = []
    differentiators = []

    # 1. Existing Project Comparison & Scope Refinement
    if close_college:
        matched_title = close_college.get("title") or "an existing college project"
        matched_tokens = tokenize_text(
            f"{close_college.get('title') or ''} {close_college.get('description') or ''}"
        )
        overlap = sorted(all_tokens.intersection(matched_tokens))[:4]
        overlap_text = ", ".join(overlap) if overlap else focus_summary
        unique_features.append({
            "feature": f"Differentiate Scope from '{matched_title}'",
            "motivation": f"Your concept shows {top_college_score}% textual overlap with '{matched_title}' around terms such as {overlap_text}.",
            "uniqueness": "Narrow your proposal to a distinct user group, clearer workflow gap, or additional module that the existing project does not emphasize.",
            "user_relevance": "Helps reviewers and potential teammates immediately see what new value your team is building.",
            "feasibility": "Review the matched college project details and refine your problem statement before creating or finalizing your team."
        })
        differentiators.append(
            f"Explicitly document how your scope differs from '{matched_title}' ({top_college_score}% textual overlap)."
        )
    else:
        unique_features.append({
            "feature": "Sharpen Problem Scope & Measurable Deliverables",
            "motivation": "No closely matching project (40%+ textual overlap) was found in the college records searched, so clarity of scope is your biggest advantage.",
            "uniqueness": f"Define concrete deliverables around your core topics ({focus_summary}) rather than broad goals.",
            "user_relevance": "Makes your project easier for teammates to understand, apply to, and evaluate during reviews.",
            "feasibility": "Break your proposal into 3–4 clearly bounded modules achievable within a final-year semester."
        })
        differentiators.append(
            f"Focus on clearly scoped, testable deliverables centered on: {focus_summary}."
        )

    # 2. Required Skill Identification
    if detected_skills:
        skill_list_str = ", ".join(detected_skills[:6])
        unique_features.append({
            "feature": "Align Required Skills with Project Modules",
            "motivation": f"Your description references these technical areas: {skill_list_str}.",
            "uniqueness": "Listing exact, normalized required skills when creating the project improves teammate recommendations in Smart Match.",
            "user_relevance": "Allows students with matching abilities to discover your project in Explore Projects and see accurate match percentages.",
            "feasibility": "Add the confirmed stack as comma-separated required skills in Create Project or Edit Project."
        })
        differentiators.append(
            f"Map required team skills explicitly ({skill_list_str}) so Smart Match ranks suitable teammates accurately."
        )
    else:
        unique_features.append({
            "feature": "Identify Explicit Required Skills",
            "motivation": "Your submitted description does not yet specify concrete programming languages, frameworks, or database technologies.",
            "uniqueness": "Defining 3–5 specific technical skills prevents skill mismatches after team formation.",
            "user_relevance": "Helps Smart Match recommend students who can realistically contribute from week one.",
            "feasibility": "Decide on your frontend, backend, database, and testing stack and add them as required skills."
        })
        differentiators.append(
            "Add concrete required skills (e.g., frontend, backend, database, testing) to enable accurate teammate matching."
        )

    # 3. Team Skill Balance & Role Distribution
    unique_features.append({
        "feature": "Plan Balanced Team Roles & Skill Coverage",
        "motivation": "Student teams often recruit overlapping skill sets while leaving database, testing, or documentation unassigned.",
        "uniqueness": "Assign distinct responsibilities across implementation, data management, UI/validation, and QA using the Finalize Team role workflow.",
        "user_relevance": "Clarifies ownership so every member knows what part of the project they are responsible for.",
        "feasibility": "Use the existing 'Finalize Team & Assign Roles' page once your team members are confirmed."
    })
    differentiators.append(
        "Distribute complementary team roles across core implementation, data layer, interface/validation, and testing."
    )

    # 4. Project Collaboration, Progress Management & External Context
    if ext_list:
        lang_note = f" (common languages in results: {', '.join(ext_languages[:3])})" if ext_languages else ""
        unique_features.append({
            "feature": "Address Gaps Seen in External Repositories & Track Progress",
            "motivation": f"External search returned {len(ext_list)} related public repository result(s){lang_note}.",
            "uniqueness": "Compare what those repositories omit for your intended users, then translate missing capabilities into tracked workspace tasks with deadlines and priorities.",
            "user_relevance": "Turns comparison findings directly into an actionable semester roadmap for your team.",
            "feasibility": "Create prioritized tasks with assignees and target dates inside the Project Workspace."
        })
        differentiators.append(
            f"Review the {len(ext_list)} external repository result(s) to pinpoint missing user features and convert them into workspace tasks."
        )
    else:
        unique_features.append({
            "feature": "Structure Milestones & Task Progress Tracking",
            "motivation": "Without clear milestones and status updates, teams struggle to measure progress before final review.",
            "uniqueness": "Break the proposed system into small deliverable tasks with assignees, priorities, and target deadlines in the Team Workspace.",
            "user_relevance": "Keeps all team members aligned and makes completion percentage reflect real work completed.",
            "feasibility": "Use the existing Team Workspace task tracker with To Do, In Progress, and Completed statuses."
        })
        differentiators.append(
            "Organize implementation into prioritized workspace tasks with clear assignees and target deadlines."
        )

    # Build deterministic revised proposal grounded in the student's actual title & description
    if close_college:
        revised_title = f"{clean_title} (Refined Scope & Differentiated Workflow)"
        revised_description = (
            f"A refined version of '{clean_title}' that differentiates from '{close_college.get('title')}' "
            f"({top_college_score}% textual overlap) by clearly targeting a distinct user need, defining explicit "
            f"required skills"
            f"{(' such as ' + ', '.join(detected_skills[:4])) if detected_skills else ''}, "
            f"assigning complementary team roles, and tracking deliverables through structured workspace tasks."
        )
    else:
        revised_title = f"{clean_title} (Scoped Plan with Balanced Team Execution)"
        revised_description = (
            f"A structured project plan for '{clean_title}' focusing on clearly defined deliverables around "
            f"{focus_summary}, explicit required skills"
            f"{(' including ' + ', '.join(detected_skills[:4])) if detected_skills else ''}, "
            f"balanced team role distribution, and milestone-based task tracking inside the Team Workspace."
        )

    diff_explanation = (
        "These suggestions are generated deterministically from your submitted title, description, "
        "college repository comparisons, and external search results. Textual similarity is an advisory "
        "indicator only and does not guarantee originality or detect plagiarism."
    )

    return {
        "unique_features": unique_features,
        "revised_title": revised_title,
        "revised_description": revised_description,
        "differentiators": differentiators,
        "differentiation_explanation": diff_explanation
    }


def _get_student_originality_history(user_id: int, limit: int = 50) -> list:
    """Return a student's own originality check history enriched with closest match & category."""
    checks = db.query_all(
        """SELECT * FROM originality_checks
           WHERE student_id = %s
           ORDER BY checked_at DESC LIMIT %s""",
        (user_id, int(limit))
    )
    for chk in checks:
        score = int(chk.get("highest_college_similarity") or 0)
        if score >= 70:
            chk["similarity_category"] = "High Similarity"
        elif score >= 40:
            chk["similarity_category"] = "Moderate Similarity"
        else:
            chk["similarity_category"] = "Low Similarity"

        top_match = db.query_one(
            """SELECT matched_project_id, source_title, similarity_percentage
               FROM originality_check_results
               WHERE check_id = %s AND source_type = 'college'
               ORDER BY similarity_percentage DESC, id ASC
               LIMIT 1""",
            (chk["id"],)
        )
        if top_match:
            chk["closest_project_id"] = top_match.get("matched_project_id")
            chk["closest_project_title"] = top_match.get("source_title")
        else:
            chk["closest_project_id"] = None
            chk["closest_project_title"] = None
    return checks


@app.route("/originality", methods=["GET", "POST"])
@student_required
def originality_checker():
    user_id = session["user_id"]
    checked = False
    title = ""
    description = ""
    exclude_project_id = None
    college_matches = []
    external_matches = []
    external_error = None
    highest_college_score = 0
    highest_external_score = 0
    case_type = "D"
    case_title = ""
    case_message = ""
    case_badge_class = "badge-success"
    enhancements = None
    check_id = None

    # Load student's own projects for optional self-comparison exclusion
    my_projects = db.query_all(
        "SELECT id, title, description, domain FROM projects WHERE owner_id = %s ORDER BY created_at DESC",
        (user_id,)
    )

    # Load originality check history for this student enriched with closest matched project & category
    recent_checks = _get_student_originality_history(user_id, limit=50)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        project_id_raw = request.form.get("project_id", "")
        exclude_project_id = safe_int(project_id_raw, default=None) if project_id_raw else None
        if exclude_project_id is not None:
            owned_proj = db.query_one(
                "SELECT id FROM projects WHERE id = %s AND owner_id = %s",
                (exclude_project_id, user_id)
            )
            if not owned_proj:
                abort(403, description="You can only exclude your own project from self-comparison.")

        if len(title) < 3:
            flash("Please enter a proposed project title of at least 3 characters.", "warning")
            return render_template(
                "student/originality.html",
                checked=False,
                title=title,
                description=description,
                my_projects=my_projects,
                recent_checks=recent_checks
            )

        if len(description) < 10:
            flash("Please enter a concept or problem overview of at least 10 characters.", "warning")
            return render_template(
                "student/originality.html",
                checked=False,
                title=title,
                description=description,
                my_projects=my_projects,
                recent_checks=recent_checks
            )

        checked = True

        # 1. Search College Projects in MySQL/SQLite
        college_matches = search_college_projects(title, description, exclude_project_id)
        if college_matches:
            highest_college_score = college_matches[0]["score"]

        # 2. Search External Web Repositories
        external_matches, external_error = search_external_projects(title, description, max_results=5)
        if external_matches:
            ext_scores = [em["similarity_percentage"] for em in external_matches if em.get("similarity_percentage") is not None]
            highest_external_score = max(ext_scores) if ext_scores else 0

        # 3. Determine Case (Section 8)
        has_college_match = any(m["score"] >= 40 for m in college_matches)
        has_external_match = len(external_matches) > 0

        if has_college_match and has_external_match:
            case_type = "A"
            case_title = "Similar Projects Found in College & External Repositories"
            case_message = (
                "A similar project already exists in your college, and related project implementations exist in external web repositories. "
                "Review the existing college project and external sources below, and consider substantially differentiating your proposed system before proceeding."
            )
            case_badge_class = "badge-danger" if highest_college_score >= 70 else "badge-warning"

        elif not has_college_match and has_external_match:
            case_type = "B"
            case_title = "External Ideas Found — No Close College Match"
            case_message = (
                "Related project ideas were found outside your college, but no sufficiently similar project was found in the college records searched. "
                "Consider adding distinctive features, targeting a specific user group or solving a more specific problem."
            )
            case_badge_class = "badge-primary"

        elif has_college_match and not has_external_match and not external_error:
            case_type = "C"
            case_title = "Similar Project Exists in Your College"
            case_message = (
                "A similar project already exists in your college. Review the existing project and consider improving the functionality, "
                "solving a different problem or introducing meaningful features before proceeding. Note: External search did not return sufficiently close matches."
            )
            case_badge_class = "badge-danger" if highest_college_score >= 70 else "badge-warning"

        elif not has_college_match and not has_external_match and not external_error:
            case_type = "D"
            case_title = "No Close Matches Found in College Records or External Repositories"
            case_message = (
                "No sufficiently similar projects were found in the college repository or external sources searched. "
                "Note: This does not guarantee that the idea is globally unique, but no close textual matches were identified in our reference sources. "
                "You can proceed with creating this project or further refine your concept."
            )
            case_badge_class = "badge-success"

        elif external_error:
            case_type = "E"
            case_title = "College Records Evaluated — External Search Incomplete"
            case_message = (
                f"College project records have been successfully evaluated. However, external web search could not be completed "
                f"({external_error}). Note: An incomplete external search is never treated as evidence of worldwide originality."
            )
            case_badge_class = "badge-warning"

        # 4. Generate Relevant Unique Features & Suggested Improved Project Idea (Sections 9 & 10)
        enhancements = generate_idea_enhancements(title, description, college_matches, external_matches)

        # 5. Persist check in originality_checks table (Section 12)
        try:
            status_val = "completed" if not external_error else "partial"
            check_id = db.execute(
                """INSERT INTO originality_checks
                   (student_id, project_id, submitted_title, submitted_description,
                    highest_college_similarity, highest_external_similarity, status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (
                    user_id,
                    exclude_project_id,
                    title,
                    description,
                    highest_college_score,
                    highest_external_score,
                    status_val
                )
            )

            # Persist top college matches in originality_check_results
            for cm in college_matches[:5]:
                db.execute(
                    """INSERT INTO originality_check_results
                       (check_id, source_type, matched_project_id, source_title, source_url, source_description, similarity_percentage)
                       VALUES (%s, 'college', %s, %s, %s, %s, %s)""",
                    (check_id, cm["id"], cm["title"], url_for("view_project_details", project_id=cm["id"]), cm["description"], cm["score"])
                )

            # Persist external matches in originality_check_results
            for em in external_matches[:5]:
                db.execute(
                    """INSERT INTO originality_check_results
                       (check_id, source_type, matched_project_id, source_title, source_url, source_description, similarity_percentage)
                       VALUES (%s, 'external', NULL, %s, %s, %s, %s)""",
                    (check_id, em["title"], em["url"], em["snippet"], em.get("similarity_percentage"))
                )
        except Exception as e:
            print(f"Error persisting originality check history: {e}")

        # Reload history so the newly executed check appears immediately
        recent_checks = _get_student_originality_history(user_id, limit=50)

    # Handle GET request with prefill parameters
    elif request.method == "GET":
        title = request.args.get("title", "").strip()
        description = request.args.get("description", "").strip()
        project_id_raw = request.args.get("project_id", "")
        exclude_project_id = safe_int(project_id_raw, default=None) if project_id_raw else None

    return render_template(
        "student/originality.html",
        checked=checked,
        title=title,
        description=description,
        exclude_project_id=exclude_project_id,
        college_matches=college_matches,
        external_matches=external_matches,
        external_error=external_error,
        highest_college_score=highest_college_score,
        highest_external_score=highest_external_score,
        case_type=case_type,
        case_title=case_title,
        case_message=case_message,
        case_badge_class=case_badge_class,
        unique_features=enhancements["unique_features"] if enhancements else [],
        improved_idea=enhancements if enhancements else None,
        my_projects=my_projects,
        recent_checks=recent_checks,
        check_id=check_id
    )


@app.route("/originality/report/<int:check_id>")
@student_required
def view_originality_report(check_id):
    """
    Displays an authorized stored originality check report for the logged-in student.
    Strictly verifies ownership: students cannot view reports belonging to other students.
    """
    user_id = session["user_id"]
    check = db.query_one("SELECT * FROM originality_checks WHERE id = %s", (check_id,))
    if not check:
        abort(404, description="Originality check report not found.")

    if check["student_id"] != user_id:
        abort(403, description="Unauthorized to view this originality report.")

    results = db.query_all(
        """SELECT r.*, p.domain as project_domain, sp.name as project_owner_name
           FROM originality_check_results r
           LEFT JOIN projects p ON r.matched_project_id = p.id
           LEFT JOIN student_profiles sp ON p.owner_id = sp.user_id
           WHERE r.check_id = %s
           ORDER BY r.similarity_percentage DESC, r.id ASC""",
        (check_id,)
    )

    college_matches = []
    external_matches = []

    for r in results:
        if r["source_type"] == "college":
            score = r["similarity_percentage"] or 0
            if score >= 70:
                level = "High Similarity"
            elif score >= 40:
                level = "Moderate Similarity"
            else:
                level = "Low Similarity"
            college_matches.append({
                "id": r["matched_project_id"],
                "title": r["source_title"],
                "description": r["source_description"],
                "score": score,
                "level": level,
                "domain": r.get("project_domain") or "College Project",
                "owner_name": r.get("project_owner_name") or "Student Project"
            })
        else:
            external_matches.append({
                "title": r["source_title"],
                "url": r["source_url"],
                "snippet": r["source_description"],
                "similarity_percentage": r["similarity_percentage"],
                "source_website": "GitHub Public Repositories",
                "domain": "github.com"
            })

    highest_college_score = check["highest_college_similarity"]
    highest_external_score = check["highest_external_similarity"]
    has_college_match = any(m["score"] >= 40 for m in college_matches)
    has_external_match = len(external_matches) > 0

    if has_college_match and has_external_match:
        case_type = "A"
        case_title = "Similar Projects Found in College & External Repositories"
        case_message = (
            "A similar project already exists in your college, and related project implementations exist in external web repositories. "
            "Review the existing college project and external sources below, and consider substantially differentiating your proposed system before proceeding."
        )
        case_badge_class = "badge-danger" if highest_college_score >= 70 else "badge-warning"
    elif not has_college_match and has_external_match:
        case_type = "B"
        case_title = "External Ideas Found — No Close College Match"
        case_message = (
            "Related project ideas were found outside your college, but no sufficiently similar project was found in the college records searched. "
            "Consider adding distinctive features, targeting a specific user group or solving a more specific problem."
        )
        case_badge_class = "badge-primary"
    elif has_college_match and not has_external_match:
        case_type = "C"
        case_title = "Similar Project Exists in Your College"
        case_message = (
            "A similar project already exists in your college. Review the existing project and consider improving the functionality, "
            "solving a different problem or introducing meaningful features before proceeding. Note: External search did not return sufficiently close matches."
        )
        case_badge_class = "badge-danger" if highest_college_score >= 70 else "badge-warning"
    else:
        case_type = "D"
        case_title = "No Close Matches Found in College Records or External Repositories"
        case_message = (
            "No sufficiently similar projects were found in the college repository or external sources searched. "
            "Note: This does not guarantee that the idea is globally unique, but no close textual matches were identified in our reference sources."
        )
        case_badge_class = "badge-success"

    enhancements = generate_idea_enhancements(check["submitted_title"], check["submitted_description"], college_matches, external_matches)

    my_projects = db.query_all(
        "SELECT id, title, description, domain FROM projects WHERE owner_id = %s ORDER BY created_at DESC",
        (user_id,)
    )
    recent_checks = _get_student_originality_history(user_id, limit=50)

    return render_template(
        "student/originality.html",
        checked=True,
        is_report_view=True,
        title=check["submitted_title"],
        description=check["submitted_description"],
        exclude_project_id=check["project_id"],
        college_matches=college_matches,
        external_matches=external_matches,
        external_error=None,
        highest_college_score=highest_college_score,
        highest_external_score=highest_external_score,
        case_type=case_type,
        case_title=case_title,
        case_message=case_message,
        case_badge_class=case_badge_class,
        unique_features=enhancements["unique_features"],
        improved_idea=enhancements,
        my_projects=my_projects,
        recent_checks=recent_checks,
        check_id=check_id
    )


# =====================================================================
# 10. Admin Governance & Approvals (Module 11 & Section 3)
# =====================================================================

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    status_filter = request.args.get("status", "pending").strip().lower()
    if status_filter not in ("pending", "approved", "rejected", "all"):
        status_filter = "pending"

    # Filter counts
    def get_count(sql, params=None):
        r = db.query_one(sql, params)
        return r["count"] if r else 0

    pending_count = get_count("SELECT COUNT(*) as count FROM users WHERE role = 'student' AND status = 'pending'")
    approved_count = get_count("SELECT COUNT(*) as count FROM users WHERE role = 'student' AND status = 'approved'")
    rejected_count = get_count("SELECT COUNT(*) as count FROM users WHERE role = 'student' AND status = 'rejected'")
    all_count = pending_count + approved_count + rejected_count

    counts = {
        "pending": pending_count,
        "approved": approved_count,
        "rejected": rejected_count,
        "all": all_count
    }

    # Filtered requests query
    if status_filter == "pending":
        requests_list = db.query_all(
            """SELECT u.id, u.email, u.username, u.register_number, u.status, u.email_verified,
                      u.rejection_reason, u.created_at, u.updated_at,
                      sp.name, sp.department, sp.semester, sp.section
               FROM users u
               JOIN student_profiles sp ON u.id = sp.user_id
               WHERE u.role = 'student' AND u.status = 'pending'
               ORDER BY u.created_at ASC"""
        )
    elif status_filter == "approved":
        requests_list = db.query_all(
            """SELECT u.id, u.email, u.username, u.register_number, u.status, u.email_verified,
                      u.rejection_reason, u.created_at, u.updated_at,
                      sp.name, sp.department, sp.semester, sp.section,
                      (SELECT COUNT(*) FROM student_skills WHERE user_id = u.id) as skills_count
               FROM users u
               JOIN student_profiles sp ON u.id = sp.user_id
               WHERE u.role = 'student' AND u.status = 'approved'
               ORDER BY sp.name ASC"""
        )
    elif status_filter == "rejected":
        requests_list = db.query_all(
            """SELECT u.id, u.email, u.username, u.register_number, u.status, u.email_verified,
                      u.rejection_reason, u.created_at, u.updated_at,
                      sp.name, sp.department, sp.semester, sp.section
               FROM users u
               JOIN student_profiles sp ON u.id = sp.user_id
               WHERE u.role = 'student' AND u.status = 'rejected'
               ORDER BY u.updated_at DESC, u.created_at DESC"""
        )
    else:  # all
        requests_list = db.query_all(
            """SELECT u.id, u.email, u.username, u.register_number, u.status, u.email_verified,
                      u.rejection_reason, u.created_at, u.updated_at,
                      sp.name, sp.department, sp.semester, sp.section
               FROM users u
               JOIN student_profiles sp ON u.id = sp.user_id
               WHERE u.role = 'student'
               ORDER BY (CASE WHEN u.status = 'pending' THEN 1 WHEN u.status = 'approved' THEN 2 ELSE 3 END), u.created_at DESC"""
        )

    # Maintain existing pending_requests and approved_students for backward compatibility
    pending_requests = [r for r in requests_list if r["status"] == "pending"] if status_filter in ("pending", "all") else db.query_all(
        """SELECT u.id, u.email, u.username, u.register_number, u.status, u.email_verified,
                  u.rejection_reason, u.created_at, u.updated_at,
                  sp.name, sp.department, sp.semester, sp.section
           FROM users u JOIN student_profiles sp ON u.id = sp.user_id
           WHERE u.role = 'student' AND u.status = 'pending' ORDER BY u.created_at ASC"""
    )
    approved_students = db.query_all(
        """SELECT u.id, u.email, u.username, u.register_number, u.status, u.email_verified,
                  u.rejection_reason, u.created_at, u.updated_at,
                  sp.name, sp.department, sp.semester, sp.section,
                  (SELECT COUNT(*) FROM student_skills WHERE user_id = u.id) as skills_count
           FROM users u JOIN student_profiles sp ON u.id = sp.user_id
           WHERE u.role = 'student' AND u.status = 'approved' ORDER BY sp.name ASC"""
    )

    # Platform Statistics (all computed live from database queries)
    total_students = approved_count
    total_projects = get_count("SELECT COUNT(*) as count FROM projects")
    open_projects = get_count("SELECT COUNT(*) as count FROM projects WHERE status = 'open'")
    closed_projects = get_count("SELECT COUNT(*) as count FROM projects WHERE status = 'closed'")
    project_creators_count = get_count("SELECT COUNT(DISTINCT owner_id) as count FROM projects")
    total_applications = get_count("SELECT COUNT(*) as count FROM project_applications")
    pending_applications = get_count("SELECT COUNT(*) as count FROM project_applications WHERE status = 'pending'")
    accepted_applications = get_count("SELECT COUNT(*) as count FROM project_applications WHERE status = 'accepted'")
    rejected_applications = get_count("SELECT COUNT(*) as count FROM project_applications WHERE status = 'rejected'")
    total_team_memberships = get_count("SELECT COUNT(*) as count FROM team_members")
    total_invitations = get_count("SELECT COUNT(*) as count FROM invitations")
    pending_invitations = get_count("SELECT COUNT(*) as count FROM invitations WHERE status = 'pending'")
    accepted_invitations = get_count("SELECT COUNT(*) as count FROM invitations WHERE status = 'accepted'")
    rejected_invitations = get_count("SELECT COUNT(*) as count FROM invitations WHERE status = 'rejected'")

    stats = {
        "total_students": total_students,
        "total_registered": all_count,
        "approved_students": approved_count,
        "pending_requests": pending_count,
        "rejected_requests": rejected_count,
        "total_projects": total_projects,
        "open_projects": open_projects,
        "closed_projects": closed_projects,
        "project_creators": project_creators_count,
        "total_applications": total_applications,
        "pending_applications": pending_applications,
        "accepted_applications": accepted_applications,
        "rejected_applications": rejected_applications,
        "total_team_memberships": total_team_memberships,
        "total_invitations": total_invitations,
        "pending_invitations": pending_invitations,
        "accepted_invitations": accepted_invitations,
        "rejected_invitations": rejected_invitations,
    }

    # Student-Created Projects Overview Query & Filtering
    project_search = request.args.get("project_search", "").strip()
    project_status = request.args.get("project_status", "all").strip().lower()
    if project_status not in ("all", "open", "closed"):
        project_status = "all"

    projects_sql = """
        SELECT p.id, p.title, p.description, p.domain, p.status, p.max_members, p.created_at,
               u.id as student_id, u.email as student_email, u.register_number,
               sp.name as creator_name, sp.department as creator_department, sp.semester as creator_semester,
               (SELECT COUNT(*) FROM team_members tm WHERE tm.project_id = p.id) as member_count,
               (SELECT COUNT(*) FROM project_applications pa WHERE pa.project_id = p.id) as application_count
        FROM projects p
        JOIN users u ON p.owner_id = u.id
        LEFT JOIN student_profiles sp ON u.id = sp.user_id
        WHERE 1=1
    """
    proj_params = []
    if project_status in ("open", "closed"):
        projects_sql += " AND p.status = %s"
        proj_params.append(project_status)

    if project_search:
        projects_sql += " AND (LOWER(p.title) LIKE %s OR LOWER(COALESCE(sp.name, '')) LIKE %s OR LOWER(COALESCE(u.email, '')) LIKE %s OR LOWER(COALESCE(p.domain, '')) LIKE %s OR LOWER(COALESCE(sp.department, '')) LIKE %s)"
        s_pat = f"%{project_search.lower()}%"
        proj_params.extend([s_pat, s_pat, s_pat, s_pat, s_pat])

    projects_sql += " ORDER BY p.created_at DESC"
    student_projects = db.query_all(projects_sql, tuple(proj_params) if proj_params else None)

    for proj in student_projects:
        skills_rows = db.query_all(
            "SELECT skill_name FROM project_required_skills WHERE project_id = %s ORDER BY skill_name ASC",
            (proj["id"],)
        )
        proj["technologies"] = [s["skill_name"] for s in skills_rows]

    total_student_projects = total_projects
    open_projects_count = open_projects
    closed_projects_count = closed_projects
    project_counts = {
        "all": total_student_projects,
        "open": open_projects_count,
        "closed": closed_projects_count
    }

    # Live Recent Project Activity Feed (strictly derived from real DB rows)
    recent_activity = []
    for row in db.query_all(
        """SELECT p.title as project_title, COALESCE(sp.name, u.email) as actor_name,
                  p.created_at as occurred_at, p.status as detail
           FROM projects p
           JOIN users u ON p.owner_id = u.id
           LEFT JOIN student_profiles sp ON u.id = sp.user_id
           ORDER BY p.created_at DESC LIMIT 8"""
    ):
        recent_activity.append({
            "type": "Project Created",
            "badge_class": "badge-primary",
            "actor": row["actor_name"],
            "project_title": row["project_title"],
            "detail": f"Status: {(row['detail'] or '').capitalize()}",
            "occurred_at": row["occurred_at"],
        })
    for row in db.query_all(
        """SELECT p.title as project_title, COALESCE(sp.name, u.email) as actor_name,
                  a.status as detail, a.created_at as occurred_at
           FROM project_applications a
           JOIN projects p ON a.project_id = p.id
           JOIN users u ON a.applicant_id = u.id
           LEFT JOIN student_profiles sp ON u.id = sp.user_id
           ORDER BY a.created_at DESC LIMIT 8"""
    ):
        recent_activity.append({
            "type": "Application",
            "badge_class": "badge-warning" if row["detail"] == "pending" else ("badge-success" if row["detail"] == "accepted" else "badge-danger"),
            "actor": row["actor_name"],
            "project_title": row["project_title"],
            "detail": f"Status: {(row['detail'] or '').capitalize()}",
            "occurred_at": row["occurred_at"],
        })
    for row in db.query_all(
        """SELECT p.title as project_title, COALESCE(sp.name, u.email) as actor_name,
                  i.status as detail, i.created_at as occurred_at
           FROM invitations i
           JOIN projects p ON i.project_id = p.id
           JOIN users u ON i.recipient_id = u.id
           LEFT JOIN student_profiles sp ON u.id = sp.user_id
           ORDER BY i.created_at DESC LIMIT 8"""
    ):
        recent_activity.append({
            "type": "Invitation",
            "badge_class": "badge-warning" if row["detail"] == "pending" else ("badge-success" if row["detail"] == "accepted" else "badge-danger"),
            "actor": row["actor_name"],
            "project_title": row["project_title"],
            "detail": f"Status: {(row['detail'] or '').capitalize()}",
            "occurred_at": row["occurred_at"],
        })
    for row in db.query_all(
        """SELECT p.title as project_title, COALESCE(sp.name, u.email) as actor_name,
                  tm.role as detail, tm.joined_at as occurred_at
           FROM team_members tm
           JOIN projects p ON tm.project_id = p.id
           JOIN users u ON tm.student_id = u.id
           LEFT JOIN student_profiles sp ON u.id = sp.user_id
           ORDER BY tm.joined_at DESC LIMIT 8"""
    ):
        recent_activity.append({
            "type": "Team Membership",
            "badge_class": "badge-success",
            "actor": row["actor_name"],
            "project_title": row["project_title"],
            "detail": f"Role: {row['detail']}",
            "occurred_at": row["occurred_at"],
        })
    recent_activity.sort(key=lambda item: str(item.get("occurred_at") or ""), reverse=True)
    recent_activity = recent_activity[:15]

    return render_template(
        "admin/dashboard.html",
        pending_requests=pending_requests,
        approved_students=approved_students,
        requests_list=requests_list,
        status_filter=status_filter,
        counts=counts,
        stats=stats,
        student_projects=student_projects,
        total_student_projects=total_student_projects,
        project_counts=project_counts,
        project_search=project_search,
        project_status=project_status,
        recent_activity=recent_activity
    )

@app.route("/admin/accounts/<int:user_id>/decide", methods=["POST"])
@admin_required
def decide_account_request(user_id):
    decision = request.form.get("decision", "").strip().lower()
    current_filter = request.form.get("current_filter") or request.args.get("status") or "pending"
    rejection_reason = request.form.get("rejection_reason", "").strip()[:500]

    if decision not in ("approve", "reject"):
        flash("Invalid decision.", "error")
        return redirect(url_for("admin_dashboard", status=current_filter))

    user = db.query_one(
        """SELECT u.*, sp.name AS profile_name
           FROM users u
           LEFT JOIN student_profiles sp ON u.id = sp.user_id
           WHERE u.id = %s AND u.role = 'student'""",
        (user_id,)
    )
    if not user:
        abort(404, description="Student account request not found.")

    # Prevent repeated or unauthorized approval actions (Section 5)
    if decision == "approve" and user["status"] == "approved":
        flash("This student account has already been approved.", "info")
        return redirect(url_for("admin_dashboard", status=current_filter))

    if decision == "reject" and user["status"] == "rejected":
        flash("This student account has already been rejected.", "info")
        return redirect(url_for("admin_dashboard", status=current_filter))

    if decision == "approve" and not user.get("email_verified"):
        flash("Cannot approve account: This student has not verified their email OTP yet.", "error")
        return redirect(url_for("admin_dashboard", status=current_filter))

    if decision == "reject" and not rejection_reason:
        flash("Please provide a rejection reason before rejecting this student registration request.", "error")
        return redirect(url_for("admin_dashboard", status=current_filter))

    student_name = user.get("profile_name") or user.get("email") or "Student"
    new_status = "approved" if decision == "approve" else "rejected"

    with db.transaction() as tx:
        if new_status == "approved":
            tx.execute(
                "UPDATE users SET status = 'approved', rejection_reason = NULL, updated_at = CURRENT_TIMESTAMP WHERE id = %s AND role = 'student'",
                (user_id,)
            )
        else:
            tx.execute(
                "UPDATE users SET status = 'rejected', rejection_reason = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s AND role = 'student'",
                (rejection_reason, user_id)
            )

    if new_status == "approved":
        create_notification(
            user_id,
            "Your student account request has been approved! You can now log in and access the platform."
        )
        sent_ok, mail_err = send_account_approval_email(
            user["email"],
            student_name,
            url_for("login", _external=True)
        )
        if sent_ok:
            flash("Student account approved and confirmation email sent successfully.", "success")
        else:
            flash(f"Student account approved, though confirmation email was not sent ({mail_err}).", "warning")
    else:
        create_notification(
            user_id,
            f"Your registration request was rejected by the Admin. Reason: {rejection_reason}"
        )
        if user.get("email_verified"):
            sent_ok, mail_err = send_account_rejection_email(user["email"], student_name, rejection_reason)
            if sent_ok:
                flash("Student account request rejected and rejection notification email sent.", "info")
            else:
                flash(f"Student account request rejected, though notification email was not sent ({mail_err}).", "warning")
        else:
            flash("Student account request rejected.", "info")

    return redirect(url_for("admin_dashboard", status=current_filter))


# =====================================================================
# Main Execution
# =====================================================================

if __name__ == "__main__":
    setup_admin()
    port = int(os.getenv("PORT", 5000))
    print(f"[*] Starting Student Project Finder & Originality Checker on port {port}...")
    app.run(host="0.0.0.0", port=port, debug=False)
