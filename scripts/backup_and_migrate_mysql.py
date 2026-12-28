"""
Safe Database Backup, SQLite-to-MySQL Migration, and MySQL Backup/Restore Utility
for Student Project Finder & Originality Checker.

Usage:
  1. Backup local SQLite database & JSON snapshot:
       python scripts/backup_and_migrate_mysql.py --backup-only

  2. Migrate local SQLite records safely to remote MySQL 8.0 (preserving PKs & FKs):
       python scripts/backup_and_migrate_mysql.py --migrate

  3. Backup remote MySQL database to a portable JSON file:
       python scripts/backup_and_migrate_mysql.py --dump-mysql

  4. Restore remote MySQL database from a JSON backup file:
       python scripts/backup_and_migrate_mysql.py --restore-mysql backups/<file>.json
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pymysql
from pymysql.cursors import DictCursor
from config import Config
from db import db

TABLE_ORDER = [
    "users",
    "student_profiles",
    "student_skills",
    "projects",
    "project_required_skills",
    "team_members",
    "invitations",
    "notifications",
    "tasks",
    "project_applications",
    "project_originality_checks",
    "originality_checks",
    "originality_check_results",
]

BACKUP_DIR = Path(Config.BASE_DIR) / "backups"


def _json_default(val):
    if isinstance(val, (datetime, date)):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    return str(val)


def backup_sqlite(sqlite_path: Path) -> tuple[Path, Path, dict]:
    """Create verified file copy + JSON snapshot of local SQLite database."""
    if not sqlite_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {sqlite_path}")

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    sqlite_backup = BACKUP_DIR / f"student_project_finder_{ts}.sqlite"
    json_backup = BACKUP_DIR / f"student_project_finder_sqlite_{ts}.json"

    # Use SQLite online backup API so copy is transactionally consistent
    src = sqlite3.connect(str(sqlite_path))
    dst = sqlite3.connect(str(sqlite_backup))
    with dst:
        src.backup(dst)
    dst.close()

    src.row_factory = sqlite3.Row
    cur = src.cursor()
    cur.execute("PRAGMA integrity_check")
    integrity = cur.fetchone()[0]
    if str(integrity).lower() != "ok":
        src.close()
        raise RuntimeError(f"SQLite integrity check failed: {integrity}")

    snapshot = {}
    counts = {}
    for tbl in TABLE_ORDER:
        cur.execute(f"SELECT * FROM {tbl} ORDER BY id ASC")
        rows = [dict(r) for r in cur.fetchall()]
        snapshot[tbl] = rows
        counts[tbl] = len(rows)
    src.close()

    # Verify copied backup file integrity & row counts
    chk = sqlite3.connect(str(sqlite_backup))
    chk_cur = chk.cursor()
    chk_cur.execute("PRAGMA integrity_check")
    if str(chk_cur.fetchone()[0]).lower() != "ok":
        chk.close()
        raise RuntimeError("Backup SQLite file failed integrity verification.")
    for tbl in TABLE_ORDER:
        chk_cur.execute(f"SELECT COUNT(*) FROM {tbl}")
        b_cnt = chk_cur.fetchone()[0]
        if b_cnt != counts[tbl]:
            chk.close()
            raise RuntimeError(f"Backup mismatch on {tbl}: expected {counts[tbl]}, got {b_cnt}")
    chk.close()

    with open(json_backup, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2, default=_json_default)

    print(f"[+] SQLite backup created & verified: {sqlite_backup}")
    print(f"[+] JSON snapshot saved: {json_backup}")
    return sqlite_backup, json_backup, counts


def _connect_mysql(mysql_url: str | None = None):
    if mysql_url:
        os.environ["MYSQL_URL"] = mysql_url
        from importlib import reload
        import config as cfg_mod
        reload(cfg_mod)
        cfg = cfg_mod.Config
    else:
        cfg = Config

    kwargs = {
        "host": cfg.MYSQL_HOST,
        "port": cfg.MYSQL_PORT,
        "user": cfg.MYSQL_USER,
        "password": cfg.MYSQL_PASSWORD,
        "database": cfg.MYSQL_DB,
        "cursorclass": DictCursor,
        "autocommit": False,
        "connect_timeout": 15,
        "charset": "utf8mb4",
    }
    if cfg.MYSQL_SSL:
        kwargs["ssl"] = {"ssl": True}
    return pymysql.connect(**kwargs)


def _normalize_row_value(table: str, col: str, val):
    if val == "" and col in ("otp_expiry", "otp_last_sent_at", "password_reset_expiry", "decided_at", "published_at", "deadline", "updated_at"):
        return None
    if table == "tasks" and col == "deadline" and isinstance(val, str) and " " in val:
        return val.split(" ")[0]
    return val


def migrate_sqlite_to_mysql(mysql_url: str | None = None):
    sqlite_path = Path(Config.SQLITE_PATH)
    _, json_backup, src_counts = backup_sqlite(sqlite_path)

    with open(json_backup, "r", encoding="utf-8") as f:
        snapshot = json.load(f)

    # Ensure remote MySQL schema exists using db helper
    conn = _connect_mysql(mysql_url)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT VERSION() AS ver")
            ver = cur.fetchone()["ver"]
            print(f"[+] Connected to MySQL server version: {ver}")

            # Ensure tables exist from schema.sql
            schema_file = Path(Config.BASE_DIR) / "schema.sql"
            with open(schema_file, "r", encoding="utf-8") as sf:
                for raw_stmt in sf.read().split(";"):
                    stmt = db._strip_sql_comments(raw_stmt)
                    if not stmt:
                        continue
                    upper = stmt.upper()
                    if upper.startswith("CREATE DATABASE") or upper.startswith("USE "):
                        continue
                    cur.execute(stmt)
        conn.commit()

        # Inspect existing destination counts before migrating
        with conn.cursor() as cur:
            existing_counts = {}
            for tbl in TABLE_ORDER:
                cur.execute(f"SELECT COUNT(*) AS cnt FROM `{tbl}`")
                existing_counts[tbl] = cur.fetchone()["cnt"]
            non_empty = {k: v for k, v in existing_counts.items() if v > 0}
            if non_empty:
                raise RuntimeError(
                    f"Destination MySQL database is not empty ({non_empty}). "
                    "Aborting automatic migration to protect existing production records."
                )

            # Import all tables preserving exact PKs & FKs
            cur.execute("SET FOREIGN_KEY_CHECKS = 0")
            for tbl in TABLE_ORDER:
                rows = snapshot.get(tbl, [])
                if not rows:
                    continue
                cur.execute(f"SHOW COLUMNS FROM `{tbl}`")
                mysql_cols = {c["Field"] for c in cur.fetchall()}
                cols = [c for c in rows[0].keys() if c in mysql_cols]
                col_list = ", ".join(f"`{c}`" for c in cols)
                placeholders = ", ".join(["%s"] * len(cols))
                sql = f"INSERT INTO `{tbl}` ({col_list}) VALUES ({placeholders})"
                payload = [
                    tuple(_normalize_row_value(tbl, c, r.get(c)) for c in cols)
                    for r in rows
                ]
                cur.executemany(sql, payload)

                # Sync AUTO_INCREMENT
                cur.execute(f"SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM `{tbl}`")
                next_id = int(cur.fetchone()["next_id"])
                cur.execute(f"ALTER TABLE `{tbl}` AUTO_INCREMENT = {next_id}")

            cur.execute("SET FOREIGN_KEY_CHECKS = 1")
        conn.commit()

        # Post-migration count verification & write/rollback probe
        with conn.cursor() as cur:
            print("[+] Verifying migrated record counts:")
            for tbl in TABLE_ORDER:
                cur.execute(f"SELECT COUNT(*) AS cnt FROM `{tbl}`")
                dest_cnt = cur.fetchone()["cnt"]
                if dest_cnt != src_counts[tbl]:
                    raise RuntimeError(
                        f"Count mismatch on {tbl}: SQLite={src_counts[tbl]}, MySQL={dest_cnt}"
                    )
                print(f"    - {tbl}: {dest_cnt} == {src_counts[tbl]} OK")

            # Verify insert/retrieve/update inside rolled-back probe transaction
            cur.execute(
                "INSERT INTO notifications (user_id, message) SELECT id, 'Migration write probe' FROM users LIMIT 1"
            )
            probe_id = cur.lastrowid
            cur.execute("SELECT message FROM notifications WHERE id = %s", (probe_id,))
            probe_row = cur.fetchone()
            assert probe_row and probe_row["message"] == "Migration write probe"
            cur.execute("UPDATE notifications SET is_read = 1 WHERE id = %s", (probe_id,))
        conn.rollback()
        print("[+] Verified MySQL insert/retrieve/update round-trip cleanly.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def dump_mysql_backup(mysql_url: str | None = None) -> Path:
    """Export all MySQL tables to a timestamped JSON backup in backups/."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = BACKUP_DIR / f"mysql_backup_{ts}.json"
    conn = _connect_mysql(mysql_url)
    try:
        snapshot = {}
        with conn.cursor() as cur:
            for tbl in TABLE_ORDER:
                cur.execute(f"SELECT * FROM `{tbl}` ORDER BY id ASC")
                snapshot[tbl] = cur.fetchall() or []
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, indent=2, default=_json_default)
        print(f"[+] Remote MySQL backup created: {out_path}")
        return out_path
    finally:
        conn.close()


