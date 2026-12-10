"""
admission.py -- Model for Inpatient Admission and Discharge Stay Tracking.
Connects bed allocations directly to timed clinical stays with audit trails.
"""
from datetime import datetime
import sqlite3
from database.db_manager import get_connection, log_audit, record_room_status_history, record_admission_status_history
from utils.exception_handler import ValidationError, ConflictError


def _now():
    return datetime.now().isoformat(timespec="seconds")


def admit_patient(patient_id: int, room_id: int, admission_date=None, diagnosis="", performed_by="front_desk_user"):
    """
    Admits a patient to a specified room/ward.
    Updates room status to 'Occupied' and patient record with room_id.
    """
    if not patient_id:
        raise ValidationError("Patient ID is required", field="patient_id")
    if not room_id:
        raise ValidationError("Room ID is required", field="room_id")

    from utils.validators import is_valid_date
    admission_date = str(admission_date or _now()[:10]).strip()
    if not is_valid_date(admission_date):
        raise ValidationError("Admission date must be in YYYY-MM-DD format", field="admission_date")
    today_str = _now()[:10]
    if admission_date > today_str:
        raise ValidationError(f"Admission date cannot be in the future ({admission_date} > {today_str})", field="admission_date")

    conn = get_connection()
    try:
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            raise ConflictError("Room allocation is currently locked by another transaction", field="room_id")

        # Verify patient exists
        p = conn.execute("SELECT patient_id, full_name, room_id FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
        if not p:
            conn.rollback()
            raise ValidationError(f"Patient #{patient_id} not found", field="patient_id")
        if p["room_id"]:
            active = conn.execute(
                "SELECT admission_id FROM admissions WHERE patient_id = ? AND status = 'Admitted'",
                (patient_id,)
            ).fetchone()
            if active:
                conn.rollback()
                raise ValidationError(f"Patient is already admitted (Stay #{active['admission_id']})", field="patient_id")

        # Verify room exists and is available
        r = conn.execute("SELECT room_id, room_number, status, rate_per_day FROM rooms WHERE room_id = ?", (room_id,)).fetchone()
        if not r:
            conn.rollback()
            raise ValidationError(f"Room #{room_id} not found", field="room_id")
        if r["status"] == "Occupied":
            conn.rollback()
            raise ConflictError(f"Room #{r['room_number']} is currently occupied", field="room_id")
        if r["status"] == "Isolation":
            conn.rollback()
            raise ValidationError(f"Room #{r['room_number']} is in Isolation and cannot be allocated", field="room_id")

        existing_active = conn.execute(
            "SELECT admission_id FROM admissions WHERE room_id = ? AND status = 'Admitted'",
            (room_id,),
        ).fetchone()
        if existing_active:
            conn.rollback()
            raise ConflictError(f"Room #{r['room_number']} already has an active admission", field="room_id")

        cursor = conn.cursor()
        now_ts = _now()
        acols = {col["name"] for col in conn.execute("PRAGMA table_info(admissions)").fetchall()}
        rcols = {col["name"] for col in conn.execute("PRAGMA table_info(rooms)").fetchall()}
        # 1. Create admission stay record
        try:
            if "created_by" in acols:
                cursor.execute(
                    "INSERT INTO admissions (patient_id, room_id, admission_date, status, diagnosis, created_at, created_by, updated_by, updated_at) "
                    "VALUES (?,?,?, 'Admitted', ?, ?, ?, ?, ?)",
                    (patient_id, room_id, admission_date, (diagnosis or "").strip(), now_ts, performed_by, performed_by, now_ts)
                )
            else:
                cursor.execute(
                    "INSERT INTO admissions (patient_id, room_id, admission_date, status, diagnosis, created_at) "
                    "VALUES (?,?,?, 'Admitted', ?, ?)",
                    (patient_id, room_id, admission_date, (diagnosis or "").strip(), now_ts)
                )
        except sqlite3.IntegrityError:
            conn.rollback()
            raise ConflictError(f"Room #{r['room_number']} is already allocated", field="room_id")
        admission_id = cursor.lastrowid

        # 2. Assign room to patient
        cursor.execute("UPDATE patients SET room_id = ?, updated_at = ? WHERE patient_id = ?", (room_id, now_ts, patient_id))

        # 3. Mark room as Occupied
        if "updated_by" in rcols:
            cursor.execute("UPDATE rooms SET status = 'Occupied', updated_by = ?, updated_at = ? WHERE room_id = ?", (performed_by, now_ts, room_id))
        else:
            cursor.execute("UPDATE rooms SET status = 'Occupied' WHERE room_id = ?", (room_id,))

        record_room_status_history(conn, room_id, r["status"], "Occupied", f"Admitted patient #{patient_id} (Stay #{admission_id})", performed_by)
        record_admission_status_history(conn, admission_id, None, "Admitted", f"Admitted to Room #{r['room_number']}", performed_by)

        # 4. Audit logging
        log_audit(
            conn,
            "admissions",
            admission_id,
            "INSERT",
            f"Admitted patient '{p['full_name']}' to Room #{r['room_number']}. Diagnosis: {diagnosis or 'General Admission'}",
            performed_by
        )
        conn.commit()
        return admission_id
    finally:
        conn.close()


def discharge_admission(admission_id: int, discharge_date=None, discharge_notes="", room_status_after="Available", performed_by="front_desk_user"):
    """
    Completes an inpatient admission stay, releases the room/bed, and logs clinical notes.
    """
    from utils.validators import is_valid_date
    discharge_date = str(discharge_date or _now()[:10]).strip()
    if not is_valid_date(discharge_date):
        raise ValidationError("Discharge date must be in YYYY-MM-DD format", field="discharge_date")

    conn = get_connection()
    try:
        adm = conn.execute(
            "SELECT a.*, p.full_name, r.room_number FROM admissions a "
            "JOIN patients p ON a.patient_id = p.patient_id "
            "JOIN rooms r ON a.room_id = r.room_id "
            "WHERE a.admission_id = ?",
            (admission_id,)
        ).fetchone()

        if not adm:
            raise ValidationError(f"Admission stay #{admission_id} not found", field="admission_id")
        if adm["status"] == "Discharged":
            raise ValidationError(f"Admission stay #{admission_id} is already discharged", field="admission_id")

        if discharge_date < adm["admission_date"]:
            raise ValidationError(
                f"Discharge date ({discharge_date}) cannot be earlier than admission date ({adm['admission_date']})",
                field="discharge_date"
            )

        now_ts = _now()
        cursor = conn.cursor()

        # 1. Mark admission discharged
        acols = {r["name"] for r in conn.execute("PRAGMA table_info(admissions)").fetchall()}
        rcols = {r["name"] for r in conn.execute("PRAGMA table_info(rooms)").fetchall()}
        old_room_row = conn.execute("SELECT status FROM rooms WHERE room_id = ?", (adm["room_id"],)).fetchone()
        old_room_status = old_room_row["status"] if old_room_row else "Occupied"
        target_status = room_status_after if room_status_after in ["Available", "Cleaning / Sanitizing"] else "Available"
        if "bed_ready_at" in acols:
            ready_ts = now_ts if target_status == "Available" else None
            if "updated_by" in acols:
                cursor.execute(
                    "UPDATE admissions SET status = 'Discharged', discharge_date = ?, discharge_notes = ?, bed_cleaned_at = ?, bed_ready_at = ?, updated_by = ?, updated_at = ? WHERE admission_id = ?",
                    (discharge_date, (discharge_notes or "").strip(), ready_ts, ready_ts, performed_by, now_ts, admission_id),
                )
            else:
                cursor.execute(
                    "UPDATE admissions SET status = 'Discharged', discharge_date = ?, discharge_notes = ?, bed_cleaned_at = ?, bed_ready_at = ? WHERE admission_id = ?",
                    (discharge_date, (discharge_notes or "").strip(), ready_ts, ready_ts, admission_id),
                )
        else:
            cursor.execute(
                "UPDATE admissions SET status = 'Discharged', discharge_date = ?, discharge_notes = ? WHERE admission_id = ?",
                (discharge_date, (discharge_notes or "").strip(), admission_id),
            )

        # 2. Release room
        if "last_vacated_at" in rcols and "bed_ready_at" in rcols:
            ready_ts = now_ts if target_status == "Available" else None
            cursor.execute(
                "UPDATE rooms SET status = ?, last_vacated_at = ?, bed_ready_at = ? WHERE room_id = ?",
                (target_status, now_ts, ready_ts, adm["room_id"]),
            )
        else:
            cursor.execute("UPDATE rooms SET status = ? WHERE room_id = ?", (target_status, adm["room_id"]))

        record_room_status_history(conn, adm["room_id"], old_room_status, target_status, f"Discharged admission #{admission_id}", performed_by)
        record_admission_status_history(conn, admission_id, adm["status"], "Discharged", discharge_notes or "Discharged", performed_by)

        # 3. Clear patient room assignment
        cursor.execute("UPDATE patients SET room_id = NULL, updated_at = ? WHERE patient_id = ?", (now_ts, adm["patient_id"]))

        # 4. Audit logging
        log_audit(
            conn,
            "admissions",
            admission_id,
            "UPDATE",
            f"Discharged patient '{adm['full_name']}' from Room #{adm['room_number']}. Bed status: '{target_status}'. Notes: {discharge_notes}",
            performed_by
        )
        conn.commit()
        return {
            "admission_id": admission_id,
            "patient_name": adm["full_name"],
            "room_number": adm["room_number"],
            "discharge_date": discharge_date,
            "room_status": target_status
        }
    finally:
        conn.close()


def list_admissions(active_only=False):
    conn = get_connection()
    try:
        query = (
            "SELECT a.*, p.full_name as patient_name, p.phone as patient_phone, "
            "r.room_number, r.room_type, r.rate_per_day "
            "FROM admissions a "
            "JOIN patients p ON a.patient_id = p.patient_id "
            "JOIN rooms r ON a.room_id = r.room_id "
        )
        if active_only:
            query += "WHERE a.status = 'Admitted' "
        query += "ORDER BY a.admission_id DESC"
        rows = conn.execute(query).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_patient_admissions(patient_id: int):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT a.*, r.room_number, r.room_type, r.rate_per_day "
            "FROM admissions a "
            "JOIN rooms r ON a.room_id = r.room_id "
            "WHERE a.patient_id = ? ORDER BY a.admission_id DESC",
            (patient_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_active_admission(patient_id: int):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT a.*, r.room_number, r.room_type, r.rate_per_day "
            "FROM admissions a "
            "JOIN rooms r ON a.room_id = r.room_id "
            "WHERE a.patient_id = ? AND a.status = 'Admitted'",
            (patient_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()
