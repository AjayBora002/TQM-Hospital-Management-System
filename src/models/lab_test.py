"""
lab_test.py -- Model for Diagnostic Pathology, Hematology, and Radiology Laboratory Tests.
Enforces Poka-Yoke automated flagging when clinical test results violate biological reference ranges.
"""
from datetime import datetime
from database.db_manager import get_connection, log_audit, stamp_audit_columns
from utils.exception_handler import ValidationError
import config


def _now():
    return datetime.now().isoformat(timespec="seconds")


def order_test(
    patient_id: int,
    doctor_id: int,
    test_name: str,
    category: str = None,
    unit: str = None,
    ref_min: float = None,
    ref_max: float = None,
    notes: str = "",
    performed_by: str = "doctor",
    status: str = "Pending",
    bill_id: int = None
):
    """
    Orders a diagnostic laboratory test for a patient.
    If test_name matches a standard template in config.LAB_TEST_TEMPLATES,
    reference values and category are auto-populated.
    """
    if not patient_id:
        raise ValidationError("Patient selection is required", field="patient_id")
    if not doctor_id:
        raise ValidationError("Doctor selection is required", field="doctor_id")
    if not test_name or not test_name.strip():
        raise ValidationError("Test name is required", field="test_name")

    template = config.LAB_TEST_TEMPLATES.get(test_name.strip())
    if template:
        category = category or template["category"]
        unit = unit or template["unit"]
        ref_min = ref_min if ref_min is not None else template["ref_min"]
        ref_max = ref_max if ref_max is not None else template["ref_max"]
    else:
        category = category or "General"
        unit = unit or "units"
        ref_min = float(ref_min or 0.0)
        ref_max = float(ref_max or 100.0)

    try:
        ref_min = float(ref_min)
        ref_max = float(ref_max)
    except (ValueError, TypeError):
        raise ValidationError("Reference ranges must be numeric values", field="ref_min")

    if ref_min >= ref_max:
        raise ValidationError(f"Reference minimum ({ref_min}) must be strictly less than reference maximum ({ref_max})", field="ref_min")

    if category and category not in (set(config.LAB_CATEGORIES) | {"General"}):
        raise ValidationError(f"Laboratory category must be one of {', '.join(config.LAB_CATEGORIES)}", field="category")

    conn = get_connection()
    try:
        # Check patient & doctor existence
        p = conn.execute("SELECT full_name FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
        if not p:
            raise ValidationError(f"Patient #{patient_id} does not exist", field="patient_id")
        d = conn.execute("SELECT full_name FROM doctors WHERE doctor_id = ?", (doctor_id,)).fetchone()
        if not d:
            raise ValidationError(f"Doctor #{doctor_id} does not exist", field="doctor_id")

        cur = conn.cursor()
        created_ts = _now()
        cur.execute(
            "INSERT INTO lab_tests "
            "(patient_id, doctor_id, test_name, category, unit, ref_min, ref_max, status, abnormal_flag, notes, bill_id, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,0,?,?,?)",
            (patient_id, doctor_id, test_name.strip(), category, unit, float(ref_min), float(ref_max), status or "Pending", notes or "", bill_id, created_ts)
        )
        test_id = cur.lastrowid
        lcols = [r["name"] for r in conn.execute("PRAGMA table_info(lab_tests)").fetchall()]
        if "sample_barcode" in lcols:
            yr = created_ts[:4] if len(created_ts) >= 4 else "2026"
            conn.execute("UPDATE lab_tests SET sample_barcode = ? WHERE test_id = ?", (f"LAB-{yr}-{test_id:05d}", test_id))
        cur.execute(
            "INSERT INTO lab_status_history (test_id, from_status, to_status, changed_by, changed_at, reason) "
            "VALUES (?, NULL, ?, ?, ?, ?)",
            (test_id, status or "Pending", performed_by, created_ts, notes or f"Lab test ordered ({status or 'Pending'})")
        )
        log_audit(conn, "lab_tests", test_id, "INSERT", f"Ordered '{test_name}' for patient '{p['full_name']}'", performed_by)
        stamp_audit_columns(conn, "lab_tests", "test_id", test_id, performed_by, is_insert=True)
        conn.commit()
        return test_id
    finally:
        conn.close()


def record_result(test_id: int, result_value: float, notes: str = "", performed_by: str = "lab_tech"):
    """
    Records the quantitative result for an ordered lab test.
    Poka-Yoke: Automatically cross-references result_value against ref_min and ref_max.
    If outside the reference interval, abnormal_flag is automatically set to 1.
    """
    if not test_id:
        raise ValidationError("Test ID is required", field="test_id")
    try:
        val = float(result_value)
    except (TypeError, ValueError):
        raise ValidationError("Numeric result value is required", field="result_value")

    conn = get_connection()
    try:
        t = conn.execute("SELECT * FROM lab_tests WHERE test_id = ?", (test_id,)).fetchone()
        if not t:
            raise ValidationError(f"Lab test #{test_id} not found", field="test_id")
        if t["status"] == "Completed":
            raise ValidationError(f"Lab test #{test_id} is already marked Completed", field="test_id")

        if t["ref_min"] >= 0 and val < 0:
            raise ValidationError(f"Result value ({val}) cannot be negative for '{t['test_name']}'", field="result_value")

        is_abnormal = 1 if (val < t["ref_min"] or val > t["ref_max"]) else 0
        completed_ts = _now()

        # If legacy status "Pending", transition directly to "Completed" for backward compatibility
        new_status = "Completed" if t["status"] == "Pending" else "Processing"

        conn.execute(
            "UPDATE lab_tests SET result_value=?, status=?, abnormal_flag=?, notes=?, completed_at=COALESCE(completed_at, ?) "
            "WHERE test_id=?",
            (val, new_status, is_abnormal, (notes or t["notes"] or "").strip(), completed_ts, test_id)
        )
        if new_status != t["status"]:
            conn.execute(
                "INSERT INTO lab_status_history (test_id, from_status, to_status, changed_by, changed_at, reason) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (test_id, t["status"], new_status, performed_by, completed_ts, f"Result recorded: {val}")
            )
        flag_desc = "ABNORMAL" if is_abnormal else "NORMAL"
        if is_abnormal:
            try:
                from models.safety_dqi import create_safety_alert
                create_safety_alert(
                    conn,
                    alert_type="CRITICAL_LAB",
                    patient_id=t["patient_id"],
                    summary=f"Abnormal {t['test_name']}: {val} {t['unit']} (Ref {t['ref_min']}-{t['ref_max']})",
                    severity="Critical",
                    source_table="lab_tests",
                    source_id=test_id,
                    target_role="Doctor",
                    sla_minutes=15,
                    performed_by=performed_by,
                )
            except Exception:
                pass
        log_audit(
            conn, "lab_tests", test_id, "UPDATE",
            f"Recorded result {val} {t['unit']} ({flag_desc}) for {t['test_name']}",
            performed_by
        )
        stamp_audit_columns(conn, "lab_tests", "test_id", test_id, performed_by, is_insert=False)
        conn.commit()
        return get_by_id(test_id)
    finally:
        conn.close()


def update_status(test_id: int, new_status: str, changed_by: str = "system", reason: str = None, validate_transition: bool = True, verified_by: str = None):
    from utils.validators import validate_lab_order_transition
    conn = get_connection()
    try:
        t = conn.execute("SELECT * FROM lab_tests WHERE test_id = ?", (test_id,)).fetchone()
        if not t:
            raise ValidationError(f"Lab test #{test_id} not found", field="test_id")
        from_status = t["status"]

        if validate_transition:
            validate_lab_order_transition(from_status, new_status)

        # Gate 1: SR-LAB-05: Block sample collection and processing while linked bill is unpaid
        if new_status in ("Collected", "Processing"):
            if t["bill_id"]:
                bill = conn.execute("SELECT payment_status FROM bills WHERE bill_id = ?", (t["bill_id"],)).fetchone()
                if not bill or bill["payment_status"] != "Paid":
                    raise ValidationError(
                        f"Sample collection and processing blocked: Linked bill #{t['bill_id']} is unpaid (Status: {bill['payment_status'] if bill else 'Missing'}). (SR-LAB-05)",
                        field="payment_status"
                    )
            elif from_status in ("Ordered", "Billing Pending"):
                raise ValidationError(
                    "Sample collection and processing blocked: Lab order requires payment before collection. (SR-LAB-05)",
                    field="payment_status"
                )

        # Gate 2: Block release before verification
        if new_status == "Released":
            v_user = verified_by or t["verified_by"]
            v_time = t["verified_at"]
            if not v_user or (not v_time and not verified_by):
                raise ValidationError(
                    "Test result release blocked: Result must be verified by a pathologist or doctor before release.",
                    field="verified_by"
                )

        now_ts = _now()
        updates = ["status = ?"]
        params = [new_status]

        if new_status == "Collected":
            updates.append("sample_collected_at = COALESCE(sample_collected_at, ?)")
            params.append(now_ts)
        elif new_status == "Verified":
            v_user = verified_by or changed_by or "pathologist"
            updates.append("verified_by = ?")
            params.append(v_user)
            updates.append("verified_at = COALESCE(verified_at, ?)")
            params.append(now_ts)
        elif new_status in ("Released", "Completed"):
            updates.append("completed_at = COALESCE(completed_at, ?)")
            params.append(now_ts)

        params.append(test_id)
        conn.execute(f"UPDATE lab_tests SET {', '.join(updates)} WHERE test_id = ?", params)
        conn.execute(
            "INSERT INTO lab_status_history (test_id, from_status, to_status, changed_by, changed_at, reason) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (test_id, from_status, new_status, changed_by or "system", now_ts, reason or f"Status transitioned to {new_status}")
        )
        log_audit(conn, "lab_tests", test_id, "UPDATE", f"Lab test #{test_id} transitioned from {from_status} to {new_status}", changed_by)
        stamp_audit_columns(conn, "lab_tests", "test_id", test_id, changed_by, is_insert=False)
        conn.commit()
        return get_by_id(test_id)
    finally:
        conn.close()


def link_bill(test_id: int, bill_id: int, changed_by: str = "billing_system"):
    conn = get_connection()
    try:
        t = conn.execute("SELECT status FROM lab_tests WHERE test_id = ?", (test_id,)).fetchone()
        if not t:
            raise ValidationError(f"Lab test #{test_id} not found", field="test_id")
        conn.execute("UPDATE lab_tests SET bill_id = ? WHERE test_id = ?", (bill_id, test_id))
        conn.commit()
    finally:
        conn.close()
    if t["status"] == "Ordered":
        update_status(test_id, "Billing Pending", changed_by=changed_by, reason=f"Linked to bill #{bill_id}")
    return get_by_id(test_id)


def collect_sample(test_id: int, collected_by: str = "phlebotomist", notes: str = ""):
    return update_status(test_id, "Collected", changed_by=collected_by, reason=notes or "Sample collected")


def accept_sample(test_id: int, accepted_by: str = "lab_technician", notes: str = ""):
    return update_status(test_id, "Accepted", changed_by=accepted_by, reason=notes or "Sample received in lab")


def verify_result(test_id: int, verified_by: str = "pathologist", notes: str = ""):
    return update_status(test_id, "Verified", changed_by=verified_by, verified_by=verified_by, reason=notes or "Result verified")


def release_result(test_id: int, released_by: str = "pathologist", notes: str = ""):
    return update_status(test_id, "Released", changed_by=released_by, reason=notes or "Result released to patient")


def get_status_history(test_id: int):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT history_id, test_id, from_status, to_status, changed_by, changed_at, reason "
            "FROM lab_status_history WHERE test_id = ? ORDER BY history_id ASC",
            (test_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_by_id(test_id: int):
    conn = get_connection()
    try:
        row = conn.execute("""
            SELECT l.*, p.full_name as patient_name, d.full_name as doctor_name
            FROM lab_tests l
            JOIN patients p ON l.patient_id = p.patient_id
            JOIN doctors d ON l.doctor_id = d.doctor_id
            WHERE l.test_id = ?
        """, (test_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_all():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT l.*, p.full_name as patient_name, d.full_name as doctor_name
            FROM lab_tests l
            JOIN patients p ON l.patient_id = p.patient_id
            JOIN doctors d ON l.doctor_id = d.doctor_id
            ORDER BY l.test_id DESC
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def list_by_patient(patient_id: int):
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT l.*, p.full_name as patient_name, d.full_name as doctor_name
            FROM lab_tests l
            JOIN patients p ON l.patient_id = p.patient_id
            JOIN doctors d ON l.doctor_id = d.doctor_id
            WHERE l.patient_id = ?
            ORDER BY l.test_id DESC
        """, (patient_id,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def list_abnormal():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT l.*, p.full_name as patient_name, d.full_name as doctor_name
            FROM lab_tests l
            JOIN patients p ON l.patient_id = p.patient_id
            JOIN doctors d ON l.doctor_id = d.doctor_id
            WHERE l.abnormal_flag = 1
            ORDER BY l.test_id DESC
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