def restore_mysql_backup(backup_file: str, mysql_url: str | None = None):
    """Restore all tables from a JSON backup file into an empty or clean MySQL database."""
    path = Path(backup_file)
    if not path.exists():
        raise FileNotFoundError(f"Backup file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        snapshot = json.load(f)

    conn = _connect_mysql(mysql_url)
    try:
        with conn.cursor() as cur:
            cur.execute("SET FOREIGN_KEY_CHECKS = 0")
            for tbl in reversed(TABLE_ORDER):
                cur.execute(f"DELETE FROM `{tbl}`")
            for tbl in TABLE_ORDER:
                rows = snapshot.get(tbl, [])
                if not rows:
                    continue
                cur.execute(f"SHOW COLUMNS FROM `{tbl}`")
                mysql_cols = {c["Field"] for c in cur.fetchall()}
                cols = [c for c in rows[0].keys() if c in mysql_cols]
                col_list = ", ".join(f"`{c}`" for c in cols)
                placeholders = ", ".join(["%s"] * len(cols))
                sql = f"INSERT INTO `{tbl}` ({col_list}) VALUES ({placeholders})"
                payload = [tuple(_normalize_row_value(tbl, c, r.get(c)) for c in cols) for r in rows]
                cur.executemany(sql, payload)
                cur.execute(f"SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM `{tbl}`")
                next_id = int(cur.fetchone()["next_id"])
                cur.execute(f"ALTER TABLE `{tbl}` AUTO_INCREMENT = {next_id}")
            cur.execute("SET FOREIGN_KEY_CHECKS = 1")
        conn.commit()
        print(f"[+] Restored MySQL backup cleanly from {path}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Database backup & SQLite-to-MySQL migration utility.")
    parser.add_argument("--backup-only", action="store_true", help="Create & verify local SQLite backup + JSON snapshot.")
    parser.add_argument("--migrate", action="store_true", help="Migrate local SQLite data safely into remote MySQL.")
    parser.add_argument("--dump-mysql", action="store_true", help="Export remote MySQL database to backups/.")
    parser.add_argument("--restore-mysql", type=str, help="Restore remote MySQL database from JSON backup file.")
    parser.add_argument("--mysql-url", type=str, default=None, help="Optional MySQL connection URL override.")
    args = parser.parse_args()

    if args.backup_only:
        _, _, cnts = backup_sqlite(Path(Config.SQLITE_PATH))
        print("[+] Record counts:", cnts)
    elif args.migrate:
        migrate_sqlite_to_mysql(args.mysql_url)
    elif args.dump_mysql:
        dump_mysql_backup(args.mysql_url)
    elif args.restore_mysql:
        restore_mysql_backup(args.restore_mysql, args.mysql_url)
    else:
        parser.print_help()
