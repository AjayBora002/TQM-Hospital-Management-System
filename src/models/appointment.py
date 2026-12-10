"""appointment.py -- Data-access functions for the appointments table."""
import sqlite3
from datetime import datetime, timedelta
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db_manager import get_connection, log_audit, stamp_audit_columns  # noqa: E402


def now():
    return datetime.now().isoformat(timespec="seconds")


def list_all():
    conn = get_connection()
    rows = conn.execute("""
        SELECT a.appointment_id, p.full_name AS patient, d.full_name AS doctor,
               a.appt_date, a.appt_time, a.status
        FROM appointments a
        JOIN patients p ON p.patient_id = a.patient_id
        JOIN doctors d ON d.doctor_id = a.doctor_id
        ORDER BY a.appointment_id DESC
    """).fetchall()
    conn.close()
    return rows


def get_by_id(appointment_id: int):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM appointments WHERE appointment_id = ?", (appointment_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def add(patient_id, doctor_id, appt_date, appt_time, status="Scheduled", changed_by="system", reason=None):
    from utils.validators import validate_appointment_payload
    validate_appointment_payload({
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "appt_date": appt_date,
        "appt_time": appt_time,
        "status": status
    })
    conn = get_connection()
    try:
        # Wrap booking in BEGIN IMMEDIATE to lock table and prevent double-booking races
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO appointments (patient_id, doctor_id, appt_date, appt_time, status, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (patient_id, doctor_id, appt_date, appt_time, status, now())
        )
        new_id = cur.lastrowid
        # Write initial state to status history
        cur.execute(
            "INSERT INTO appointment_status_history (appointment_id, from_status, to_status, changed_by, changed_at, reason) "
            "VALUES (?, NULL, ?, ?, ?, ?)",
            (new_id, status, changed_by or "system", now(), reason or "Initial booking")
        )
        log_audit(conn, "appointments", new_id, "INSERT", f"Appointment booked (Doctor: {doctor_id}, Slot: {appt_time} on {appt_date})")
        stamp_audit_columns(conn, "appointments", "appointment_id", new_id, changed_by or "system", is_insert=True)
        conn.commit()
        return new_id
    except sqlite3.IntegrityError:
        conn.rollback()
        raise
    finally:
        conn.close()


