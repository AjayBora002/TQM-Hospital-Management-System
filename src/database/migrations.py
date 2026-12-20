"""
migrations.py -- Ordered Idempotent Schema Migrations & schema_version Tracking.
Every migration runs safely inside a transaction and is recorded in `schema_version`.
"""
from datetime import datetime
import config


def _now():
    return datetime.now().isoformat(timespec="seconds")


def ensure_schema_version_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS schema_version (
            version    INTEGER PRIMARY KEY,
            name       TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
    """)


def get_current_schema_version(conn) -> int:
    ensure_schema_version_table(conn)
    row = conn.execute("SELECT MAX(version) AS v FROM schema_version").fetchone()
    return int(row["v"] or 0) if row else 0


def _table_columns(conn, table_name: str) -> set:
    try:
        rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        return {r["name"] for r in rows}
    except Exception:
        return set()


def _mig_001_hospital_profile(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS hospital_profile (
            profile_id        INTEGER PRIMARY KEY CHECK(profile_id = 1),
            hospital_name     TEXT NOT NULL,
            address           TEXT DEFAULT '',
            phone             TEXT DEFAULT '',
            registration_no   TEXT DEFAULT '',
            tagline           TEXT DEFAULT '',
            logo_data         TEXT DEFAULT '',
            is_setup_complete INTEGER NOT NULL DEFAULT 0,
            created_at        TEXT NOT NULL,
            updated_at        TEXT NOT NULL
        )
    """)
    dept_cols = _table_columns(conn, "departments")
    if dept_cols:
        if "type" not in dept_cols:
            conn.execute("ALTER TABLE departments ADD COLUMN type TEXT NOT NULL DEFAULT 'Clinical'")
        if "head_of_dept" not in dept_cols:
            conn.execute("ALTER TABLE departments ADD COLUMN head_of_dept TEXT NOT NULL DEFAULT ''")
        if "active" not in dept_cols:
            conn.execute("ALTER TABLE departments ADD COLUMN active INTEGER NOT NULL DEFAULT 1")


def _mig_002_service_tariffs(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS service_tariffs (
            tariff_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            service_code  TEXT NOT NULL UNIQUE,
            service_name  TEXT NOT NULL,
            category      TEXT NOT NULL CHECK(category IN ('Consultation','Procedure','Lab','Imaging','Bed','Package','Other')),
            department_id INTEGER,
            amount        REAL NOT NULL CHECK(amount >= 0),
            is_active     INTEGER NOT NULL DEFAULT 1,
            created_at    TEXT NOT NULL,
            updated_at    TEXT NOT NULL,
            FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE SET NULL
        )
    """)


def _mig_003_room_types_master(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS room_types (
            type_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            type_name    TEXT NOT NULL UNIQUE,
            default_rate REAL NOT NULL DEFAULT 1500.0 CHECK(default_rate >= 0),
            description  TEXT DEFAULT '',
            is_active    INTEGER NOT NULL DEFAULT 1,
            created_at   TEXT NOT NULL
        )
    """)


def _mig_004_lab_test_catalog(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS lab_test_catalog (
            catalog_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            test_code   TEXT NOT NULL UNIQUE,
            test_name   TEXT NOT NULL UNIQUE,
            category    TEXT NOT NULL,
            unit        TEXT NOT NULL,
            ref_min     REAL NOT NULL DEFAULT 0.0,
            ref_max     REAL NOT NULL DEFAULT 0.0,
            price       REAL NOT NULL DEFAULT 300.0 CHECK(price >= 0),
            is_active   INTEGER NOT NULL DEFAULT 1,
            created_at  TEXT NOT NULL
        )
    """)


def _mig_005_opd_desks(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS opd_desks (
            desk_id             INTEGER PRIMARY KEY AUTOINCREMENT,
            desk_code           TEXT NOT NULL UNIQUE,
            desk_name           TEXT NOT NULL UNIQUE,
            location            TEXT DEFAULT 'Ground Floor - OPD',
            is_general_fallback INTEGER NOT NULL DEFAULT 0,
            is_active           INTEGER NOT NULL DEFAULT 1,
            created_at          TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS opd_desk_departments (
            desk_id       INTEGER NOT NULL,
            department_id INTEGER NOT NULL,
            PRIMARY KEY (desk_id, department_id),
            FOREIGN KEY (desk_id) REFERENCES opd_desks(desk_id) ON DELETE CASCADE,
            FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE CASCADE
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS opd_desk_users (
            desk_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            PRIMARY KEY (desk_id, user_id),
            FOREIGN KEY (desk_id) REFERENCES opd_desks(desk_id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        )
    """)


def _mig_006_backup_settings_and_active_flags(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS backup_settings (
            setting_id          INTEGER PRIMARY KEY CHECK(setting_id = 1),
            auto_enabled        INTEGER NOT NULL DEFAULT 1,
            interval_minutes    INTEGER NOT NULL DEFAULT 360 CHECK(interval_minutes >= 5),
            retention_count     INTEGER NOT NULL DEFAULT 15 CHECK(retention_count >= 1),
            last_auto_backup_at TEXT DEFAULT '',
            updated_at          TEXT NOT NULL
        )
    """)
    for tbl in ("users", "doctors", "rooms"):
        cols = _table_columns(conn, tbl)
        if cols and "is_active" not in cols:
            conn.execute(f"ALTER TABLE {tbl} ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1")


def _mig_007_audit_hash_chain_and_triggers(conn):
    import hashlib
    cols = _table_columns(conn, "audit_log")
    if cols:
        if "prev_hash" not in cols:
            conn.execute("ALTER TABLE audit_log ADD COLUMN prev_hash TEXT DEFAULT ''")
        if "row_hash" not in cols:
            conn.execute("ALTER TABLE audit_log ADD COLUMN row_hash TEXT DEFAULT ''")

    # Drop temporarily if re-running before backfill, backfill empty hashes cleanly
    conn.execute("DROP TRIGGER IF EXISTS trg_audit_no_update")
    conn.execute("DROP TRIGGER IF EXISTS trg_audit_no_delete")

    rows = conn.execute(
        "SELECT log_id, table_name, record_id, action, details, performed_by, timestamp, prev_hash, row_hash "
        "FROM audit_log ORDER BY log_id ASC"
    ).fetchall()
    prev_h = "GENESIS"
    for r in rows:
        if r["row_hash"]:
            prev_h = r["row_hash"]
            continue
        payload = f"{prev_h}|{r['table_name']}|{r['record_id'] or ''}|{r['action']}|{r['details'] or ''}|{r['performed_by']}|{r['timestamp']}"
        r_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        conn.execute("UPDATE audit_log SET prev_hash = ?, row_hash = ? WHERE log_id = ?", (prev_h, r_hash, r["log_id"]))
        prev_h = r_hash

    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_audit_no_update
        BEFORE UPDATE ON audit_log
        BEGIN
            SELECT RAISE(ABORT, 'audit_log is append-only and cannot be modified');
        END
    """)
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete
        BEFORE DELETE ON audit_log
        BEGIN
            SELECT RAISE(ABORT, 'audit_log is append-only and cannot be deleted');
        END
    """)


def _mig_008_sod_breakglass_support_incharge(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pending_approvals (
            approval_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            action_type     TEXT NOT NULL,
            target_table    TEXT NOT NULL,
            target_id       INTEGER,
            payload_json    TEXT NOT NULL DEFAULT '{}',
            requested_by    TEXT NOT NULL,
            requester_role  TEXT NOT NULL,
            approved_by     TEXT,
            approver_role   TEXT,
            status          TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Approved','Rejected')),
            decision_reason TEXT DEFAULT '',
            created_at      TEXT NOT NULL,
            decided_at      TEXT DEFAULT ''
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS break_glass_logs (
            bg_id            INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id          INTEGER,
            username         TEXT NOT NULL,
            role             TEXT NOT NULL,
            patient_id       INTEGER,
            reason           TEXT NOT NULL,
            duration_minutes INTEGER NOT NULL DEFAULT 30 CHECK(duration_minutes BETWEEN 5 AND 240),
            expires_at       TEXT NOT NULL,
            review_status    TEXT NOT NULL DEFAULT 'Pending Review' CHECK(review_status IN ('Pending Review','Reviewed','Flagged')),
            reviewed_by      TEXT DEFAULT '',
            review_notes     TEXT DEFAULT '',
            reviewed_at      TEXT DEFAULT '',
            created_at       TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS vendor_support_sessions (
            session_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            granted_by      TEXT NOT NULL,
            vendor_username TEXT NOT NULL DEFAULT 'vendor_support',
            reason          TEXT NOT NULL,
            expires_at      TEXT NOT NULL,
            revoked         INTEGER NOT NULL DEFAULT 0,
            created_at      TEXT NOT NULL
        )
    """)
    for tbl in ("user_departments", "user_wards"):
        cols = _table_columns(conn, tbl)
        if cols and "is_incharge" not in cols:
            conn.execute(f"ALTER TABLE {tbl} ADD COLUMN is_incharge INTEGER NOT NULL DEFAULT 0")


def _mig_009_specialty_encounters(conn):
    cols = _table_columns(conn, "encounters")
    if cols:
        if "specialty" not in cols:
            conn.execute("ALTER TABLE encounters ADD COLUMN specialty TEXT NOT NULL DEFAULT 'General SOAP'")
        if "specialty_data" not in cols:
            conn.execute("ALTER TABLE encounters ADD COLUMN specialty_data TEXT NOT NULL DEFAULT '{}'")


