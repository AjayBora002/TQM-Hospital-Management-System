"""
gen_data_dictionary.py -- Generates docs/DATA_DICTIONARY.md from the live SQLite schema.
Uses a fresh temporary database so src/database/hms.db is never modified.
"""
import os
import sys
import tempfile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "src"))

import database.db_manager as dbm

TABLE_PURPOSES = {
    "patients": "Master patient demographic and clinical profile (UHID, ABHA, room assignment, soft-delete flag).",
    "doctors": "Registered medical practitioners, departments, and availability.",
    "doctor_profiles": "Extended doctor consultation fee, qualification, and registration details.",
    "doctor_schedule": "Doctor OPD shift days, start/end times, and slot duration.",
    "appointments": "Scheduled outpatient appointments with conflict-prevention unique/active checks.",
    "appointment_status_history": "Immutable audit trail of appointment state transitions.",
    "opd_queue": "Live OPD check-in tokens, triage priority, call/start/complete timestamps.",
    "encounters": "Clinical SOAP/specialty consultation notes with diagnosis and follow-up date.",
    "encounter_diagnoses": "Normalized diagnoses (primary/secondary + optional ICD-10) per encounter.",
    "follow_ups": "Structured patient follow-up plan linked to encounter, doctor, and optional booked appointment.",
    "prescriptions": "Medication orders authored by doctors against the Drug Formulary.",
    "drug_formulary": "Editable hospital Drug Formulary master (generic, brand, strength, interactions).",
    "lab_tests": "Diagnostic lab orders, specimen barcode, status workflow, and quantitative results.",
    "lab_status_history": "Immutable audit trail of lab order status transitions.",
    "lab_test_catalog": "Master catalog of laboratory tests, reference intervals, units, and prices.",
    "radiology_orders": "Diagnostic imaging orders and radiologist findings reports.",
    "bills": "Patient invoices (OPD/IPD/consultation-fee) with charge totals and payment status.",
    "bill_items": "Normalized invoice line items mapped to charge types and service_tariffs.",
    "payments": "Normalized payment and refund ledger rows per bill (supports partial payments).",
    "service_tariffs": "Master hospital service tariff schedule.",
    "health_packages": "Bundled preventive/OPD health checkup packages.",
    "wards": "Inpatient ward definitions, floor, type, and bed capacity.",
    "rooms": "Individual ward rooms/beds with status (including Isolation) and daily rate.",
    "admissions": "Inpatient admission stays linking patient, bed, admission/discharge dates, and notes.",
    "bed_transfers": "History of inpatient bed-to-bed transfers.",
    "vitals": "Recorded patient vital signs (BP, HR, Temp, SpO2, RR) with timestamps.",
    "triage_assessments": "Emergency/OPD triage acuity scores and chief complaints.",
    "users": "System user accounts, bcrypt password hashes, single assigned role, and active status.",
    "staff": "Hospital staff directory linked to shift rosters, leaves, and payroll.",
    "staff_leaves": "Staff leave applications, date ranges, and approval status.",
    "departments": "Clinical and operational hospital departments.",
    "audit_log": "Hash-chained immutable audit trail of data mutations and access events.",
    "defect_log": "TQM defect/bug checksheet log feeding Pareto and SPC analytics.",
    "quality_incidents": "Patient safety and quality incident reports.",
    "capa_actions": "Corrective and Preventive Actions (CAPA) with due dates and verification.",
    "notifications": "In-app notifications for doctors, nurses, and staff.",
    "pending_approvals": "Four-eyes Segregation of Duties (SoD) approval queue.",
    "break_glass_logs": "Emergency break-glass access audit records.",
    "schema_version": "Applied idempotent database migration versions.",
}

