"""
backup_service.py -- Automated and on-demand database backup engine.
Provides online atomic sqlite backups with audit trails and retention management.
"""
import os
import sqlite3
import threading
from datetime import datetime
import config
from database.db_manager import get_connection, log_audit
from utils.exception_handler import ValidationError


_scheduler_timer = None
_scheduler_lock = threading.Lock()


def get_backup_dir():
    b_dir = getattr(config, "BACKUP_DIR", os.path.join(config.BASE_DIR, "backups"))
    os.makedirs(b_dir, exist_ok=True)
    return b_dir


def get_backup_settings() -> dict:
    conn = get_connection()
    try:
        try:
            row = conn.execute("SELECT * FROM backup_settings WHERE setting_id = 1").fetchone()
        except Exception:
            row = None
        if row:
            return dict(row)
        return {
            "setting_id": 1,
            "auto_enabled": 1,
            "interval_minutes": 360,
            "retention_count": 15,
            "last_auto_backup_at": "",
            "updated_at": "",
        }
    finally:
        conn.close()


def update_backup_settings(auto_enabled: int, interval_minutes: int, retention_count: int, performed_by: str = "admin") -> dict:
    try:
        interval_val = int(interval_minutes)
        retention_val = int(retention_count)
    except (TypeError, ValueError):
        raise ValidationError("Interval and retention count must be valid integers", field="interval_minutes")
    if interval_val < 5 or interval_val > 10080:
        raise ValidationError("Backup interval must be between 5 and 10080 minutes", field="interval_minutes")
    if retention_val < 1 or retention_val > 365:
        raise ValidationError("Retention count must be between 1 and 365 snapshots", field="retention_count")

    enabled_val = 1 if int(bool(auto_enabled)) else 0
    now_str = datetime.now().isoformat(timespec="seconds")
    conn = get_connection()
    try:
        conn.execute("""
            INSERT OR REPLACE INTO backup_settings (setting_id, auto_enabled, interval_minutes, retention_count, last_auto_backup_at, updated_at)
            VALUES (1, ?, ?, ?, COALESCE((SELECT last_auto_backup_at FROM backup_settings WHERE setting_id = 1), ''), ?)
        """, (enabled_val, interval_val, retention_val, now_str))
        log_audit(conn, "backup_settings", 1, "UPDATE", f"Updated backup policy (enabled={enabled_val}, every {interval_val}m, keep={retention_val})", performed_by)
        conn.commit()
        return get_backup_settings()
    finally:
        conn.close()


def backup_database(performed_by: str = "admin"):
    """
    Performs an atomic online backup of hms.db to the backups folder.
    Logs the backup operation to the audit trail and applies configured retention.
    """
    b_dir = get_backup_dir()
    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"hms_backup_{now_str}.db"
    backup_filepath = os.path.join(b_dir, backup_filename)
    settings = get_backup_settings()
    keep_count = max(1, int(settings.get("retention_count", 15)))

    src_conn = get_connection()
    try:
        dest_conn = sqlite3.connect(backup_filepath)
        try:
            # Atomic online sqlite3 backup
            src_conn.backup(dest_conn)
        finally:
            dest_conn.close()

        size_bytes = os.path.getsize(backup_filepath)
        size_kb = round(size_bytes / 1024, 2)
        iso_now = datetime.now().isoformat(timespec="seconds")

        # Audit log the backup event
        log_audit(
            src_conn,
            "system_backup",
            None,
            "INSERT",
            f"Created database snapshot '{backup_filename}' ({size_kb} KB)",
            performed_by
        )
        if performed_by == "auto_scheduler":
            try:
                src_conn.execute("UPDATE backup_settings SET last_auto_backup_at = ? WHERE setting_id = 1", (iso_now,))
            except Exception:
                pass
        src_conn.commit()

        # Clean up old backups per retention policy
        _prune_backups(b_dir, keep=keep_count)

        return {
            "success": True,
            "filename": backup_filename,
            "filepath": backup_filepath,
            "size_bytes": size_bytes,
            "size_kb": size_kb,
            "created_at": iso_now
        }
    finally:
        src_conn.close()


def start_backup_scheduler():
    """Starts the daemon scheduled automatic backup loop based on `backup_settings`."""
    global _scheduler_timer

    def _run_tick():
        global _scheduler_timer
        settings = get_backup_settings()
        try:
            if int(settings.get("auto_enabled", 1)) == 1 and os.path.exists(config.DB_PATH):
                backup_database(performed_by="auto_scheduler")
        except Exception:
            pass
        finally:
            interval_sec = max(300, int(settings.get("interval_minutes", 360)) * 60)
            with _scheduler_lock:
                _scheduler_timer = threading.Timer(interval_sec, _run_tick)
                _scheduler_timer.daemon = True
                _scheduler_timer.start()

    settings = get_backup_settings()
    interval_sec = max(300, int(settings.get("interval_minutes", 360)) * 60)
    with _scheduler_lock:
        if _scheduler_timer is not None:
            _scheduler_timer.cancel()
        _scheduler_timer = threading.Timer(interval_sec, _run_tick)
        _scheduler_timer.daemon = True
        _scheduler_timer.start()


def list_backups():
    """Returns metadata for all available database backup files."""
    b_dir = get_backup_dir()
    backups = []
    if not os.path.exists(b_dir):
        return backups

    for fname in os.listdir(b_dir):
        if fname.startswith("hms_backup_") and fname.endswith(".db"):
            fpath = os.path.join(b_dir, fname)
            stat = os.stat(fpath)
            iso_ts = datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds")
            backups.append({
                "filename": fname,
                "size_bytes": stat.st_size,
                "size_kb": round(stat.st_size / 1024, 2),
                "created_at": iso_ts,
                "modified_at": iso_ts
            })

    # Sort descending by modified date
    backups.sort(key=lambda x: x["modified_at"], reverse=True)
    return backups


def _prune_backups(b_dir: str, keep: int = 15):
    """Retains the most recent 'keep' backups, deleting older ones."""
    files = [
        os.path.join(b_dir, f) for f in os.listdir(b_dir)
        if f.startswith("hms_backup_") and f.endswith(".db")
    ]
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    for old_file in files[keep:]:
        try:
            os.remove(old_file)
        except OSError:
            pass