def _mig_010_phase5_real_hospital_features(conn):
    bill_cols = _table_columns(conn, "bills")
    if bill_cols:
        if "invoice_no" not in bill_cols:
            conn.execute("ALTER TABLE bills ADD COLUMN invoice_no TEXT DEFAULT ''")
        if "discount_amount" not in bill_cols:
            conn.execute("ALTER TABLE bills ADD COLUMN discount_amount REAL NOT NULL DEFAULT 0.0")
        if "discount_reason" not in bill_cols:
            conn.execute("ALTER TABLE bills ADD COLUMN discount_reason TEXT DEFAULT ''")
        if "refund_reason" not in bill_cols:
            conn.execute("ALTER TABLE bills ADD COLUMN refund_reason TEXT DEFAULT ''")
        if "tariff_items_json" not in bill_cols:
            conn.execute("ALTER TABLE bills ADD COLUMN tariff_items_json TEXT DEFAULT '[]'")
        if "package_id" not in bill_cols:
            conn.execute("ALTER TABLE bills ADD COLUMN package_id INTEGER")
        # Backfill sequential invoice_no on existing rows
        rows = conn.execute("SELECT bill_id, created_at FROM bills WHERE COALESCE(invoice_no, '') = '' ORDER BY bill_id ASC").fetchall()
        for r in rows:
            yr = (r["created_at"] or "2026")[:4]
            if not yr.isdigit():
                yr = "2026"
            conn.execute("UPDATE bills SET invoice_no = ? WHERE bill_id = ?", (f"INV-{yr}-{r['bill_id']:05d}", r["bill_id"]))
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_bills_invoice_no ON bills(invoice_no) WHERE invoice_no != ''")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS cashier_day_end (
            closing_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            closing_date    TEXT NOT NULL,
            closed_by       TEXT NOT NULL,
            total_cash      REAL NOT NULL DEFAULT 0.0,
            total_card      REAL NOT NULL DEFAULT 0.0,
            total_upi       REAL NOT NULL DEFAULT 0.0,
            total_insurance REAL NOT NULL DEFAULT 0.0,
            total_collected REAL NOT NULL DEFAULT 0.0,
            bill_count      INTEGER NOT NULL DEFAULT 0,
            notes           TEXT DEFAULT '',
            closed_at       TEXT NOT NULL
        )
    """)

    lab_cols = _table_columns(conn, "lab_tests")
    if lab_cols and "sample_barcode" not in lab_cols:
        conn.execute("ALTER TABLE lab_tests ADD COLUMN sample_barcode TEXT DEFAULT ''")
        lrows = conn.execute("SELECT test_id, created_at FROM lab_tests WHERE COALESCE(sample_barcode, '') = ''").fetchall()
        for lr in lrows:
            yr = (lr["created_at"] or "2026")[:4]
            if not yr.isdigit():
                yr = "2026"
            conn.execute("UPDATE lab_tests SET sample_barcode = ? WHERE test_id = ?", (f"LAB-{yr}-{lr['test_id']:05d}", lr["test_id"]))

    adm_cols = _table_columns(conn, "admissions")
    if adm_cols:
        if "is_mlc" not in adm_cols:
            conn.execute("ALTER TABLE admissions ADD COLUMN is_mlc INTEGER NOT NULL DEFAULT 0")
        if "mlc_number" not in adm_cols:
            conn.execute("ALTER TABLE admissions ADD COLUMN mlc_number TEXT DEFAULT ''")
        if "police_station" not in adm_cols:
            conn.execute("ALTER TABLE admissions ADD COLUMN police_station TEXT DEFAULT ''")
        if "mlc_notes" not in adm_cols:
            conn.execute("ALTER TABLE admissions ADD COLUMN mlc_notes TEXT DEFAULT ''")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS patient_consents (
            consent_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id    INTEGER NOT NULL,
            template_name TEXT NOT NULL,
            version       TEXT NOT NULL DEFAULT 'v1.0',
            signed_by     TEXT NOT NULL,
            witness_name  TEXT DEFAULT '',
            notes         TEXT DEFAULT '',
            status        TEXT NOT NULL DEFAULT 'Signed' CHECK(status IN ('Signed','Revoked')),
            signed_at     TEXT NOT NULL,
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS medical_certificates (
            cert_id           INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id        INTEGER NOT NULL,
            doctor_id         INTEGER,
            cert_type         TEXT NOT NULL CHECK(cert_type IN ('Medical','Fitness','Sick Leave','Referral Letter')),
            start_date        TEXT DEFAULT '',
            end_date          TEXT DEFAULT '',
            diagnosis_summary TEXT NOT NULL DEFAULT '',
            remarks           TEXT DEFAULT '',
            issued_by         TEXT NOT NULL,
            issued_at         TEXT NOT NULL,
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS payroll_runs (
            payroll_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            staff_id      INTEGER NOT NULL,
            pay_period    TEXT NOT NULL,
            shifts_worked INTEGER NOT NULL DEFAULT 0,
            leave_days    INTEGER NOT NULL DEFAULT 0,
            base_pay      REAL NOT NULL DEFAULT 0.0,
            deductions    REAL NOT NULL DEFAULT 0.0,
            net_pay       REAL NOT NULL DEFAULT 0.0,
            status        TEXT NOT NULL DEFAULT 'Generated' CHECK(status IN ('Generated','Approved','Paid')),
            generated_by  TEXT NOT NULL,
            generated_at  TEXT NOT NULL,
            FOREIGN KEY (staff_id) REFERENCES staff(staff_id) ON DELETE CASCADE
        )
    """)


def _mig_011_safety_and_data_quality_net(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS safety_alerts (
            alert_id            INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_type          TEXT NOT NULL CHECK(alert_type IN ('NEWS2','CRITICAL_LAB','CRITICAL_RADIOLOGY','RX_OVERRIDE')),
            patient_id          INTEGER NOT NULL,
            source_table        TEXT NOT NULL DEFAULT '',
            source_id           INTEGER,
            severity            TEXT NOT NULL DEFAULT 'Warning' CHECK(severity IN ('Warning','High','Critical')),
            score               REAL,
            summary             TEXT NOT NULL,
            target_role         TEXT NOT NULL DEFAULT 'Doctor',
            sla_minutes         INTEGER NOT NULL DEFAULT 15,
            created_at          TEXT NOT NULL,
            due_at              TEXT NOT NULL,
            acknowledged_by     TEXT DEFAULT '',
            acknowledged_at     TEXT DEFAULT '',
            time_to_ack_minutes REAL,
            escalated           INTEGER NOT NULL DEFAULT 0,
            escalated_at        TEXT DEFAULT '',
            status              TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active','Escalated','Acknowledged')),
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
        )
    """)

    rx_cols = _table_columns(conn, "prescriptions")
    if rx_cols:
        if "safety_alerts_json" not in rx_cols:
            conn.execute("ALTER TABLE prescriptions ADD COLUMN safety_alerts_json TEXT DEFAULT '[]'")
        if "override_reason" not in rx_cols:
            conn.execute("ALTER TABLE prescriptions ADD COLUMN override_reason TEXT DEFAULT ''")
        if "overridden_by" not in rx_cols:
            conn.execute("ALTER TABLE prescriptions ADD COLUMN overridden_by TEXT DEFAULT ''")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS patient_merge_history (
            merge_id               INTEGER PRIMARY KEY AUTOINCREMENT,
            primary_patient_id     INTEGER NOT NULL,
            merged_patient_id      INTEGER NOT NULL,
            merged_snapshot_json   TEXT NOT NULL,
            reassigned_ids_json    TEXT NOT NULL DEFAULT '{}',
            merged_by              TEXT NOT NULL,
            merged_at              TEXT NOT NULL,
            undo_expires_at        TEXT NOT NULL,
            undone_by              TEXT DEFAULT '',
            undone_at              TEXT DEFAULT '',
            status                 TEXT NOT NULL DEFAULT 'Merged' CHECK(status IN ('Merged','Undone'))
        )
    """)

    fb_cols = _table_columns(conn, "patient_feedback")
    if fb_cols and "auto_capa_id" not in fb_cols:
        conn.execute("ALTER TABLE patient_feedback ADD COLUMN auto_capa_id INTEGER")


def _mig_012_dedup_doctors_and_masters(conn):
    def _has_table(tname):
        return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tname,)).fetchone())

    # 1. Deduplicate doctors (same full_name + department), keep oldest doctor_id
    dup_groups = conn.execute(
        """
        SELECT MIN(doctor_id) as keep_id, LOWER(TRIM(full_name)) as kname, LOWER(TRIM(department)) as kdept
        FROM doctors
        GROUP BY LOWER(TRIM(full_name)), LOWER(TRIM(department))
        HAVING COUNT(*) > 1
        """
    ).fetchall()
    for g in dup_groups:
        keep_id = g["keep_id"]
        dups = [
            r["doctor_id"]
            for r in conn.execute(
                "SELECT doctor_id FROM doctors WHERE LOWER(TRIM(full_name)) = ? AND LOWER(TRIM(department)) = ? AND doctor_id != ?",
                (g["kname"], g["kdept"], keep_id),
            ).fetchall()
        ]
        if dups:
            ph = ",".join("?" for _ in dups)
            for tbl, col in (
                ("appointments", "doctor_id"), ("prescriptions", "doctor_id"),
                ("doctor_schedule", "doctor_id"), ("doctor_profiles", "doctor_id"),
                ("encounters", "doctor_id"), ("clinical_orders", "doctor_id"),
                ("lab_tests", "doctor_id"), ("radiology_orders", "doctor_id"),
                ("radiology_orders", "radiologist_id"), ("ot_schedule", "surgeon_id"),
            ):
                if _has_table(tbl) and col in _table_columns(conn, tbl):
                    conn.execute(f"UPDATE OR IGNORE {tbl} SET {col} = ? WHERE {col} IN ({ph})", (keep_id, *dups))
            conn.execute(f"DELETE FROM doctors WHERE doctor_id IN ({ph})", tuple(dups))

    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_doctors_name_dept_unique ON doctors(LOWER(TRIM(full_name)), LOWER(TRIM(department)))")

    # 2. Deduplicate departments, staff, formulary, users
    for tbl, pk, key_expr, idx_name in (
        ("departments", "department_id", "LOWER(TRIM(name))", "idx_departments_name_unique"),
        ("staff", "staff_id", "LOWER(TRIM(full_name)) || '|' || LOWER(TRIM(role))", "idx_staff_name_role_unique"),
        ("formulary", "formulary_id", "LOWER(TRIM(name)) || '|' || LOWER(TRIM(COALESCE(strength,'')))", "idx_formulary_name_str_unique"),
        ("users", "user_id", "LOWER(TRIM(username))", "idx_users_username_unique"),
    ):
        if _has_table(tbl):
            conn.execute(
                f"DELETE FROM {tbl} WHERE {pk} NOT IN (SELECT MIN({pk}) FROM {tbl} GROUP BY {key_expr})"
            )
    if _has_table("departments"):
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_departments_name_unique ON departments(LOWER(TRIM(name)))")
    if _has_table("staff"):
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_staff_name_role_unique ON staff(LOWER(TRIM(full_name)), LOWER(TRIM(role)))")
    if _has_table("formulary"):
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_formulary_name_str_unique ON formulary(LOWER(TRIM(name)), LOWER(TRIM(COALESCE(strength,''))))")
    if _has_table("users"):
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_unique ON users(LOWER(TRIM(username)))")


