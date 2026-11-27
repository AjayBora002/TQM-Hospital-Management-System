#!/usr/bin/env python3
"""
restore_backup.py -- Database Backup Verification & Disaster Recovery Utility.

Validates an SQLite backup snapshot using 'PRAGMA integrity_check' and safely
restores it into the designated target database path using SQLite's atomic online backup API.
"""
import os
import sys
import argparse
import sqlite3

# Ensure project root and src/ are in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import config


def validate_backup_integrity(backup_path: str) -> bool:
    """
    Validates SQLite database integrity using PRAGMA integrity_check.
    Returns True if database passes integrity check, False or raises otherwise.
    """
    if not os.path.isfile(backup_path):
        raise FileNotFoundError(f"Backup file not found at: {backup_path}")

    conn = sqlite3.connect(backup_path)
    try:
        cursor = conn.cursor()
        cursor.execute("PRAGMA integrity_check;")
        rows = cursor.fetchall()
        if rows and len(rows) == 1 and rows[0][0] == "ok":
            return True
        else:
            issues = "; ".join(r[0] for r in rows)
            raise ValueError(f"Database integrity check failed: {issues}")
    finally:
        conn.close()


def restore_backup(backup_path: str, target_path: str = None) -> dict:
    """
    Validates backup integrity and restores it into target_path.
    If target_path is not specified, defaults to config.DB_PATH.
    Uses SQLite's online backup API for an atomic, clean copy.
    """
    if target_path is None:
        target_path = getattr(config, "DB_PATH", os.path.join(BASE_DIR, "hms.db"))

    # 1. Validate backup file integrity
    print(f"[*] Validating backup integrity: {backup_path}")
    validate_backup_integrity(backup_path)
    print("    -> PRAGMA integrity_check: OK")

    # 2. Ensure target directory exists
    target_dir = os.path.dirname(os.path.abspath(target_path))
    os.makedirs(target_dir, exist_ok=True)

    # 3. Perform atomic copy via sqlite3 online backup
    print(f"[*] Restoring snapshot into target: {target_path}")
    src_conn = sqlite3.connect(backup_path)
    try:
        dest_conn = sqlite3.connect(target_path)
        try:
            src_conn.backup(dest_conn)
        finally:
            dest_conn.close()
    finally:
        src_conn.close()

    # 4. Verify target database post-restoration
    target_conn = sqlite3.connect(target_path)
    try:
        cur = target_conn.cursor()
        cur.execute("PRAGMA integrity_check;")
        target_check = cur.fetchone()[0]
        if target_check != "ok":
            raise ValueError(f"Restored target database failed integrity check: {target_check}")
    finally:
        target_conn.close()

    print(f"[+] Disaster recovery restoration successful! Target database is verified healthy.")
    return {
        "success": True,
        "backup_path": backup_path,
        "target_path": target_path,
        "integrity": "ok"
    }


def find_latest_backup() -> str:
    """Finds the most recent backup file in the backups folder."""
    backup_dir = getattr(config, "BACKUP_DIR", os.path.join(BASE_DIR, "backups"))
    if not os.path.exists(backup_dir):
        return None
    backups = [
        os.path.join(backup_dir, f) for f in os.listdir(backup_dir)
        if f.startswith("hms_backup_") and f.endswith(".db")
    ]
    if not backups:
        return None
    backups.sort(key=os.path.getmtime, reverse=True)
    return backups[0]


def main():
    parser = argparse.ArgumentParser(description="HMS Database Backup Verification and Restore Utility")
    parser.add_argument("--backup", "-b", help="Path to backup .db file (defaults to most recent in backups/)")
    parser.add_argument("--target", "-t", help="Target path to restore into (defaults to config.DB_PATH)")
    parser.add_argument("--check-only", action="store_true", help="Only validate backup integrity without restoring")
    args = parser.parse_args()

    backup_file = args.backup
    if not backup_file:
        backup_file = find_latest_backup()
        if not backup_file:
            print("[-] Error: No backup file specified and no backups found in backups/ directory.")
            sys.exit(1)
        print(f"[*] Using latest discovered backup: {backup_file}")

    try:
        if args.check_only:
            validate_backup_integrity(backup_file)
            print(f"[+] Backup integrity check passed: {backup_file}")
            sys.exit(0)

        result = restore_backup(backup_file, args.target)
        print(f"[+] Restored successfully to {result['target_path']}")
        sys.exit(0)
    except Exception as ex:
        print(f"[-] Restoration failed: {ex}")
        sys.exit(1)


if __name__ == "__main__":
    main()
