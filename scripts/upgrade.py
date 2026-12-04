"""
scripts/upgrade.py -- Safe Database Schema Upgrade Runner.
Creates a verified pre-upgrade backup, executes pending ordered migrations in a
transaction, checks SQLite integrity, and automatically rolls back on failure.

Usage:
    py -3.14 scripts/upgrade.py [--db path/to/hms.db]
"""
import argparse
import os
import sqlite3
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(ROOT_DIR, "src"))

import config  # noqa: E402
from database.db_manager import get_connection  # noqa: E402
from database.migrations import apply_migrations, get_current_schema_version  # noqa: E402
from utils.backup_service import backup_database  # noqa: E402
from scripts.restore_backup import restore_backup, validate_backup_integrity  # noqa: E402


def run_upgrade(db_path: str = None, extra_migrations=None) -> dict:
    """
    Runs safe backup -> upgrade -> integrity verification -> automatic rollback on failure.
    `extra_migrations` is optional iterable of (version, name, callable(conn)) for testing failure rollback.
    """
    orig_db = config.DB_PATH
    if db_path:
        config.DB_PATH = os.path.abspath(db_path)

    target_db = config.DB_PATH
    backup_info = None
    try:
        if os.path.exists(target_db) and os.path.getsize(target_db) > 0:
            backup_info = backup_database(performed_by="upgrade_script")

        conn = get_connection()
        try:
            before_ver = get_current_schema_version(conn)
            conn.execute("BEGIN IMMEDIATE")
            applied = apply_migrations(conn)
            if extra_migrations:
                for ver, name, fn in extra_migrations:
                    fn(conn)
                    conn.execute(
                        "INSERT INTO schema_version (version, name, applied_at) VALUES (?, ?, datetime('now'))",
                        (ver, name),
                    )
                    applied.append((ver, name))
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            if str(integrity).lower() != "ok":
                raise RuntimeError(f"Post-upgrade integrity check failed: {integrity}")
            conn.commit()
            after_ver = get_current_schema_version(conn)
            return {
                "success": True,
                "before_version": before_ver,
                "after_version": after_ver,
                "applied": applied,
                "backup_path": backup_info["filepath"] if backup_info else None,
            }
        except Exception as exc:
            try:
                conn.rollback()
            except Exception:
                pass
            conn.close()
            conn = None
            # Restore pre-upgrade snapshot if we took one
            if backup_info and os.path.exists(backup_info["filepath"]):
                if validate_backup_integrity(backup_info["filepath"]):
                    restore_backup(backup_info["filepath"], target_path=target_db)
            raise RuntimeError(f"Upgrade failed and rolled back cleanly: {exc}") from exc
        finally:
            if conn is not None:
                conn.close()
    finally:
        config.DB_PATH = orig_db


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HMS Ordered Schema Upgrade & Rollback Runner")
    parser.add_argument("--db", type=str, default=None, help="Target SQLite database path")
    args = parser.parse_args()
    res = run_upgrade(db_path=args.db)
    print(f"[UPGRADE OK] version {res['before_version']} -> {res['after_version']} | applied={res['applied']}")