def _mig_013_patient_soft_delete_and_nurse_assignments(conn):
    p_cols = _table_columns(conn, "patients")
    if p_cols:
        if "is_active" not in p_cols:
            conn.execute("ALTER TABLE patients ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1")
        if "deactivated_at" not in p_cols:
            conn.execute("ALTER TABLE patients ADD COLUMN deactivated_at TEXT DEFAULT ''")
        if "deactivated_by" not in p_cols:
            conn.execute("ALTER TABLE patients ADD COLUMN deactivated_by TEXT DEFAULT ''")
        if "deactivate_reason" not in p_cols:
            conn.execute("ALTER TABLE patients ADD COLUMN deactivate_reason TEXT DEFAULT ''")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS nurse_assignments (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            nurse_user_id   INTEGER NOT NULL,
            department_id   INTEGER NOT NULL,
            doctor_id       INTEGER,
            shift           TEXT NOT NULL CHECK(shift IN ('Morning','Evening','Night')),
            start_date      TEXT NOT NULL,
            end_date        TEXT,
            is_active       INTEGER NOT NULL DEFAULT 1,
            created_by      TEXT NOT NULL DEFAULT 'system',
            created_at      TEXT NOT NULL,
            FOREIGN KEY (nurse_user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE CASCADE,
            FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE SET NULL
        )
    """)
    na_cols = _table_columns(conn, "nurse_assignments")
    canonical_na = {"id", "nurse_user_id", "department_id", "doctor_id", "shift", "start_date", "end_date", "is_active", "created_by", "created_at"}
    if na_cols and not canonical_na.issubset(na_cols):
        conn.execute("DROP TABLE IF EXISTS nurse_assignments_new")
        conn.execute("""
            CREATE TABLE nurse_assignments_new (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                nurse_user_id   INTEGER NOT NULL,
                department_id   INTEGER NOT NULL,
                doctor_id       INTEGER,
                shift           TEXT NOT NULL CHECK(shift IN ('Morning','Evening','Night')),
                start_date      TEXT NOT NULL,
                end_date        TEXT,
                is_active       INTEGER NOT NULL DEFAULT 1,
                created_by      TEXT NOT NULL DEFAULT 'system',
                created_at      TEXT NOT NULL,
                FOREIGN KEY (nurse_user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE CASCADE,
                FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE SET NULL
            )
        """)
        id_expr = "id" if "id" in na_cols else ("assignment_id" if "assignment_id" in na_cols else "rowid")
        dept_expr = "COALESCE(department_id, 1)" if "department_id" in na_cols else "COALESCE((SELECT department_id FROM departments LIMIT 1), 1)"
        doc_expr = "doctor_id" if "doctor_id" in na_cols else "NULL"
        shift_expr = "CASE WHEN shift = 'Day' THEN 'Morning' WHEN shift IN ('Morning','Evening','Night') THEN shift ELSE 'Morning' END" if "shift" in na_cols else "'Morning'"
        start_expr = "COALESCE(start_date, date('now'))" if "start_date" in na_cols else ("COALESCE(effective_from, date('now'))" if "effective_from" in na_cols else "date('now')")
        end_expr = "end_date" if "end_date" in na_cols else ("effective_to" if "effective_to" in na_cols else "NULL")
        active_expr = "COALESCE(is_active, 1)" if "is_active" in na_cols else "1"
        cby_expr = "COALESCE(created_by, 'system')" if "created_by" in na_cols else ("COALESCE(CAST(assigned_by AS TEXT), 'system')" if "assigned_by" in na_cols else "'system'")
        cat_expr = "COALESCE(created_at, datetime('now'))" if "created_at" in na_cols else "datetime('now')"
        conn.execute(f"""
            INSERT INTO nurse_assignments_new (id, nurse_user_id, department_id, doctor_id, shift, start_date, end_date, is_active, created_by, created_at)
            SELECT {id_expr}, nurse_user_id, {dept_expr}, {doc_expr}, {shift_expr}, {start_expr}, {end_expr}, {active_expr}, {cby_expr}, {cat_expr}
            FROM nurse_assignments
        """)
        conn.execute("DROP TABLE nurse_assignments")
        conn.execute("ALTER TABLE nurse_assignments_new RENAME TO nurse_assignments")

    b_cols = _table_columns(conn, "bills")
    if b_cols:
        if "appointment_id" not in b_cols:
            conn.execute("ALTER TABLE bills ADD COLUMN appointment_id INTEGER")
        if "idempotency_key" not in b_cols:
            conn.execute("ALTER TABLE bills ADD COLUMN idempotency_key TEXT DEFAULT ''")
        if "collection_source" not in b_cols:
            conn.execute("ALTER TABLE bills ADD COLUMN collection_source TEXT DEFAULT 'billing'")


def _mig_014_normalized_entities(conn):
    """
    Additive-only normalized entities (payments, bill_items, encounter_diagnoses, follow_ups)
    with idempotent backfill from existing bills and encounters.
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            payment_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id         INTEGER NOT NULL,
            amount          REAL NOT NULL DEFAULT 0,
            method          TEXT NOT NULL DEFAULT 'Cash',
            reference       TEXT DEFAULT '',
            status          TEXT NOT NULL DEFAULT 'Paid' CHECK(status IN ('Paid', 'Partial', 'Refunded')),
            paid_at         TEXT NOT NULL,
            received_by     TEXT DEFAULT 'system',
            idempotency_key TEXT DEFAULT NULL,
            created_at      TEXT NOT NULL,
            FOREIGN KEY (bill_id) REFERENCES bills(bill_id) ON DELETE CASCADE
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_payments_bill ON payments(bill_id)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS bill_items (
            item_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id     INTEGER NOT NULL,
            service_id  INTEGER DEFAULT NULL,
            item_type   TEXT NOT NULL DEFAULT 'Other' CHECK(item_type IN ('Consultation','Room','Medicine','Lab','Radiology','Procedure','Other')),
            description TEXT NOT NULL,
            quantity    REAL NOT NULL DEFAULT 1,
            unit_price  REAL NOT NULL DEFAULT 0,
            amount      REAL NOT NULL DEFAULT 0,
            FOREIGN KEY (bill_id) REFERENCES bills(bill_id) ON DELETE CASCADE,
            FOREIGN KEY (service_id) REFERENCES service_tariffs(tariff_id) ON DELETE SET NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_bill_items_bill ON bill_items(bill_id)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS encounter_diagnoses (
            diagnosis_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            encounter_id   INTEGER NOT NULL,
            diagnosis_text TEXT NOT NULL,
            icd10_code     TEXT DEFAULT NULL,
            is_primary     INTEGER NOT NULL DEFAULT 1,
            created_by     TEXT DEFAULT 'doctor',
            created_at     TEXT NOT NULL,
            FOREIGN KEY (encounter_id) REFERENCES encounters(encounter_id) ON DELETE CASCADE
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_enc_diag_enc ON encounter_diagnoses(encounter_id)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS follow_ups (
            follow_up_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            encounter_id   INTEGER NOT NULL,
            patient_id     INTEGER NOT NULL,
            doctor_id      INTEGER NOT NULL,
            due_date       TEXT NOT NULL,
            reason         TEXT DEFAULT '',
            status         TEXT NOT NULL DEFAULT 'Planned' CHECK(status IN ('Planned','Booked','Completed','Missed','Cancelled')),
            appointment_id INTEGER DEFAULT NULL,
            created_at     TEXT NOT NULL,
            FOREIGN KEY (encounter_id) REFERENCES encounters(encounter_id) ON DELETE CASCADE,
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
            FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE,
            FOREIGN KEY (appointment_id) REFERENCES appointments(appointment_id) ON DELETE SET NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_follow_ups_due ON follow_ups(due_date, status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_follow_ups_doc ON follow_ups(doctor_id, status)")

    now_ts = _now()
    b_cols = _table_columns(conn, "bills")
    if b_cols:
        has_inv = "invoice_no" in b_cols
        has_titems = "tariff_items_json" in b_cols
        bills_rows = conn.execute("SELECT * FROM bills").fetchall()
        for b in bills_rows:
            bid = b["bill_id"]
            p_status = b["payment_status"] or "Pending"
            total_amt = float(b["total_amount"] or 0.0)
            created_ts = b["created_at"] or now_ts
            method = (b["payment_method"] or "Cash").strip() or "Cash"
            ref = (b["invoice_no"] if has_inv else "") or f"BILL-{bid}"

            # Backfill payments for Paid / Refunded bills
            if p_status in ("Paid", "Refunded"):
                has_pay = conn.execute("SELECT 1 FROM payments WHERE bill_id = ?", (bid,)).fetchone()
                if not has_pay:
                    pay_st = "Refunded" if p_status == "Refunded" else "Paid"
                    conn.execute(
                        "INSERT INTO payments (bill_id, amount, method, reference, status, paid_at, received_by, created_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (bid, total_amt, method, ref, pay_st, created_ts, "migration_014", created_ts),
                    )

            # Backfill bill_items
            has_bi = conn.execute("SELECT 1 FROM bill_items WHERE bill_id = ?", (bid,)).fetchone()
            if not has_bi:
                running = 0.0
                for col, itype, desc in (
                    ("room_charges", "Room", "Room & Bed Charges"),
                    ("consultation_charges", "Consultation", "Consultation Charges"),
                    ("medicine_charges", "Medicine", "Medicine Charges"),
                ):
                    val = float(b[col] or 0.0) if col in b.keys() else 0.0
                    if val > 0:
                        conn.execute(
                            "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) "
                            "VALUES (?, NULL, ?, ?, 1, ?, ?)",
                            (bid, itype, desc, val, val),
                        )
                        running += val
                if has_titems and b["tariff_items_json"]:
                    try:
                        t_items = json.loads(b["tariff_items_json"])
                        if isinstance(t_items, list):
                            valid_types = {"Consultation", "Room", "Medicine", "Lab", "Radiology", "Procedure", "Other"}
                            for ti in t_items:
                                if not isinstance(ti, dict):
                                    continue
                                qty = float(ti.get("quantity") or ti.get("qty") or 1)
                                price = float(ti.get("unit_price") or ti.get("price") or ti.get("amount") or 0)
                                amt = float(ti.get("amount") or ti.get("total") or round(qty * price, 2))
                                raw_t = str(ti.get("item_type") or ti.get("category") or "Procedure").strip()
                                itype = raw_t if raw_t in valid_types else "Procedure"
                                desc = str(ti.get("description") or ti.get("service_name") or ti.get("name") or "Service Charge")
                                sid = ti.get("service_id") or ti.get("tariff_id")
                                conn.execute(
                                    "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) "
                                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                                    (bid, sid, itype, desc, qty, price, amt),
                                )
                                running += amt
                    except Exception:
                        pass
                delta = round(total_amt - running, 2)
                if abs(delta) > 0.01 or (total_amt > 0 and running == 0):
                    adj_desc = "Additional / Discount Adjustment" if running > 0 else "Hospital Service Charges"
                    conn.execute(
                        "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) "
                        "VALUES (?, NULL, 'Other', ?, 1, ?, ?)",
                        (bid, adj_desc, delta, delta),
                    )

    # Backfill encounter_diagnoses and follow_ups from encounters
    if _table_columns(conn, "encounters"):
        enc_rows = conn.execute("SELECT * FROM encounters").fetchall()
        for e in enc_rows:
            eid = e["encounter_id"]
            diag = (e["diagnosis"] or "").strip()
            created_ts = e["created_at"] or now_ts
            if diag:
                has_ed = conn.execute("SELECT 1 FROM encounter_diagnoses WHERE encounter_id = ?", (eid,)).fetchone()
                if not has_ed:
                    conn.execute(
                        "INSERT INTO encounter_diagnoses (encounter_id, diagnosis_text, icd10_code, is_primary, created_by, created_at) "
                        "VALUES (?, ?, NULL, 1, 'migration_014', ?)",
                        (eid, diag, created_ts),
                    )
            fdate = (e["follow_up_date"] or "").strip()
            if fdate:
                has_fu = conn.execute("SELECT 1 FROM follow_ups WHERE encounter_id = ?", (eid,)).fetchone()
                if not has_fu:
                    reason = (e["plan"] or diag or "Scheduled follow-up").strip()
                    conn.execute(
                        "INSERT INTO follow_ups (encounter_id, patient_id, doctor_id, due_date, reason, status, appointment_id, created_at) "
                        "VALUES (?, ?, ?, ?, ?, 'Planned', NULL, ?)",
                        (eid, e["patient_id"], e["doctor_id"], fdate, reason, created_ts),
                    )


def _mig_015_phase2_workflow_states(conn):
    """
    Rebuilds lab_tests idempotently if its status CHECK constraint does not yet include 'Accepted'.
    """
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='lab_tests'").fetchone()
    if row and row["sql"] and "'Accepted'" not in row["sql"]:
        cols_info = conn.execute("PRAGMA table_info(lab_tests)").fetchall()
        col_names = [c["name"] for c in cols_info]
        col_list = ", ".join(col_names)
        extra_defs = []
        for c in cols_info:
            cname = c["name"]
            if cname in ("test_id", "patient_id", "doctor_id", "test_name", "category", "result_value",
                         "unit", "ref_min", "ref_max", "status", "abnormal_flag", "notes",
                         "sample_collected_at", "verified_by", "verified_at", "bill_id", "created_at", "completed_at"):
                continue
            ctype = c["type"] or "TEXT"
            extra_defs.append(f"{cname} {ctype}")
        extra_sql = (",\n            " + ",\n            ".join(extra_defs)) if extra_defs else ""
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("DROP TABLE IF EXISTS lab_tests_new")
        conn.execute(f"""
            CREATE TABLE lab_tests_new (
                test_id        INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id     INTEGER NOT NULL,
                doctor_id      INTEGER NOT NULL,
                test_name      TEXT NOT NULL,
                category       TEXT NOT NULL,
                result_value   REAL,
                unit           TEXT NOT NULL,
                ref_min        REAL NOT NULL,
                ref_max        REAL NOT NULL,
                status         TEXT NOT NULL DEFAULT 'Ordered' CHECK(status IN ('Ordered', 'Billing Pending', 'Paid', 'Sample Pending', 'Collected', 'Accepted', 'Processing', 'Verified', 'Released', 'Completed', 'Cancelled', 'Pending')),
                abnormal_flag  INTEGER NOT NULL DEFAULT 0 CHECK(abnormal_flag IN (0, 1)),
                notes          TEXT,
                sample_collected_at TEXT,
                verified_by    TEXT,
                verified_at    TEXT,
                bill_id        INTEGER,
                created_at     TEXT NOT NULL,
                completed_at   TEXT{extra_sql},
                FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
                FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE
            )
        """)
        conn.execute(f"INSERT INTO lab_tests_new ({col_list}) SELECT {col_list} FROM lab_tests")
        conn.execute("DROP TABLE lab_tests")
        conn.execute("ALTER TABLE lab_tests_new RENAME TO lab_tests")
        conn.execute("PRAGMA foreign_keys = ON")


def _mig_016_bed_turnaround_timestamps(conn):
    """
    Additive bed turnaround timestamps on rooms and admissions.
    """
    r_cols = _table_columns(conn, "rooms")
    if r_cols:
        if "last_vacated_at" not in r_cols:
            conn.execute("ALTER TABLE rooms ADD COLUMN last_vacated_at TEXT DEFAULT NULL")
        if "bed_ready_at" not in r_cols:
            conn.execute("ALTER TABLE rooms ADD COLUMN bed_ready_at TEXT DEFAULT NULL")
    a_cols = _table_columns(conn, "admissions")
    if a_cols:
        if "bed_cleaned_at" not in a_cols:
            conn.execute("ALTER TABLE admissions ADD COLUMN bed_cleaned_at TEXT DEFAULT NULL")
        if "bed_ready_at" not in a_cols:
            conn.execute("ALTER TABLE admissions ADD COLUMN bed_ready_at TEXT DEFAULT NULL")


def _mig_017_billing_extensions(conn):
    """
    Additive-only billing extensions:
    - patient_coverages (PM-JAY / Insurance / Corporate / Government Scheme)
    - discount_rules & bill_discounts
    - gst_rules & tax/coverage columns on hospital_profile, service_tariffs, bills, bill_items, bill_refunds
    """
    now_ts = _now()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS patient_coverages (
            coverage_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id        INTEGER NOT NULL,
            coverage_type     TEXT NOT NULL DEFAULT 'Private Insurance' CHECK(coverage_type IN ('Self','Private Insurance','PM-JAY (Ayushman Bharat)','Government Scheme','Corporate')),
            provider_name     TEXT NOT NULL DEFAULT '',
            card_or_policy_no TEXT NOT NULL DEFAULT '',
            member_id         TEXT DEFAULT '',
            holder_name       TEXT DEFAULT '',
            relation          TEXT DEFAULT 'Self',
            valid_from        TEXT DEFAULT '',
            valid_to          TEXT DEFAULT '',
            sum_insured       REAL DEFAULT NULL,
            co_pay_percent    REAL NOT NULL DEFAULT 0,
            status            TEXT NOT NULL DEFAULT 'Unverified' CHECK(status IN ('Unverified','Verified','Expired')),
            verified_by       TEXT DEFAULT NULL,
            verified_at       TEXT DEFAULT NULL,
            document_note     TEXT DEFAULT '',
            created_by        TEXT DEFAULT 'staff',
            created_at        TEXT NOT NULL,
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_coverages_patient ON patient_coverages(patient_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_coverages_card ON patient_coverages(card_or_policy_no)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS discount_rules (
            rule_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            role        TEXT NOT NULL UNIQUE,
            max_percent REAL NOT NULL DEFAULT 0,
            max_amount  REAL NOT NULL DEFAULT 0,
            active      INTEGER NOT NULL DEFAULT 1,
            updated_by  TEXT DEFAULT 'system',
            updated_at  TEXT NOT NULL
        )
    """)
    for r_name, m_pct, m_amt in (
        ("Cashier", 5.0, 500.0),
        ("Hospital Manager", 20.0, 0.0),
        ("Finance Admin", 100.0, 0.0),
    ):
        conn.execute(
            "INSERT OR IGNORE INTO discount_rules (role, max_percent, max_amount, active, updated_by, updated_at) VALUES (?, ?, ?, 1, 'migration_017', ?)",
            (r_name, m_pct, m_amt, now_ts),
        )

    conn.execute("""
        CREATE TABLE IF NOT EXISTS bill_discounts (
            discount_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id        INTEGER NOT NULL,
            item_id        INTEGER DEFAULT NULL,
            scope          TEXT NOT NULL DEFAULT 'bill' CHECK(scope IN ('bill','line')),
            discount_type  TEXT NOT NULL DEFAULT 'flat' CHECK(discount_type IN ('percent','flat')),
            discount_value REAL NOT NULL DEFAULT 0,
            discount_amount REAL NOT NULL DEFAULT 0,
            reason_code    TEXT NOT NULL DEFAULT 'Other' CHECK(reason_code IN ('Staff','Senior citizen','Charity/BPL','Package','Goodwill','Other')),
            reason_text    TEXT DEFAULT '',
            reference_text TEXT DEFAULT '',
            status         TEXT NOT NULL DEFAULT 'Applied' CHECK(status IN ('Applied','Pending','Rejected')),
            approval_id    INTEGER DEFAULT NULL,
            applied_by     TEXT DEFAULT 'cashier',
            approved_by    TEXT DEFAULT NULL,
            department     TEXT DEFAULT 'OPD',
            created_at     TEXT NOT NULL,
            FOREIGN KEY (bill_id) REFERENCES bills(bill_id) ON DELETE CASCADE
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_bill_discounts_bill ON bill_discounts(bill_id)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS gst_rules (
            rule_id        INTEGER PRIMARY KEY AUTOINCREMENT,
            applies_to     TEXT NOT NULL,
            condition_json TEXT NOT NULL DEFAULT '{}',
            rate           REAL NOT NULL DEFAULT 0,
            active         INTEGER NOT NULL DEFAULT 0,
            note           TEXT NOT NULL DEFAULT 'verify with a chartered accountant',
            updated_by     TEXT DEFAULT 'system',
            updated_at     TEXT NOT NULL
        )
    """)
    if conn.execute("SELECT COUNT(*) FROM gst_rules").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO gst_rules (applies_to, condition_json, rate, active, note, updated_by, updated_at) VALUES ('Bed', '{\"per_day_over\": 5000}', 5.0, 0, 'verify with a chartered accountant', 'migration_017', ?)",
            (now_ts,),
        )
        conn.execute(
            "INSERT INTO gst_rules (applies_to, condition_json, rate, active, note, updated_by, updated_at) VALUES ('Procedure', '{\"tax_category\": \"Taxable\"}', 18.0, 0, 'verify with a chartered accountant', 'migration_017', ?)",
            (now_ts,),
        )

    conn.execute("""
        CREATE TABLE IF NOT EXISTS bill_refunds (
            refund_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id        INTEGER NOT NULL,
            payment_id     INTEGER DEFAULT NULL,
            base_amount    REAL NOT NULL DEFAULT 0,
            cgst_amount    REAL NOT NULL DEFAULT 0,
            sgst_amount    REAL NOT NULL DEFAULT 0,
            igst_amount    REAL NOT NULL DEFAULT 0,
            tax_total      REAL NOT NULL DEFAULT 0,
            total_refund   REAL NOT NULL DEFAULT 0,
            credit_note_no TEXT NOT NULL DEFAULT '',
            reason         TEXT DEFAULT '',
            approved_by    TEXT DEFAULT 'system',
            created_at     TEXT NOT NULL,
            FOREIGN KEY (bill_id) REFERENCES bills(bill_id) ON DELETE CASCADE
        )
    """)

    hp_cols = _table_columns(conn, "hospital_profile")
    if hp_cols:
        for cname, cdef in (("gstin", "TEXT DEFAULT NULL"), ("pan", "TEXT DEFAULT NULL"), ("state_code", "TEXT DEFAULT NULL")):
            if cname not in hp_cols:
                conn.execute(f"ALTER TABLE hospital_profile ADD COLUMN {cname} {cdef}")

    st_cols = _table_columns(conn, "service_tariffs")
    if st_cols:
        for cname, cdef in (("hsn_sac_code", "TEXT DEFAULT ''"), ("gst_rate", "REAL NOT NULL DEFAULT 0"), ("tax_category", "TEXT NOT NULL DEFAULT 'Exempt'")):
            if cname not in st_cols:
                conn.execute(f"ALTER TABLE service_tariffs ADD COLUMN {cname} {cdef}")

    b_cols = _table_columns(conn, "bills")
    if b_cols:
        for cname, cdef in (
            ("payer_type", "TEXT DEFAULT 'Self'"),
            ("coverage_id", "INTEGER DEFAULT NULL"),
            ("insurer_share", "REAL NOT NULL DEFAULT 0"),
            ("patient_share", "REAL NOT NULL DEFAULT 0"),
            ("subtotal", "REAL NOT NULL DEFAULT 0"),
            ("discount_total", "REAL NOT NULL DEFAULT 0"),
            ("discount_reason_code", "TEXT DEFAULT ''"),
            ("discount_status", "TEXT DEFAULT 'None'"),
            ("taxable_amount", "REAL NOT NULL DEFAULT 0"),
            ("cgst_amount", "REAL NOT NULL DEFAULT 0"),
            ("sgst_amount", "REAL NOT NULL DEFAULT 0"),
            ("igst_amount", "REAL NOT NULL DEFAULT 0"),
            ("tax_total", "REAL NOT NULL DEFAULT 0"),
            ("rounded_total", "REAL NOT NULL DEFAULT 0"),
        ):
            if cname not in b_cols:
                conn.execute(f"ALTER TABLE bills ADD COLUMN {cname} {cdef}")
        conn.execute("""
            UPDATE bills
            SET payer_type = COALESCE(NULLIF(payer_type, ''), 'Self'),
                patient_share = CASE WHEN patient_share = 0 AND insurer_share = 0 THEN COALESCE(total_amount, 0) ELSE patient_share END,
                subtotal = CASE WHEN subtotal = 0 THEN COALESCE(total_amount, 0) + COALESCE(discount_amount, 0) ELSE subtotal END,
                discount_total = CASE WHEN discount_total = 0 THEN COALESCE(discount_amount, 0) ELSE discount_total END,
                rounded_total = CASE WHEN rounded_total = 0 THEN COALESCE(total_amount, 0) ELSE rounded_total END
        """)

    bi_cols = _table_columns(conn, "bill_items")
    if bi_cols:
        for cname, cdef in (
            ("hsn_sac_code", "TEXT DEFAULT ''"),
            ("gst_rate", "REAL NOT NULL DEFAULT 0"),
            ("tax_category", "TEXT NOT NULL DEFAULT 'Exempt'"),
            ("discount_amount", "REAL NOT NULL DEFAULT 0"),
            ("taxable_amount", "REAL NOT NULL DEFAULT 0"),
            ("cgst_amount", "REAL NOT NULL DEFAULT 0"),
            ("sgst_amount", "REAL NOT NULL DEFAULT 0"),
            ("igst_amount", "REAL NOT NULL DEFAULT 0"),
            ("tax_total", "REAL NOT NULL DEFAULT 0"),
            ("covered_by_scheme", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if cname not in bi_cols:
                conn.execute(f"ALTER TABLE bill_items ADD COLUMN {cname} {cdef}")


def _mig_018_admin_integrity_extensions(conn):
    """
    Migration 18 (additive):
    - quality_goals (seeded Q07 + core KPI goals)
    - hospital_licenses (seeded 10 synthetic statutory/accreditation licences)
    - biomedical_equipment extended columns + equipment_maintenance_log + facility_tickets.equipment_id
    - Partial unique index on admissions(room_id) WHERE status='Admitted'
    - room_status_history + admission_status_history + baseline backfills
    - Nullable created_by, updated_by, updated_at on core transactional tables
    """
    import json
    from datetime import date, timedelta
    now_ts = _now()
    today = date.today()

    # 1. quality_goals
    conn.execute("""
        CREATE TABLE IF NOT EXISTS quality_goals (
            goal_id         INTEGER PRIMARY KEY AUTOINCREMENT,
            code            TEXT NOT NULL UNIQUE,
            title           TEXT NOT NULL,
            objective       TEXT,
            kpi_key         TEXT NOT NULL,
            target_value    REAL NOT NULL,
            unit            TEXT NOT NULL DEFAULT '%',
            direction       TEXT NOT NULL DEFAULT 'LowerIsBetter' CHECK(direction IN ('HigherIsBetter','LowerIsBetter')),
            owner_role      TEXT NOT NULL,
            status          TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active','Achieved','At risk')),
            start_date      TEXT,
            review_date     TEXT,
            linked_features TEXT DEFAULT '[]',
            linked_fmea_ids TEXT DEFAULT '[]',
            linked_pdca_cycle TEXT,
            created_at      TEXT,
            updated_at      TEXT
        )
    """)

    q07_features = json.dumps([
        {"name": "Input Masking", "target_tab": "patients", "note": "Phone, UHID, and ABHA format validation at registration"},
        {"name": "Dropdown Lists", "target_tab": "patients", "note": "Standardized gender, blood group, and department selectors"},
        {"name": "Auto-Complete", "target_tab": "appointments", "note": "Patient search & slot engine lookup before new UHID creation"},
        {"name": "Confirmation Modals", "target_tab": "billing", "note": "Explicit confirmation and SoD review for billing, discounts, and refunds"},
        {"name": "Audit Logs", "target_tab": "audit", "note": "Tamper-evident hash-chained audit trail across clinical & admin actions"},
    ])
    seed_goals = [
        ("Q07", "Improve Data Accuracy", "Eliminate manual entry defects and maintain >= 95% Data Quality Index across registration and clinical records",
         "data_quality_index", 95.0, "%", "HigherIsBetter", "Quality Manager", "Active",
         today.isoformat(), (today + timedelta(days=90)).isoformat(), q07_features, '["FM-01","FM-05"]', "Cycle 1"),
        ("Q01", "Reduce OPD Waiting Time", "Keep check-in to doctor consultation waiting time within 30 minutes",
         "opd_waiting_time", 30.0, "minutes", "LowerIsBetter", "Hospital Manager", "Active",
         today.isoformat(), (today + timedelta(days=90)).isoformat(), "[]", '["FM-02"]', "Cycle 2"),
        ("Q02", "Improve Lab Turnaround Time", "Verify diagnostic lab reports within 240 minutes of sample collection",
         "lab_tat", 240.0, "minutes", "LowerIsBetter", "Lab Technician", "Active",
         today.isoformat(), (today + timedelta(days=90)).isoformat(), "[]", '["FM-06"]', "Cycle 2"),
        ("Q03", "Minimize Appointment No-Show Rate", "Keep missed confirmed appointments below 10%",
         "noshow_rate", 10.0, "%", "LowerIsBetter", "Receptionist", "Active",
         today.isoformat(), (today + timedelta(days=90)).isoformat(), "[]", '["FM-02"]', "Cycle 2"),
        ("Q04", "Zero Duplicate Patient Registrations", "Prevent duplicate UHID creation through mandatory pre-registration matching",
         "duplicate_patient_rate", 0.0, "%", "LowerIsBetter", "Receptionist", "Active",
         today.isoformat(), (today + timedelta(days=90)).isoformat(), "[]", '["FM-01"]', "Cycle 1"),
        ("Q05", "Minimize Overdue CAPA Rate", "Keep overdue open CAPA items below 10%",
         "capa_overdue_rate", 10.0, "%", "LowerIsBetter", "Quality Manager", "Active",
         today.isoformat(), (today + timedelta(days=90)).isoformat(), "[]", '["FM-35"]', "Cycle 3"),
    ]
    for g in seed_goals:
        conn.execute("""
            INSERT OR IGNORE INTO quality_goals
                (code, title, objective, kpi_key, target_value, unit, direction, owner_role, status,
                 start_date, review_date, linked_features, linked_fmea_ids, linked_pdca_cycle, created_at, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (*g, now_ts, now_ts))

    # 2. hospital_licenses
    conn.execute("""
        CREATE TABLE IF NOT EXISTS hospital_licenses (
            licence_id        INTEGER PRIMARY KEY AUTOINCREMENT,
            licence_type      TEXT NOT NULL,
            licence_no        TEXT NOT NULL,
            issuing_authority TEXT NOT NULL,
            issued_on         TEXT,
            valid_until       TEXT NOT NULL,
            reminder_days     INTEGER NOT NULL DEFAULT 60,
            note              TEXT,
            document_ref      TEXT,
            created_by        TEXT,
            updated_by        TEXT,
            created_at        TEXT,
            updated_at        TEXT
        )
    """)
    lic_count = conn.execute("SELECT COUNT(*) AS c FROM hospital_licenses").fetchone()["c"]
    if lic_count == 0:
        seed_licences = [
            ("Clinical Establishment Registration", "CEA-MH-2025-001", "State Health Authority", (today - timedelta(days=300)).isoformat(), (today + timedelta(days=400)).isoformat(), 60, "Synthetic demo registration"),
            ("NABH Accreditation", "NABH-H-2025-441", "NABH India", (today - timedelta(days=200)).isoformat(), (today + timedelta(days=530)).isoformat(), 60, "6th Edition Hospital Standards (synthetic)"),
            ("NABL (Lab) Accreditation", "NABL-MC-2025-118", "NABL Quality Council", (today - timedelta(days=320)).isoformat(), (today + timedelta(days=45)).isoformat(), 60, "Clinical pathology & biochemistry scope (synthetic)"),
            ("Radiology (AERB) Licence", "AERB-XRAY-2025-09", "Atomic Energy Regulatory Board", (today - timedelta(days=180)).isoformat(), (today + timedelta(days=365)).isoformat(), 60, "X-Ray & CT QA compliance (synthetic)"),
            ("Blood Bank Licence", "BB-FDA-2025-302", "State FDA & CDSCO", (today - timedelta(days=150)).isoformat(), (today + timedelta(days=220)).isoformat(), 60, "Whole blood & component storage (synthetic)"),
            ("PCPNDT Registration", "PCPNDT-2025-077", "District Appropriate Authority", (today - timedelta(days=280)).isoformat(), (today + timedelta(days=25)).isoformat(), 60, "Ultrasound imaging compliance (synthetic)"),
            ("Fire NOC", "FIRE-NOC-2025-812", "Municipal Fire Department", (today - timedelta(days=250)).isoformat(), (today + timedelta(days=115)).isoformat(), 60, "Annual fire safety clearance (synthetic)"),
            ("Biomedical Waste Authorisation", "BMW-PCB-2025-519", "State Pollution Control Board", (today - timedelta(days=100)).isoformat(), (today + timedelta(days=265)).isoformat(), 60, "CBWTF tie-up & segregation (synthetic)"),
            ("Pollution Control Consent", "CTE-CTO-2025-614", "State Pollution Control Board", (today - timedelta(days=90)).isoformat(), (today + timedelta(days=600)).isoformat(), 60, "Effluent & air consent (synthetic)"),
            ("Lift / Boiler Safety Certificate", "LIFT-PWD-2025-044", "PWD Electrical & Lift Inspector", (today - timedelta(days=330)).isoformat(), (today + timedelta(days=20)).isoformat(), 60, "Annual passenger & stretcher lift inspection (synthetic)"),
        ]
        for ltype, lno, auth, issued, valid_until, rem, note in seed_licences:
            conn.execute("""
                INSERT INTO hospital_licenses
                    (licence_type, licence_no, issuing_authority, issued_on, valid_until, reminder_days, note, created_by, updated_by, created_at, updated_at)
                VALUES (?,?,?,?,?,?,?,'system_seed','system_seed',?,?)
            """, (ltype, lno, auth, issued, valid_until, rem, note, now_ts, now_ts))

    # 3. biomedical_equipment extensions + equipment_maintenance_log + facility_tickets.equipment_id
    bio_cols = {r["name"] for r in conn.execute("PRAGMA table_info(biomedical_equipment)").fetchall()}
    if "asset_tag" not in bio_cols:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS biomedical_equipment_new (
                equip_id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                equipment_name            TEXT NOT NULL,
                model                     TEXT NOT NULL,
                serial_number             TEXT NOT NULL UNIQUE,
                department_id             INTEGER,
                location                  TEXT NOT NULL,
                status                    TEXT NOT NULL DEFAULT 'In service' CHECK(status IN (
                    'Operational','Under Maintenance','Calibrated','Breakdown','Decommissioned',
                    'In service','Under maintenance','Out of service','Condemned'
                )),
                last_service_date         TEXT,
                next_service_date         TEXT,
                calibration_due           TEXT,
                vendor_contact            TEXT,
                asset_tag                 TEXT,
                category                  TEXT NOT NULL DEFAULT 'Other' CHECK(category IN ('Imaging','Life support','Lab analyser','OT','Monitoring','Dialysis','Other')),
                make                      TEXT,
                serial_no                 TEXT,
                purchase_date             TEXT,
                purchase_cost             REAL DEFAULT 0,
                vendor                    TEXT,
                warranty_expiry           TEXT,
                amc_vendor                TEXT,
                amc_expiry                TEXT,
                calibration_interval_days INTEGER DEFAULT 365,
                last_calibrated_on        TEXT,
                next_calibration_due      TEXT,
                criticality               TEXT NOT NULL DEFAULT 'Medium' CHECK(criticality IN ('Low','Medium','High','Critical'))
            )
        """)
        conn.execute("""
            INSERT INTO biomedical_equipment_new
                (equip_id, equipment_name, model, serial_number, department_id, location, status,
                 last_service_date, next_service_date, calibration_due, vendor_contact,
                 asset_tag, category, serial_no, vendor, last_calibrated_on, next_calibration_due, criticality)
            SELECT equip_id, equipment_name, model, serial_number, department_id, location, status,
                   last_service_date, next_service_date, calibration_due, vendor_contact,
                   'AST-' || printf('%04d', equip_id), 'Other', serial_number, vendor_contact,
                   last_service_date, calibration_due, 'Medium'
            FROM biomedical_equipment
        """)
        conn.execute("DROP TABLE biomedical_equipment")
        conn.execute("ALTER TABLE biomedical_equipment_new RENAME TO biomedical_equipment")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_biomedical_asset_tag ON biomedical_equipment(asset_tag) WHERE asset_tag IS NOT NULL")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS equipment_maintenance_log (
            log_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            equipment_id INTEGER NOT NULL REFERENCES biomedical_equipment(equip_id),
            type         TEXT NOT NULL CHECK(type IN ('Preventive','Breakdown','Calibration','Inspection')),
            performed_on TEXT NOT NULL,
            performed_by TEXT NOT NULL,
            vendor       TEXT,
            cost         REAL DEFAULT 0,
            notes        TEXT,
            next_due     TEXT,
            created_at   TEXT
        )
    """)

    ft_cols = {r["name"] for r in conn.execute("PRAGMA table_info(facility_tickets)").fetchall()}
    if "equipment_id" not in ft_cols:
        conn.execute("ALTER TABLE facility_tickets ADD COLUMN equipment_id INTEGER REFERENCES biomedical_equipment(equip_id)")

    # 4. Integrity hardening: partial unique index + status history + audit columns
    dups = conn.execute("""
        SELECT room_id, MAX(admission_id) AS keep_id
        FROM admissions
        WHERE status = 'Admitted' AND room_id IS NOT NULL
        GROUP BY room_id
        HAVING COUNT(*) > 1
    """).fetchall()
    for d in dups:
        conn.execute(
            "UPDATE admissions SET status = 'Discharged', discharge_date = COALESCE(discharge_date, ?) WHERE room_id = ? AND status = 'Admitted' AND admission_id != ?",
            (today.isoformat(), d["room_id"], d["keep_id"]),
        )
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_admissions_one_active_per_room
        ON admissions(room_id) WHERE status = 'Admitted'
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS room_status_history (
            history_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id     INTEGER NOT NULL REFERENCES rooms(room_id),
            from_status TEXT,
            to_status   TEXT NOT NULL,
            reason      TEXT,
            changed_by  TEXT,
            changed_at  TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS admission_status_history (
            history_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            admission_id INTEGER NOT NULL REFERENCES admissions(admission_id),
            from_status  TEXT,
            to_status    TEXT NOT NULL,
            reason       TEXT,
            changed_by   TEXT,
            changed_at   TEXT NOT NULL
        )
    """)

    conn.execute("""
        INSERT INTO room_status_history (room_id, from_status, to_status, reason, changed_by, changed_at)
        SELECT r.room_id, NULL, r.status, 'Baseline migration backfill', 'system_migration', ?
        FROM rooms r
        WHERE NOT EXISTS (SELECT 1 FROM room_status_history h WHERE h.room_id = r.room_id)
    """, (now_ts,))
    conn.execute("""
        INSERT INTO admission_status_history (admission_id, from_status, to_status, reason, changed_by, changed_at)
        SELECT a.admission_id, NULL, a.status, 'Baseline migration backfill', 'system_migration', COALESCE(a.created_at, ?)
        FROM admissions a
        WHERE NOT EXISTS (SELECT 1 FROM admission_status_history h WHERE h.admission_id = a.admission_id)
    """, (now_ts,))

    for tbl in ("appointments", "encounters", "prescriptions", "bills", "lab_tests", "admissions", "rooms"):
        tcols = {r["name"] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
        for cname in ("created_by", "updated_by", "updated_at"):
            if cname not in tcols:
                conn.execute(f"ALTER TABLE {tbl} ADD COLUMN {cname} TEXT")


def _mig_019_equipment_lifecycle(conn):
    """
    Migration 19 (additive):
    - equipment_locations (seeded synthetic stores/OT/ICU/ward/workshop/vendor)
    - biomedical_equipment extended with current_location_id, commissioning_status, commissioned_on, commissioned_by, po_id, grn_id
      and status CHECK widened to include 'In store' and 'In use'
    - equipment_purchase_orders, equipment_po_items
    - equipment_receipts, equipment_receipt_items
    - equipment_movements + partial UNIQUE index idx_equip_one_open_issue
    """
    now_ts = _now()

    # 1. equipment_locations
    conn.execute("""
        CREATE TABLE IF NOT EXISTS equipment_locations (
            location_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL UNIQUE,
            location_type TEXT NOT NULL CHECK(location_type IN (
                'Central Store','Biomedical Store','Ward Store','OT','ICU','Department','Workshop','Vendor Service'
            )),
            department_id INTEGER REFERENCES departments(department_id),
            is_active     INTEGER NOT NULL DEFAULT 1
        )
    """)
    seed_locs = [
        ("Central Equipment Store", "Central Store", None),
        ("Biomedical Engineering Store", "Biomedical Store", None),
        ("Biomedical Calibration Workshop", "Workshop", None),
        ("General Ward Store", "Ward Store", None),
        ("Main Operation Theatre", "OT", None),
        ("Intensive Care Unit (ICU)", "ICU", None),
        ("OPD Clinical Department", "Department", None),
        ("External Vendor Service Center", "Vendor Service", None),
    ]
    for lname, ltype, did in seed_locs:
        conn.execute(
            "INSERT OR IGNORE INTO equipment_locations (name, location_type, department_id, is_active) VALUES (?,?,?,1)",
            (lname, ltype, did),
        )

    bio_store = conn.execute(
        "SELECT location_id FROM equipment_locations WHERE location_type = 'Biomedical Store' LIMIT 1"
    ).fetchone()
    default_loc_id = bio_store["location_id"] if bio_store else 1

    # 2. Rebuild biomedical_equipment idempotently if current_location_id missing
    bio_cols = {r["name"] for r in conn.execute("PRAGMA table_info(biomedical_equipment)").fetchall()}
    if "current_location_id" not in bio_cols:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS biomedical_equipment_v19 (
                equip_id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                equipment_name            TEXT NOT NULL,
                model                     TEXT NOT NULL,
                serial_number             TEXT NOT NULL UNIQUE,
                department_id             INTEGER,
                location                  TEXT NOT NULL,
                status                    TEXT NOT NULL DEFAULT 'In store' CHECK(status IN (
                    'Operational','Under Maintenance','Calibrated','Breakdown','Decommissioned',
                    'In service','Under maintenance','Out of service','Condemned','In store','In use'
                )),
                last_service_date         TEXT,
                next_service_date         TEXT,
                calibration_due           TEXT,
                vendor_contact            TEXT,
                asset_tag                 TEXT,
                category                  TEXT NOT NULL DEFAULT 'Other' CHECK(category IN ('Imaging','Life support','Lab analyser','OT','Monitoring','Dialysis','Other')),
                make                      TEXT,
                serial_no                 TEXT,
                purchase_date             TEXT,
                purchase_cost             REAL DEFAULT 0,
                vendor                    TEXT,
                warranty_expiry           TEXT,
                amc_vendor                TEXT,
                amc_expiry                TEXT,
                calibration_interval_days INTEGER DEFAULT 365,
                last_calibrated_on        TEXT,
                next_calibration_due      TEXT,
                criticality               TEXT NOT NULL DEFAULT 'Medium' CHECK(criticality IN ('Low','Medium','High','Critical')),
                current_location_id       INTEGER REFERENCES equipment_locations(location_id),
                commissioning_status      TEXT NOT NULL DEFAULT 'Accepted' CHECK(commissioning_status IN ('Pending','Installed','Accepted')),
                commissioned_on           TEXT,
                commissioned_by           TEXT,
                po_id                     INTEGER,
                grn_id                    INTEGER
            )
        """)
        conn.execute(f"""
            INSERT INTO biomedical_equipment_v19
                (equip_id, equipment_name, model, serial_number, department_id, location, status,
                 last_service_date, next_service_date, calibration_due, vendor_contact,
                 asset_tag, category, make, serial_no, purchase_date, purchase_cost, vendor,
                 warranty_expiry, amc_vendor, amc_expiry, calibration_interval_days,
                 last_calibrated_on, next_calibration_due, criticality,
                 current_location_id, commissioning_status, commissioned_on, commissioned_by)
            SELECT equip_id, equipment_name, model, serial_number, department_id, location, status,
                   last_service_date, next_service_date, calibration_due, vendor_contact,
                   asset_tag, category, make, serial_no, purchase_date, purchase_cost, vendor,
                   warranty_expiry, amc_vendor, amc_expiry, calibration_interval_days,
                   last_calibrated_on, next_calibration_due, criticality,
                   {int(default_loc_id)}, 'Accepted', COALESCE(last_calibrated_on, ?), 'system_migration'
            FROM biomedical_equipment
        """, (now_ts[:10],))
        conn.execute("DROP TABLE biomedical_equipment")
        conn.execute("ALTER TABLE biomedical_equipment_v19 RENAME TO biomedical_equipment")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_biomedical_asset_tag ON biomedical_equipment(asset_tag) WHERE asset_tag IS NOT NULL")

    # 3. Equipment Purchase Orders & Items (separate from medicine purchase_orders)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS equipment_purchase_orders (
            po_id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            po_no                  TEXT NOT NULL UNIQUE,
            supplier_name          TEXT NOT NULL,
            order_date             TEXT NOT NULL,
            expected_delivery_date TEXT NOT NULL,
            status                 TEXT NOT NULL DEFAULT 'Ordered' CHECK(status IN ('Ordered','Partially Received','Received','Delayed','Cancelled')),
            ordered_by             TEXT NOT NULL,
            notes                  TEXT,
            created_at             TEXT,
            updated_at             TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS equipment_po_items (
            item_id                   INTEGER PRIMARY KEY AUTOINCREMENT,
            po_id                     INTEGER NOT NULL REFERENCES equipment_purchase_orders(po_id),
            equipment_name            TEXT NOT NULL,
            category                  TEXT NOT NULL DEFAULT 'Other' CHECK(category IN ('Imaging','Life support','Lab analyser','OT','Monitoring','Dialysis','Other')),
            quantity_ordered          INTEGER NOT NULL,
            quantity_received         INTEGER NOT NULL DEFAULT 0,
            unit_cost                 REAL NOT NULL DEFAULT 0,
            calibration_interval_days INTEGER
        )
    """)

    # 4. Receiving (GRN)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS equipment_receipts (
            grn_id                INTEGER PRIMARY KEY AUTOINCREMENT,
            po_id                 INTEGER NOT NULL REFERENCES equipment_purchase_orders(po_id),
            received_on           TEXT NOT NULL,
            received_by           TEXT NOT NULL,
            supplier_invoice_no   TEXT,
            challan_no            TEXT,
            condition             TEXT NOT NULL DEFAULT 'OK' CHECK(condition IN ('OK','Damaged','Short')),
            notes                 TEXT,
            receiving_location_id INTEGER REFERENCES equipment_locations(location_id),
            created_at            TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS equipment_receipt_items (
            receipt_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
            grn_id          INTEGER NOT NULL REFERENCES equipment_receipts(grn_id),
            po_item_id      INTEGER NOT NULL REFERENCES equipment_po_items(item_id),
            qty_received    INTEGER NOT NULL,
            serial_numbers  TEXT
        )
    """)

    # 5. Equipment Movements
    conn.execute("""
        CREATE TABLE IF NOT EXISTS equipment_movements (
            move_id            INTEGER PRIMARY KEY AUTOINCREMENT,
            equipment_id       INTEGER NOT NULL REFERENCES biomedical_equipment(equip_id),
            movement_type      TEXT NOT NULL CHECK(movement_type IN ('Issue','Return','Transfer','To service','From service')),
            from_location_id   INTEGER REFERENCES equipment_locations(location_id),
            to_location_id     INTEGER REFERENCES equipment_locations(location_id),
            moved_by           TEXT NOT NULL,
            received_by        TEXT,
            moved_at           TEXT NOT NULL,
            expected_return_at TEXT,
            returned_at        TEXT,
            purpose            TEXT,
            patient_id         INTEGER REFERENCES patients(patient_id),
            condition_out      TEXT,
            condition_in       TEXT,
            notes              TEXT
        )
    """)
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_equip_one_open_issue
        ON equipment_movements(equipment_id) WHERE movement_type = 'Issue' AND returned_at IS NULL
    """)


def _mig_020_billing_policy_and_licences(conn):
    """
    Migration 20 (additive):
    - scheme_package_rules + scheme_entitlement_usage (with 2 EXAMPLE rules)
    - gst_rules gains effective_from, notes
    - hospital_profile gains discounts_enabled (default 1)
    - hospital_licenses gains holder_name, responsible_user_id, responsible_role, authority_contact
    """
    from datetime import date, timedelta
    now_ts = _now()
    today = date.today().isoformat()
    next_yr = (date.today() + timedelta(days=365)).isoformat()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS scheme_package_rules (
            rule_id            INTEGER PRIMARY KEY AUTOINCREMENT,
            coverage_type      TEXT NOT NULL,
            provider_name      TEXT,
            package_id         INTEGER NOT NULL REFERENCES health_packages(package_id),
            coverage_mode      TEXT NOT NULL CHECK(coverage_mode IN ('Free','Percent','FixedAmount')),
            coverage_value     REAL NOT NULL DEFAULT 0,
            annual_limit_count INTEGER NOT NULL DEFAULT 1,
            min_age            INTEGER,
            max_age            INTEGER,
            requires_preauth   INTEGER NOT NULL DEFAULT 0,
            valid_from         TEXT,
            valid_to           TEXT,
            active             INTEGER NOT NULL DEFAULT 1,
            note               TEXT,
            created_by         TEXT,
            created_at         TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS scheme_entitlement_usage (
            usage_id        INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_id         INTEGER NOT NULL REFERENCES scheme_package_rules(rule_id),
            patient_id      INTEGER NOT NULL REFERENCES patients(patient_id),
            package_id      INTEGER NOT NULL REFERENCES health_packages(package_id),
            bill_id         INTEGER REFERENCES bills(bill_id),
            used_on         TEXT NOT NULL,
            override_reason TEXT,
            created_by      TEXT,
            created_at      TEXT
        )
    """)

    if conn.execute("SELECT COUNT(*) AS c FROM scheme_package_rules").fetchone()["c"] == 0:
        pkgs = conn.execute("SELECT package_id FROM health_packages ORDER BY package_id ASC LIMIT 2").fetchall()
        if pkgs:
            p1 = pkgs[0]["package_id"]
            p2 = pkgs[1]["package_id"] if len(pkgs) > 1 else p1
            note_txt = "EXAMPLE RULE: Real terms must come from the scheme or insurer documents."
            conn.execute("""
                INSERT INTO scheme_package_rules
                    (coverage_type, provider_name, package_id, coverage_mode, coverage_value, annual_limit_count,
                     requires_preauth, valid_from, valid_to, active, note, created_by, created_at)
                VALUES ('PM-JAY (Ayushman Bharat)', NULL, ?, 'Free', 100.0, 1, 0, ?, ?, 1, ?, 'system_seed', ?)
            """, (p1, today, next_yr, note_txt, now_ts))
            conn.execute("""
                INSERT INTO scheme_package_rules
                    (coverage_type, provider_name, package_id, coverage_mode, coverage_value, annual_limit_count,
                     requires_preauth, valid_from, valid_to, active, note, created_by, created_at)
                VALUES ('Private Insurance', NULL, ?, 'Percent', 30.0, 1, 0, ?, ?, 1, ?, 'system_seed', ?)
            """, (p2, today, next_yr, note_txt, now_ts))

    gcols = {r["name"] for r in conn.execute("PRAGMA table_info(gst_rules)").fetchall()}
    if "effective_from" not in gcols:
        conn.execute("ALTER TABLE gst_rules ADD COLUMN effective_from TEXT")
    if "notes" not in gcols:
        conn.execute("ALTER TABLE gst_rules ADD COLUMN notes TEXT")

    hp_cols = {r["name"] for r in conn.execute("PRAGMA table_info(hospital_profile)").fetchall()}
    if "discounts_enabled" not in hp_cols:
        conn.execute("ALTER TABLE hospital_profile ADD COLUMN discounts_enabled INTEGER NOT NULL DEFAULT 1")

    lcols = {r["name"] for r in conn.execute("PRAGMA table_info(hospital_licenses)").fetchall()}
    for cname, cdef in (
        ("holder_name", "TEXT"),
        ("responsible_user_id", "INTEGER"),
        ("responsible_role", "TEXT"),
        ("authority_contact", "TEXT"),
    ):
        if cname not in lcols:
            conn.execute(f"ALTER TABLE hospital_licenses ADD COLUMN {cname} {cdef}")
    conn.execute("""
        UPDATE hospital_licenses
        SET holder_name = COALESCE(holder_name, 'Apex Central Hospital Trust (Synthetic)'),
            responsible_role = COALESCE(responsible_role, 'Hospital Administrator')
    """)


def _mig_021_insurance_billing_flow(conn):
    """
    Migration 21 (additive):
    - patient_coverages gains room_rent_limit_per_day, non_payable_note
    - bill_items gains is_payable, insurer_amount, patient_amount
    - bills gains co_pay_amount, non_payable_amount, room_rent_excess
    - insurance_claims rebuilt idempotently to widen claim_status CHECK + add preauth/UTR/settlement/deduction/checklist cols
    - claim_status_history + billing_policy_settings (non_payable_categories, claim_document_checklist)
    """
    import json
    now_ts = _now()

    pc_cols = {r["name"] for r in conn.execute("PRAGMA table_info(patient_coverages)").fetchall()}
    if "room_rent_limit_per_day" not in pc_cols:
        conn.execute("ALTER TABLE patient_coverages ADD COLUMN room_rent_limit_per_day REAL")
    if "non_payable_note" not in pc_cols:
        conn.execute("ALTER TABLE patient_coverages ADD COLUMN non_payable_note TEXT")

    bi_cols = {r["name"] for r in conn.execute("PRAGMA table_info(bill_items)").fetchall()}
    for cname, cdef in (
        ("is_payable", "INTEGER NOT NULL DEFAULT 1"),
        ("insurer_amount", "REAL NOT NULL DEFAULT 0"),
        ("patient_amount", "REAL NOT NULL DEFAULT 0"),
    ):
        if cname not in bi_cols:
            conn.execute(f"ALTER TABLE bill_items ADD COLUMN {cname} {cdef}")

    b_cols = {r["name"] for r in conn.execute("PRAGMA table_info(bills)").fetchall()}
    for cname, cdef in (
        ("co_pay_amount", "REAL NOT NULL DEFAULT 0"),
        ("non_payable_amount", "REAL NOT NULL DEFAULT 0"),
        ("room_rent_excess", "REAL NOT NULL DEFAULT 0"),
    ):
        if cname not in b_cols:
            conn.execute(f"ALTER TABLE bills ADD COLUMN {cname} {cdef}")

    ic_cols = {r["name"] for r in conn.execute("PRAGMA table_info(insurance_claims)").fetchall()}
    if "utr_reference" not in ic_cols:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS insurance_claims_v21 (
                claim_id                   INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id                 INTEGER NOT NULL,
                bill_id                    INTEGER,
                tpa_name                   TEXT NOT NULL,
                policy_number              TEXT NOT NULL,
                claim_amount               REAL NOT NULL,
                approved_amount            REAL DEFAULT 0,
                pre_auth_status            TEXT NOT NULL DEFAULT 'Pending' CHECK(pre_auth_status IN ('Pending','Approved','Rejected','Queried')),
                pre_auth_number            TEXT,
                claim_status               TEXT NOT NULL DEFAULT 'Draft' CHECK(claim_status IN (
                    'Draft','Submitted','In Review','Settled','Rejected',
                    'Pre-auth requested','Pre-auth approved','Query','Claim submitted','Partially settled'
                )),
                submission_date            TEXT,
                settled_date               TEXT,
                notes                      TEXT,
                preauth_requested_amount   REAL DEFAULT 0,
                preauth_approved_amount    REAL DEFAULT 0,
                preauth_enhancement_amount REAL DEFAULT 0,
                utr_reference              TEXT,
                settled_amount             REAL DEFAULT 0,
                deduction_amount           REAL DEFAULT 0,
                deduction_reason           TEXT,
                checklist_json             TEXT DEFAULT '{}',
                FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
                FOREIGN KEY (bill_id) REFERENCES bills(bill_id) ON DELETE SET NULL
            )
        """)
        conn.execute("""
            INSERT INTO insurance_claims_v21
                (claim_id, patient_id, bill_id, tpa_name, policy_number, claim_amount, approved_amount,
                 pre_auth_status, pre_auth_number, claim_status, submission_date, settled_date, notes,
                 preauth_requested_amount, preauth_approved_amount, settled_amount)
            SELECT claim_id, patient_id, bill_id, tpa_name, policy_number, claim_amount, approved_amount,
                   pre_auth_status, pre_auth_number, claim_status, submission_date, settled_date, notes,
                   claim_amount, COALESCE(approved_amount, 0),
                   CASE WHEN claim_status = 'Settled' THEN COALESCE(NULLIF(approved_amount, 0), claim_amount) ELSE 0 END
            FROM insurance_claims
        """)
        conn.execute("DROP TABLE insurance_claims")
        conn.execute("ALTER TABLE insurance_claims_v21 RENAME TO insurance_claims")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS claim_status_history (
            history_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            claim_id    INTEGER NOT NULL REFERENCES insurance_claims(claim_id),
            from_status TEXT,
            to_status   TEXT NOT NULL,
            changed_by  TEXT,
            changed_at  TEXT NOT NULL,
            note        TEXT
        )
    """)
    conn.execute("""
        INSERT INTO claim_status_history (claim_id, from_status, to_status, changed_by, changed_at, note)
        SELECT c.claim_id, NULL, c.claim_status, 'system_migration', COALESCE(c.submission_date, ?), 'Baseline migration backfill'
        FROM insurance_claims c
        WHERE NOT EXISTS (SELECT 1 FROM claim_status_history h WHERE h.claim_id = c.claim_id)
    """, (now_ts,))

    conn.execute("""
        CREATE TABLE IF NOT EXISTS billing_policy_settings (
            setting_key        TEXT PRIMARY KEY,
            setting_value_json TEXT NOT NULL,
            updated_by         TEXT,
            updated_at         TEXT
        )
    """)
    defaults = {
        "non_payable_categories": ["Consumables", "Admin Charges", "Registration Fee", "Dietary Extras"],
        "claim_document_checklist": [
            {"key": "discharge_summary", "label": "Discharge Summary", "mandatory": True},
            {"key": "final_bill", "label": "Final Itemized Bill", "mandatory": True},
            {"key": "investigation_reports", "label": "Investigation Reports", "mandatory": True},
            {"key": "id_proof", "label": "Patient ID Proof", "mandatory": True},
            {"key": "card_copy", "label": "Insurance / Ayushman Card Copy", "mandatory": True},
        ],
    }
    for k, v in defaults.items():
        conn.execute(
            "INSERT OR IGNORE INTO billing_policy_settings (setting_key, setting_value_json, updated_by, updated_at) VALUES (?, ?, 'system_seed', ?)",
            (k, json.dumps(v), now_ts),
        )


def _mig_022_missing_dose_prn_discharge_downtime(conn):
    """Add PRN/missing-dose fields to nursing_mar, discharge summary sign-off to admissions, and it_downtime_logs."""
    def _add_col(table, col, col_def):
        cols = _table_columns(conn, table)
        if cols and col not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")

    _add_col("nursing_mar", "is_prn", "INTEGER NOT NULL DEFAULT 0")
    _add_col("nursing_mar", "prn_indication", "TEXT")
    _add_col("nursing_mar", "prn_min_interval_hours", "REAL DEFAULT 4.0")
    _add_col("nursing_mar", "prn_max_daily_doses", "INTEGER DEFAULT 4")

    _add_col("admissions", "discharge_summary_approved", "INTEGER NOT NULL DEFAULT 0")
    _add_col("admissions", "discharge_summary_approved_by", "TEXT")
    _add_col("admissions", "discharge_summary_approved_at", "TEXT")
    _add_col("admissions", "discharge_summary_notes", "TEXT")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS it_downtime_logs (
            downtime_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            title            TEXT NOT NULL,
            downtime_type    TEXT NOT NULL DEFAULT 'Planned Maintenance',
            started_at       TEXT NOT NULL,
            ended_at         TEXT,
            status           TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active','Resolved')),
            paper_backup_ref TEXT,
            back_entry_count INTEGER NOT NULL DEFAULT 0,
            logged_by        TEXT NOT NULL,
            resolved_by      TEXT,
            notes            TEXT,
            created_at       TEXT NOT NULL
        )
    """)


MIGRATIONS = [
    (1, "001_hospital_profile", _mig_001_hospital_profile),
    (2, "002_service_tariffs", _mig_002_service_tariffs),
    (3, "003_room_types_master", _mig_003_room_types_master),
    (4, "004_lab_test_catalog", _mig_004_lab_test_catalog),
    (5, "005_opd_desks", _mig_005_opd_desks),
    (6, "006_backup_settings_and_active_flags", _mig_006_backup_settings_and_active_flags),
    (7, "007_audit_hash_chain_and_triggers", _mig_007_audit_hash_chain_and_triggers),
    (8, "008_sod_breakglass_support_incharge", _mig_008_sod_breakglass_support_incharge),
    (9, "009_specialty_encounters", _mig_009_specialty_encounters),
    (10, "010_phase5_real_hospital_features", _mig_010_phase5_real_hospital_features),
    (11, "011_safety_and_data_quality_net", _mig_011_safety_and_data_quality_net),
    (12, "012_dedup_doctors_and_masters", _mig_012_dedup_doctors_and_masters),
    (13, "013_patient_soft_delete_and_nurse_assignments", _mig_013_patient_soft_delete_and_nurse_assignments),
    (14, "014_normalized_entities", _mig_014_normalized_entities),
    (15, "015_phase2_workflow_states", _mig_015_phase2_workflow_states),
    (16, "016_bed_turnaround_timestamps", _mig_016_bed_turnaround_timestamps),
    (17, "017_billing_extensions", _mig_017_billing_extensions),
    (18, "018_admin_integrity_extensions", _mig_018_admin_integrity_extensions),
    (19, "019_equipment_lifecycle", _mig_019_equipment_lifecycle),
    (20, "020_billing_policy_and_licences", _mig_020_billing_policy_and_licences),
    (21, "021_insurance_billing_flow", _mig_021_insurance_billing_flow),
    (22, "022_missing_dose_prn_discharge_downtime", _mig_022_missing_dose_prn_discharge_downtime),
]


def apply_migrations(conn, target_version: int = None) -> list:
    """
    Applies all pending ordered migrations idempotently and records them in schema_version.
    Returns list of newly applied (version, name) tuples.
    """
    ensure_schema_version_table(conn)
    applied_rows = conn.execute("SELECT version FROM schema_version").fetchall()
    applied = {int(r["version"]) for r in applied_rows}
    newly_applied = []

    for ver, name, fn in MIGRATIONS:
        if target_version is not None and ver > target_version:
            continue
        if ver in applied:
            continue
        fn(conn)
        conn.execute(
            "INSERT INTO schema_version (version, name, applied_at) VALUES (?, ?, ?)",
            (ver, name, _now()),
        )
        newly_applied.append((ver, name))

    return newly_applied


def seed_master_catalogs(conn):
    """Seeds neutral institutional defaults for room_types, lab_test_catalog, service_tariffs, backup_settings, and opd_desks."""
    now_ts = _now()

    # Room types
    default_rates = {
        "General Ward": 1500.0,
        "Semi-Private": 2400.0,
        "Private": 4000.0,
        "ICU": 6500.0,
        "Operation Theatre": 8000.0,
        "Emergency Observation": 1800.0,
    }
    for rtype in config.ROOM_TYPES:
        exists = conn.execute("SELECT 1 FROM room_types WHERE type_name = ?", (rtype,)).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO room_types (type_name, default_rate, description, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
                (rtype, default_rates.get(rtype, 1500.0), f"{rtype} clinical accommodation", now_ts),
            )

    # Lab test catalog synced from LAB_TEST_TEMPLATES
    lab_prices = {
        "Hemoglobin": 250.0,
        "Fasting Blood Sugar": 180.0,
        "Serum Creatinine": 320.0,
        "Platelet Count": 280.0,
        "Total Cholesterol": 420.0,
        "Serum Bilirubin": 350.0,
        "WBC Count": 260.0,
    }
    for idx, (tname, meta) in enumerate(config.LAB_TEST_TEMPLATES.items(), start=1):
        exists = conn.execute("SELECT 1 FROM lab_test_catalog WHERE test_name = ?", (tname,)).fetchone()
        if not exists:
            code = f"LAB-{idx:03d}"
            conn.execute(
                "INSERT INTO lab_test_catalog (test_code, test_name, category, unit, ref_min, ref_max, price, is_active, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
                (code, tname, meta["category"], meta["unit"], meta["ref_min"], meta["ref_max"], lab_prices.get(tname, 300.0), now_ts),
            )

    # Service / Tariff master
    seed_tariffs = [
        ("CONS-GEN", "General OPD Consultation", "Consultation", 500.0),
        ("CONS-SPEC", "Specialist OPD Consultation", "Consultation", 800.0),
        ("CONS-FU", "Follow-up Consultation (within 7 days)", "Consultation", 300.0),
        ("PROC-ECG", "12-Lead ECG Recording", "Procedure", 450.0),
        ("PROC-DRESS", "Sterile Wound Dressing", "Procedure", 350.0),
        ("PROC-NEB", "Nebulization Therapy", "Procedure", 250.0),
        ("IMG-XRAY", "Digital X-Ray (Single View)", "Imaging", 650.0),
        ("IMG-USG", "Ultrasound Abdomen / Pelvis", "Imaging", 1400.0),
        ("IMG-CT", "CT Scan Plain", "Imaging", 3800.0),
        ("LAB-CBC", "Complete Blood Count (CBC)", "Lab", 450.0),
        ("LAB-LFT", "Liver Function Test (LFT)", "Lab", 850.0),
        ("BED-GEN", "General Ward Daily Bed Charge", "Bed", 1500.0),
        ("BED-ICU", "ICU Bed Daily Charge", "Bed", 6500.0),
    ]
    for code, name, cat, amt in seed_tariffs:
        exists = conn.execute("SELECT 1 FROM service_tariffs WHERE service_code = ?", (code,)).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO service_tariffs (service_code, service_name, category, department_id, amount, is_active, created_at, updated_at) "
                "VALUES (?, ?, ?, NULL, ?, 1, ?, ?)",
                (code, name, cat, amt, now_ts, now_ts),
            )

    # Backup settings singleton
    b_exists = conn.execute("SELECT 1 FROM backup_settings WHERE setting_id = 1").fetchone()
    if not b_exists:
        conn.execute(
            "INSERT INTO backup_settings (setting_id, auto_enabled, interval_minutes, retention_count, last_auto_backup_at, updated_at) "
            "VALUES (1, 1, 360, 15, '', ?)",
            (now_ts,),
        )

    # OPD Desks (ENT desk + General OPD fallback desk)
    ent_desk = conn.execute("SELECT desk_id FROM opd_desks WHERE desk_code = 'DESK-ENT'").fetchone()
    if not ent_desk:
        conn.execute(
            "INSERT INTO opd_desks (desk_code, desk_name, location, is_general_fallback, is_active, created_at) "
            "VALUES ('DESK-ENT', 'ENT OPD Desk', 'Wing B - 2nd Floor ENT', 0, 1, ?)",
            (now_ts,),
        )
        ent_desk = conn.execute("SELECT desk_id FROM opd_desks WHERE desk_code = 'DESK-ENT'").fetchone()

    gen_desk = conn.execute("SELECT desk_id FROM opd_desks WHERE desk_code = 'DESK-GEN'").fetchone()
    if not gen_desk:
        conn.execute(
            "INSERT INTO opd_desks (desk_code, desk_name, location, is_general_fallback, is_active, created_at) "
            "VALUES ('DESK-GEN', 'General OPD Desk', 'Ground Floor - Central OPD Atrium', 1, 1, ?)",
            (now_ts,),
        )
        gen_desk = conn.execute("SELECT desk_id FROM opd_desks WHERE desk_code = 'DESK-GEN'").fetchone()

    if ent_desk:
        ent_dept = conn.execute("SELECT department_id FROM departments WHERE code = 'ENT'").fetchone()
        if ent_dept:
            conn.execute(
                "INSERT OR IGNORE INTO opd_desk_departments (desk_id, department_id) VALUES (?, ?)",
                (ent_desk["desk_id"], ent_dept["department_id"]),
            )
    if gen_desk:
        med_dept = conn.execute("SELECT department_id FROM departments WHERE code = 'MED'").fetchone()
        if med_dept:
            conn.execute(
                "INSERT OR IGNORE INTO opd_desk_departments (desk_id, department_id) VALUES (?, ?)",
                (gen_desk["desk_id"], med_dept["department_id"]),
            )