CORE_ENTITY_MAPPING = [
    ("1. Patient", "`patients`", "Direct 1:1 table (`patient_id`, UHID, ABHA, soft-delete `is_active`)."),
    ("2. Department", "`departments`", "Direct 1:1 table (`department_id`, `name`)."),
    ("3. Doctor", "`doctors` + `doctor_profiles`", "Core practitioner row in `doctors`; fee/qualification in `doctor_profiles`."),
    ("4. DoctorSchedule", "`doctor_schedule`", "Weekly availability, start/end times, and slot duration per doctor."),
    ("5. User", "`users`", "Authenticated account (`user_id`, `username`, `role`, `is_active`)."),
    ("6. Role & Permission", "`users.role` + `src/auth/permissions.py`", "Single role per user; fine-grained `ROLE_PERMISSIONS` matrix enforced by `@require_permission`."),
    ("7. Appointment", "`appointments` + `appointment_status_history`", "Booking header + full status transition log."),
    ("8. OPDQueue / Visit", "`opd_queue`", "Check-in token, triage priority, wait/consult timestamps."),
    ("9. Encounter", "`encounters`", "Clinical SOAP/specialty consultation record."),
    ("10. EncounterDiagnosis", "`encounter_diagnoses`", "Normalized diagnoses per encounter (`is_primary`, optional `icd10_code`)."),
    ("11. FollowUp", "`follow_ups`", "Structured follow-up due date, status (`Planned|Booked|Completed|Missed|Cancelled`), and `appointment_id`."),
    ("12. VitalSign", "`vitals` + `triage_assessments`", "Time-series vital observations and triage acuity."),
    ("13. PrescriptionItem", "`prescriptions`", "Each row is a PrescriptionItem; header context is `encounter_id`/`appointment_id`."),
    ("14. DrugFormulary", "`drug_formulary`", "Editable formulary master (replaces deprecated `medicines` stock table)."),
    ("15. LabOrderItem & LabResult", "`lab_tests` + `lab_status_history`", "`lab_tests` combines LabOrderItem + LabResult; `lab_status_history` tracks transitions including `Accepted`."),
    ("16. RadiologyOrder", "`radiology_orders`", "Imaging order + radiologist report."),
    ("17. Ward & Bed", "`wards` + `rooms`", "Ward master and bed/room inventory (supports `Isolation` status)."),
    ("18. Admission", "`admissions` + `bed_transfers`", "IPD stay header and bed transfer history."),
    ("19. Bill", "`bills`", "Invoice header (`total_amount`, `payment_status`, `invoice_no`)."),
    ("20. BillItem", "`bill_items`", "Normalized line items (`Consultation|Room|Medicine|Lab|Radiology|Procedure|Other`)."),
    ("21. Payment", "`payments`", "Normalized payment/refund ledger (`Paid|Partial|Refunded`, `paid_at`, `idempotency_key`)."),
    ("22. AuditLog", "`audit_log`", "Hash-chained mutation and RBAC denial audit log."),
    ("23. QualityIncident & CAPA", "`quality_incidents` + `capa_actions` + `defect_log`", "TQM/NABH safety incidents, CAPA due-date tracking, and defect checksheets."),
]


def main():
    dbm._hash_pw = lambda pw: "dict-hash"
    with tempfile.TemporaryDirectory() as td:
        os.environ["HMS_DB_PATH"] = os.path.join(td, "dict.db")
        dbm.init_db()
        conn = dbm.get_connection()
        try:
            tables = [
                r["name"]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                ).fetchall()
            ]
            lines = [
                "# HMS Data Dictionary",
                "",
                f"Generated automatically from the live SQLite schema (`{len(tables)}` tables) via `scripts/gen_data_dictionary.py`.",
                "",
                "## Mapping to the Guideline's 23 Core Entities",
                "",
                "| Core Entity | HMS Table(s) / Module | Notes |",
                "|---|---|---|",
            ]
            for ent, tbl, note in CORE_ENTITY_MAPPING:
                lines.append(f"| {ent} | {tbl} | {note} |")

            lines.extend(["", "## Table & Column Reference", ""])
            for t in tables:
                purpose = TABLE_PURPOSES.get(t, "Operational HMS domain table.")
                lines.append(f"### `{t}`")
                lines.append(f"{purpose}")
                lines.append("")
                fks = {
                    fk["from"]: f"{fk['table']}.{fk['to']}"
                    for fk in conn.execute(f"PRAGMA foreign_key_list({t})").fetchall()
                }
                cols = conn.execute(f"PRAGMA table_info({t})").fetchall()
                lines.append("| Column | Type | Key | Nullable | Default |")
                lines.append("|---|---|---|---|---|")
                for c in cols:
                    key_parts = []
                    if c["pk"]:
                        key_parts.append("PK")
                    if c["name"] in fks:
                        key_parts.append(f"FK -> `{fks[c['name']]}`")
                    key_str = ", ".join(key_parts) if key_parts else "-"
                    nullable = "NO" if c["notnull"] else "YES"
                    default = str(c["dflt_value"]) if c["dflt_value"] is not None else "-"
                    lines.append(f"| `{c['name']}` | `{c['type'] or 'TEXT'}` | {key_str} | {nullable} | `{default}` |")
                lines.append("")

            out_path = os.path.join(BASE_DIR, "docs", "DATA_DICTIONARY.md")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            print(f"Generated {out_path} ({len(tables)} tables)")
        finally:
            conn.close()


if __name__ == "__main__":
    main()
