"""doctor.py -- Data-access functions for the doctors table."""
from datetime import datetime
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db_manager import get_connection, log_audit  # noqa: E402


def now():
    return datetime.now().isoformat(timespec="seconds")


def list_all():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM doctors ORDER BY doctor_id DESC").fetchall()
    conn.close()
    return rows


def choices_map():
    """Returns {'Dr Name (Department)': doctor_id} for active doctors."""
    conn = get_connection()
    rows = conn.execute("SELECT doctor_id, full_name, department FROM doctors WHERE COALESCE(is_active, 1) = 1").fetchall()
    conn.close()
    return {f"{r['full_name']} ({r['department']})": r["doctor_id"] for r in rows}


def add(full_name, department, phone):
    from utils.validators import validate_doctor_payload
    validate_doctor_payload({
        "full_name": full_name,
        "department": department,
        "phone": phone
    })
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO doctors (full_name, department, phone, created_at) VALUES (?,?,?,?)",
                (str(full_name).strip(), department, phone, now()))
    new_id = cur.lastrowid
    # Seed default schedule for newly created doctor
    now_ts = now()
    seed_sched = []
    for wd in range(5):  # Mon-Fri
        seed_sched.append((new_id, wd, "09:00", "17:00", 15, now_ts))
    seed_sched.append((new_id, 5, "09:00", "13:00", 15, now_ts))  # Saturday
    cur.executemany(
        "INSERT INTO doctor_schedule (doctor_id, weekday, start_time, end_time, slot_minutes, created_at) "
        "VALUES (?,?,?,?,?,?)",
        seed_sched
    )
    log_audit(conn, "doctors", new_id, "INSERT", f"Added doctor '{full_name}'")
    conn.commit()
    conn.close()
    return new_id


def update(doctor_id, full_name, department, phone):
    from utils.validators import validate_doctor_payload
    validate_doctor_payload({
        "full_name": full_name,
        "department": department,
        "phone": phone
    })
    conn = get_connection()
    conn.execute("UPDATE doctors SET full_name=?, department=?, phone=? WHERE doctor_id=?",
                 (str(full_name).strip(), department, phone, doctor_id))
    log_audit(conn, "doctors", doctor_id, "UPDATE", "Doctor record updated")
    conn.commit()
    conn.close()


def delete(doctor_id):
    conn = get_connection()
    conn.execute("DELETE FROM doctors WHERE doctor_id=?", (doctor_id,))
    log_audit(conn, "doctors", doctor_id, "DELETE", "Doctor record deleted")
    conn.commit()
    conn.close()