def update(appointment_id, patient_id, doctor_id, appt_date, appt_time, status, changed_by="system", reason=None, validate_transition=False):
    from utils.validators import validate_appointment_payload, validate_appointment_transition
    validate_appointment_payload({
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "appt_date": appt_date,
        "appt_time": appt_time,
        "status": status
    })
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        current = conn.execute("SELECT status FROM appointments WHERE appointment_id = ?", (appointment_id,)).fetchone()
        from_status = current["status"] if current else None

        if from_status and from_status != status and validate_transition:
            validate_appointment_transition(from_status, status)

        conn.execute(
            "UPDATE appointments SET patient_id=?, doctor_id=?, appt_date=?, appt_time=?, status=? "
            "WHERE appointment_id=?",
            (patient_id, doctor_id, appt_date, appt_time, status, appointment_id)
        )
        if from_status and from_status != status:
            conn.execute(
                "INSERT INTO appointment_status_history (appointment_id, from_status, to_status, changed_by, changed_at, reason) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (appointment_id, from_status, status, changed_by or "system", now(), reason or f"Status changed to {status}")
            )
        log_audit(conn, "appointments", appointment_id, "UPDATE", f"Appointment updated (Status: {status})")
        stamp_audit_columns(conn, "appointments", "appointment_id", appointment_id, changed_by or "system", is_insert=False)
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_status(appointment_id, new_status, changed_by="system", reason=None, validate_transition=True):
    from utils.validators import validate_appointment_transition
    from utils.exception_handler import ValidationError
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        current = conn.execute("SELECT status FROM appointments WHERE appointment_id = ?", (appointment_id,)).fetchone()
        if not current:
            raise ValidationError(f"Appointment #{appointment_id} not found.", field="appointment_id")
        from_status = current["status"]

        if validate_transition:
            validate_appointment_transition(from_status, new_status)

        conn.execute("UPDATE appointments SET status=? WHERE appointment_id=?", (new_status, appointment_id))
        conn.execute(
            "INSERT INTO appointment_status_history (appointment_id, from_status, to_status, changed_by, changed_at, reason) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (appointment_id, from_status, new_status, changed_by or "system", now(), reason or f"Status transitioned to {new_status}")
        )
        log_audit(conn, "appointments", appointment_id, "UPDATE", f"Appointment status transitioned from {from_status} to {new_status}")
        stamp_audit_columns(conn, "appointments", "appointment_id", appointment_id, changed_by or "system", is_insert=False)
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_status_history(appointment_id: int):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT history_id, appointment_id, from_status, to_status, changed_by, changed_at, reason "
            "FROM appointment_status_history WHERE appointment_id = ? ORDER BY history_id ASC",
            (appointment_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def delete(appointment_id):
    conn = get_connection()
    conn.execute("DELETE FROM appointments WHERE appointment_id=?", (appointment_id,))
    log_audit(conn, "appointments", appointment_id, "DELETE", "Appointment deleted")
    conn.commit()
    conn.close()


def has_conflict(doctor_id, appt_date, appt_time, exclude_id=None):
    """Poka-Yoke: Check if the doctor already has an active appointment at this date & time."""
    conn = get_connection()
    query = """
        SELECT a.appointment_id, p.full_name AS patient, d.full_name AS doctor, a.appt_date, a.appt_time
        FROM appointments a
        JOIN patients p ON p.patient_id = a.patient_id
        JOIN doctors d ON d.doctor_id = a.doctor_id
        WHERE a.doctor_id = ? AND a.appt_date = ? AND a.appt_time = ? AND a.status NOT IN ('Cancelled', 'No-show')
    """
    params = [doctor_id, appt_date, appt_time]
    if exclude_id:
        query += " AND a.appointment_id != ?"
        params.append(exclude_id)

    row = conn.execute(query, tuple(params)).fetchone()
    conn.close()
    return row


def has_patient_conflict(patient_id, appt_date, appt_time, exclude_id=None):
    """Poka-Yoke: Check if patient is already booked for another appointment at the same slot."""
    conn = get_connection()
    query = """
        SELECT a.appointment_id, d.full_name AS doctor, a.appt_date, a.appt_time
        FROM appointments a
        JOIN doctors d ON d.doctor_id = a.doctor_id
        WHERE a.patient_id = ? AND a.appt_date = ? AND a.appt_time = ? AND a.status NOT IN ('Cancelled', 'No-show')
    """
    params = [patient_id, appt_date, appt_time]
    if exclude_id:
        query += " AND a.appointment_id != ?"
        params.append(exclude_id)

    row = conn.execute(query, tuple(params)).fetchone()
    conn.close()
    return row


def get_doctor_booked_slots(doctor_id, appt_date):
    """Fetch all confirmed or scheduled time slots for a doctor on a specific date."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT appt_time FROM appointments WHERE doctor_id=? AND appt_date=? AND status NOT IN ('Cancelled', 'No-show')",
        (doctor_id, appt_date)
    ).fetchall()
    conn.close()
    return [r["appt_time"] for r in rows]


def get_doctor_slots_from_schedule(doctor_id, appt_date):
    """Derive doctor's daily slots based on doctor_schedule table."""
    try:
        dt = datetime.strptime(appt_date, "%Y-%m-%d")
        weekday = dt.weekday()
    except Exception:
        weekday = 0

    conn = get_connection()
    try:
        schedules = conn.execute(
            "SELECT start_time, end_time, slot_minutes FROM doctor_schedule "
            "WHERE doctor_id = ? AND weekday = ? ORDER BY start_time ASC",
            (doctor_id, weekday)
        ).fetchall()
        if not schedules:
            from config import STANDARD_APPOINTMENT_SLOTS
            return list(STANDARD_APPOINTMENT_SLOTS)

        slots = []
        for sched in schedules:
            st = datetime.strptime(sched["start_time"], "%H:%M")
            et = datetime.strptime(sched["end_time"], "%H:%M")
            step = timedelta(minutes=sched["slot_minutes"] or 15)
            curr = st
            while curr < et:
                slots.append(curr.strftime("%H:%M"))
                curr += step
        return slots
    finally:
        conn.close()


def is_doctor_on_leave(doctor_id: int, appt_date: str, conn=None) -> bool:
    """Returns True if the given doctor has an Approved leave covering appt_date."""
    if not doctor_id or not appt_date:
        return False
    own_conn = conn is None
    if own_conn:
        conn = get_connection()
    try:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "staff_leaves" not in tbls or "staff" not in tbls:
            return False
        doc = conn.execute("SELECT doctor_id, full_name FROM doctors WHERE doctor_id = ?", (int(doctor_id),)).fetchone()
        if not doc:
            return False
        d_date = str(appt_date)[:10]
        row = conn.execute(
            """
            SELECT sl.leave_id
            FROM staff_leaves sl
            JOIN staff st ON st.staff_id = sl.staff_id
            WHERE sl.status = 'Approved'
              AND sl.start_date <= ? AND sl.end_date >= ?
              AND LOWER(TRIM(st.full_name)) = LOWER(TRIM(?))
            LIMIT 1
            """,
            (d_date, d_date, doc["full_name"]),
        ).fetchone()
        return row is not None
    finally:
        if own_conn:
            conn.close()


def get_doctor_available_slots(doctor_id, appt_date):
    """Return status of all schedule slots for a given doctor on a date."""
    if is_doctor_on_leave(doctor_id, appt_date):
        return []
    all_slots = get_doctor_slots_from_schedule(doctor_id, appt_date)
    booked = set(get_doctor_booked_slots(doctor_id, appt_date))
    return [
        {"slot": slot, "available": slot not in booked}
        for slot in all_slots
    ]

