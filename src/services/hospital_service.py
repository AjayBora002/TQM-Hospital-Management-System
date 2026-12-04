"""
hospital_service.py -- Domain Services for Extended Hospital Services & Clinical Specialties.
Encapsulates business rules, validations, transactions, and persistence operations.
"""
from datetime import datetime
from database.db_manager import get_connection, log_audit
from utils.exception_handler import ValidationError


# =============================================================
# 1. MEDICAL RECORDS (MRD) SERVICE
# =============================================================
class MrdService:
    @staticmethod
    def list_records(q: str = ""):
        conn = get_connection()
        try:
            q_clean = q.strip().lower() if q else ""
            if q_clean:
                rows = conn.execute(
                    "SELECT * FROM medical_records WHERE LOWER(uhid) LIKE ? OR LOWER(patient_name) LIKE ? OR LOWER(icd_code) LIKE ? ORDER BY record_id DESC",
                    (f"%{q_clean}%", f"%{q_clean}%", f"%{q_clean}%")
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM medical_records ORDER BY record_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def create_record(data: dict, user: str = "admin"):
        uhid = data.get("uhid", "").strip()
        patient_name = data.get("patient_name", "").strip()
        location_shelf = data.get("location_shelf", "").strip()
        if not uhid or not patient_name or not location_shelf:
            raise ValidationError("UHID, patient name, and storage location shelf are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO medical_records (uhid, patient_name, icd_code, diagnosis, location_shelf, status, requested_by, issue_date, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (uhid, patient_name, data.get("icd_code", "Z00.0"), data.get("diagnosis", ""), location_shelf, data.get("status", "Archived"), data.get("requested_by"), data.get("issue_date"), now_str)
            )
            rec_id = cur.lastrowid
            log_audit(conn, "medical_records", rec_id, "INSERT", f"Archived medical record for {patient_name} ({uhid}) at {location_shelf}", user)
            conn.commit()
            return rec_id
        finally:
            conn.close()

    @staticmethod
    def update_status(rec_id: int, status: str, requested_by: str = "", user: str = "admin"):
        if not status:
            raise ValidationError("Status is required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            conn.execute(
                "UPDATE medical_records SET status = ?, requested_by = ?, issue_date = ? WHERE record_id = ?",
                (status, requested_by or None, now_str if status == "Issued" else None, rec_id)
            )
            log_audit(conn, "medical_records", rec_id, "UPDATE", f"MRD record status updated to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 2. MORTUARY REGISTER SERVICE
# =============================================================
class MortuaryService:
    @staticmethod
    def list_cases():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM mortuary_register ORDER BY case_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def admit_case(data: dict, user: str = "admin"):
        patient_name = data.get("patient_name", "").strip()
        freezer_number = data.get("freezer_number", "").strip()
        death_time = data.get("date_time_of_death", "").strip()
        if not patient_name or not freezer_number or not death_time:
            raise ValidationError("Decedent name, freezer number, and date/time of death are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO mortuary_register (deceased_uhid, patient_name, age, gender, cause_of_death, date_time_of_death, freezer_number, status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (data.get("deceased_uhid", ""), patient_name, int(data.get("age", 0)), data.get("gender", "Unknown"), data.get("cause_of_death", ""), death_time, freezer_number, "Admitted", now_str)
            )
            case_id = cur.lastrowid
            log_audit(conn, "mortuary_register", case_id, "INSERT", f"Admitted decedent {patient_name} to {freezer_number}", user)
            conn.commit()
            return case_id
        finally:
            conn.close()

    @staticmethod
    def update_status(case_id: int, status: str = "Released", claimant: str = "", id_proof: str = "", user: str = "admin"):
        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            conn.execute(
                "UPDATE mortuary_register SET status = ?, claimant_name = ?, id_proof_type = ?, release_date = ? WHERE case_id = ?",
                (status, claimant, id_proof, now_str if status == "Released" else None, case_id)
            )
            log_audit(conn, "mortuary_register", case_id, "UPDATE", f"Mortuary case released to {claimant}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 3. CSSD SERVICE
# =============================================================
class CssdService:
    @staticmethod
    def list_cycles():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM cssd_cycles ORDER BY cycle_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def log_cycle(data: dict, user: str = "admin"):
        set_name = data.get("set_name", "").strip()
        autoclave_id = data.get("autoclave_id", "").strip()
        if not set_name or not autoclave_id:
            raise ValidationError("Instrument set name and autoclave unit are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO cssd_cycles (set_name, set_code, department_name, autoclave_id, cycle_type, temp_c, pressure_psi, bio_indicator, status, operator_name, cycle_date, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (set_name, data.get("set_code", "SET-GEN"), data.get("department_name", "Operation Theatre"), autoclave_id, data.get("cycle_type", "Pre-Vacuum Steam 134C"), float(data.get("temp_c", 134.0)), float(data.get("pressure_psi", 30.5)), data.get("bio_indicator", "Passed (Negative)"), data.get("status", "Sterilizing"), user, now_str[:10], now_str)
            )
            cycle_id = cur.lastrowid
            log_audit(conn, "cssd_cycles", cycle_id, "INSERT", f"Loaded CSSD sterilization cycle for {set_name}", user)
            conn.commit()
            return cycle_id
        finally:
            conn.close()

    @staticmethod
    def update_status(cycle_id: int, status: str = "Sterile - Released", user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute("UPDATE cssd_cycles SET status = ? WHERE cycle_id = ?", (status, cycle_id))
            log_audit(conn, "cssd_cycles", cycle_id, "UPDATE", f"CSSD cycle status updated to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 4. LAUNDRY & LINEN SERVICE
# =============================================================
class LaundryService:
    @staticmethod
    def list_linen():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM laundry_linen ORDER BY linen_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def log_linen(data: dict, user: str = "admin"):
        ward_name = data.get("ward_name", "").strip()
        linen_type = data.get("linen_type", "").strip()
        if not ward_name or not linen_type:
            raise ValidationError("Ward name and linen type are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO laundry_linen (ward_name, linen_type, qty_clean, qty_soiled, qty_dispatched, status, updated_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (ward_name, linen_type, int(data.get("qty_clean", 0)), int(data.get("qty_soiled", 0)), int(data.get("qty_dispatched", 0)), data.get("status", "In Circulation"), now_str)
            )
            linen_id = cur.lastrowid
            log_audit(conn, "laundry_linen", linen_id, "INSERT", f"Added laundry tracking for {linen_type} in {ward_name}", user)
            conn.commit()
            return linen_id
        finally:
            conn.close()

    @staticmethod
    def update_status(linen_id: int, status: str = "In Circulation", clean: int = 0, soiled: int = 0, user: str = "admin"):
        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            conn.execute(
                "UPDATE laundry_linen SET status = ?, qty_clean = ?, qty_soiled = ?, updated_at = ? WHERE linen_id = ?",
                (status, clean, soiled, now_str, linen_id)
            )
            log_audit(conn, "laundry_linen", linen_id, "UPDATE", f"Linen status updated to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 5. INFECTION CONTROL SERVICE
# =============================================================
class InfectionControlService:
    @staticmethod
    def list_surveillance():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM infection_control_surveillance ORDER BY surveillance_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def log_surveillance(data: dict, user: str = "admin"):
        uhid = data.get("uhid", "").strip()
        patient_name = data.get("patient_name", "").strip()
        infection_type = data.get("infection_type", "").strip()
        if not uhid or not patient_name or not infection_type:
            raise ValidationError("UHID, patient name, and infection type are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO infection_control_surveillance (uhid, patient_name, infection_type, organism_isolated, ward_name, isolation_flag, status, onset_date, reported_by, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (uhid, patient_name, infection_type, data.get("organism_isolated", "Pending Culture"), data.get("ward_name", "ICU"), data.get("isolation_flag", "Contact Precaution"), "Active Surveillance", data.get("onset_date", now_str[:10]), user, now_str)
            )
            surv_id = cur.lastrowid
            log_audit(conn, "infection_control_surveillance", surv_id, "INSERT", f"Flagged HAI infection {infection_type} for {patient_name} ({uhid})", user)
            conn.commit()
            return surv_id
        finally:
            conn.close()

    @staticmethod
    def update_status(surv_id: int, status: str = "Resolved", user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute("UPDATE infection_control_surveillance SET status = ? WHERE surveillance_id = ?", (status, surv_id))
            log_audit(conn, "infection_control_surveillance", surv_id, "UPDATE", f"Infection surveillance marked {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 6. DIALYSIS SERVICE
# =============================================================
class DialysisService:
    @staticmethod
    def list_sessions():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM dialysis_sessions ORDER BY session_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def schedule_session(data: dict, user: str = "admin"):
        uhid = data.get("uhid", "").strip()
        patient_name = data.get("patient_name", "").strip()
        machine_no = data.get("machine_no", "").strip()
        if not uhid or not patient_name or not machine_no:
            raise ValidationError("UHID, patient name, and dialysis machine are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO dialysis_sessions (uhid, patient_name, machine_no, dialyzer_type, pre_weight, post_weight, heparin_units, session_date, doctor_name, status, bill_id, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (uhid, patient_name, machine_no, data.get("dialyzer_type", "High-Flux Polysulfone 1.8"), float(data.get("pre_weight", 0.0) or 0.0), None, int(data.get("heparin_units", 5000) or 5000), data.get("session_date", now_str[:10]), data.get("doctor_name", "Dr. Priya Nair"), "Scheduled", data.get("bill_id"), now_str)
            )
            sess_id = cur.lastrowid
            log_audit(conn, "dialysis_sessions", sess_id, "INSERT", f"Scheduled hemodialysis for {patient_name} on {machine_no}", user)
            conn.commit()
            return sess_id
        finally:
            conn.close()

    @staticmethod
    def update_status(sess_id: int, status: str = "Completed", post_weight=None, user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute(
                "UPDATE dialysis_sessions SET status = ?, post_weight = COALESCE(?, post_weight) WHERE session_id = ?",
                (status, float(post_weight) if post_weight else None, sess_id)
            )
            log_audit(conn, "dialysis_sessions", sess_id, "UPDATE", f"Dialysis session updated to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 7. MATERNITY & NURSERY SERVICE
# =============================================================
class MaternityService:
    @staticmethod
    def list_records():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM maternity_nursery ORDER BY delivery_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def log_delivery(data: dict, user: str = "admin"):
        mother_uhid = data.get("mother_uhid", "").strip()
        mother_name = data.get("mother_name", "").strip()
        if not mother_uhid or not mother_name:
            raise ValidationError("Mother UHID and name are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO maternity_nursery (mother_uhid, mother_name, baby_gender, birth_weight_kg, birth_datetime, apgar_1min, apgar_5min, delivery_type, pediatrician_name, nursery_bed, status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (mother_uhid, mother_name, data.get("baby_gender", "Female"), float(data.get("birth_weight_kg", 3.0)), data.get("birth_datetime", now_str), int(data.get("apgar_1min", 8)), int(data.get("apgar_5min", 9)), data.get("delivery_type", "Normal Delivery"), data.get("pediatrician_name", "Dr. Sneha Kulkarni"), data.get("nursery_bed", "Crib-01"), "Delivered", now_str)
            )
            deliv_id = cur.lastrowid
            log_audit(conn, "maternity_nursery", deliv_id, "INSERT", f"Registered newborn delivery for mother {mother_name} ({mother_uhid})", user)
            conn.commit()
            return deliv_id
        finally:
            conn.close()

    @staticmethod
    def update_status(deliv_id: int, status: str = "Discharged", user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute("UPDATE maternity_nursery SET status = ? WHERE delivery_id = ?", (status, deliv_id))
            log_audit(conn, "maternity_nursery", deliv_id, "UPDATE", f"Maternity status updated to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 8. PHYSIOTHERAPY SERVICE
# =============================================================
class PhysiotherapyService:
    @staticmethod
    def list_sessions():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM physiotherapy_sessions ORDER BY session_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def log_session(data: dict, user: str = "admin"):
        uhid = data.get("uhid", "").strip()
        patient_name = data.get("patient_name", "").strip()
        protocol = data.get("protocol", "").strip()
        if not uhid or not patient_name or not protocol:
            raise ValidationError("UHID, patient name, and rehabilitation protocol are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO physiotherapy_sessions (uhid, patient_name, diagnosis, protocol, session_number, total_sessions, therapist_name, status, bill_id, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (uhid, patient_name, data.get("diagnosis", "Rehab Evaluation"), protocol, int(data.get("session_number", 1)), int(data.get("total_sessions", 10)), data.get("therapist_name", "Dr. Shalini Menon"), "Scheduled", data.get("bill_id"), now_str)
            )
            sess_id = cur.lastrowid
            log_audit(conn, "physiotherapy_sessions", sess_id, "INSERT", f"Scheduled PT session for {patient_name} ({uhid})", user)
            conn.commit()
            return sess_id
        finally:
            conn.close()

    @staticmethod
    def update_status(sess_id: int, status: str = "Completed", user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute("UPDATE physiotherapy_sessions SET status = ? WHERE session_id = ?", (status, sess_id))
            log_audit(conn, "physiotherapy_sessions", sess_id, "UPDATE", f"Physiotherapy session updated to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 9. HEALTH CHECKUP PACKAGES SERVICE
# =============================================================
class HealthPackageService:
    @staticmethod
    def list_packages():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM health_packages ORDER BY package_id ASC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def create_package(data: dict, user: str = "admin"):
        name = data.get("package_name", "").strip()
        code = data.get("code", "").strip().upper()
        price = data.get("price")
        if not name or not code or price is None:
            raise ValidationError("Package name, unique code, and price are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO health_packages (package_name, code, description, price, tests_included, active, created_at) "
                "VALUES (?,?,?,?,?,1,?)",
                (name, code, data.get("description", ""), float(price), data.get("tests_included", "CBC, LFT, KFT"), now_str)
            )
            pkg_id = cur.lastrowid
            log_audit(conn, "health_packages", pkg_id, "INSERT", f"Created wellness package {name} ({code})", user)
            conn.commit()
            return pkg_id
        finally:
            conn.close()

    @staticmethod
    def toggle_status(pkg_id: int, active: int = 1, user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute("UPDATE health_packages SET active = ? WHERE package_id = ?", (active, pkg_id))
            log_audit(conn, "health_packages", pkg_id, "UPDATE", f"Health package active state set to {active}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 10. VACCINATION REGISTER SERVICE
# =============================================================
class VaccinationService:
    @staticmethod
    def list_vaccinations():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM vaccination_register ORDER BY vac_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def log_vaccination(data: dict, user: str = "admin"):
        uhid = data.get("uhid", "").strip()
        patient_name = data.get("patient_name", "").strip()
        vaccine_name = data.get("vaccine_name", "").strip()
        if not uhid or not patient_name or not vaccine_name:
            raise ValidationError("UHID, patient name, and vaccine name are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO vaccination_register (uhid, patient_name, vaccine_name, dose_number, batch_number, expiry_date, administered_by, administration_date, next_due_date, status, bill_id, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (uhid, patient_name, vaccine_name, int(data.get("dose_number", 1)), data.get("batch_number", "BAT-VACC-01"), data.get("expiry_date", "2027-12-31"), user, data.get("administration_date", now_str[:10]), data.get("next_due_date"), "Administered", data.get("bill_id"), now_str)
            )
            vac_id = cur.lastrowid
            log_audit(conn, "vaccination_register", vac_id, "INSERT", f"Administered {vaccine_name} to {patient_name} ({uhid})", user)
            conn.commit()
            return vac_id
        finally:
            conn.close()

    @staticmethod
    def update_status(vac_id: int, status: str = "Administered", user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute("UPDATE vaccination_register SET status = ? WHERE vac_id = ?", (status, vac_id))
            log_audit(conn, "vaccination_register", vac_id, "UPDATE", f"Vaccination status updated to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 11. REFERRALS SERVICE
# =============================================================
class ReferralService:
    @staticmethod
    def list_referrals():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM referrals ORDER BY referral_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def create_referral(data: dict, user: str = "admin"):
        uhid = data.get("uhid", "").strip()
        patient_name = data.get("patient_name", "").strip()
        partner_hospital = data.get("partner_hospital", "").strip()
        if not uhid or not patient_name or not partner_hospital:
            raise ValidationError("UHID, patient name, and partner hospital are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO referrals (uhid, patient_name, referral_type, partner_hospital, doctor_name, specialty, clinical_reason, status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (uhid, patient_name, data.get("referral_type", "OUTBOUND"), partner_hospital, data.get("doctor_name", "Dr. Rajesh Sharma"), data.get("specialty", "Cardiology"), data.get("clinical_reason", ""), "Pending", now_str)
            )
            ref_id = cur.lastrowid
            log_audit(conn, "referrals", ref_id, "INSERT", f"Initiated referral for {patient_name} to/from {partner_hospital}", user)
            conn.commit()
            return ref_id
        finally:
            conn.close()

    @staticmethod
    def update_status(ref_id: int, status: str = "Accepted", user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute("UPDATE referrals SET status = ? WHERE referral_id = ?", (status, ref_id))
            log_audit(conn, "referrals", ref_id, "UPDATE", f"Referral status updated to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 12. PATIENT FEEDBACK & COMPLAINTS SERVICE
# =============================================================
class FeedbackService:
    @staticmethod
    def list_feedback():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM patient_feedback ORDER BY feedback_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def submit_feedback(data: dict, user: str = "patient"):
        dept = data.get("department", "").strip()
        rating = data.get("rating")
        comments = data.get("comments", "").strip()
        if not dept or rating is None or not comments:
            raise ValidationError("Department, rating (1-5), and feedback comments are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO patient_feedback (uhid, patient_name, department, rating, comments, category, status, resolution_notes, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (data.get("uhid"), data.get("patient_name", "Anonymous Patient"), dept, int(rating), comments, data.get("category", "Care Quality"), "Open", None, now_str)
            )
            fb_id = cur.lastrowid
            auto_capa_id = None
            if int(rating) <= 2:
                try:
                    from datetime import timedelta
                    due_date = (datetime.now() + timedelta(hours=48)).strftime("%Y-%m-%d")
                    cur.execute(
                        "INSERT INTO quality_incidents (incident_type, department, severity, description, reported_by, reported_at, status) "
                        "VALUES (?,?,?,?,?,?,'CAPA Initiated')",
                        (
                            "Documentation Defect",
                            dept,
                            "Moderate (Temporary Harm)",
                            f"Low Patient Feedback (#{fb_id}, {rating}/5): {comments[:250]}",
                            user,
                            now_str,
                        ),
                    )
                    inc_id = cur.lastrowid
                    cur.execute(
                        "INSERT INTO capa_actions (incident_id, root_cause, corrective_action, preventive_action, assigned_to, due_date, status) "
                        "VALUES (?,?,?,?,?,?,'Open')",
                        (
                            inc_id,
                            f"Patient rating {rating}/5 in {dept}: {comments[:160]}",
                            "48h SLA service recovery & department review",
                            "Verify corrective workflow with department head",
                            "Quality Manager",
                            due_date,
                        ),
                    )
                    auto_capa_id = cur.lastrowid
                    cur.execute("UPDATE patient_feedback SET auto_capa_id = ? WHERE feedback_id = ?", (auto_capa_id, fb_id))
                except Exception:
                    pass
            log_audit(conn, "patient_feedback", fb_id, "INSERT", f"Submitted patient feedback for {dept} with rating {rating}/5", user)
            conn.commit()
            return fb_id
        finally:
            conn.close()

    @staticmethod
    def resolve_feedback(fb_id: int, status: str = "Resolved", resolution_notes: str = "", user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute(
                "UPDATE patient_feedback SET status = ?, resolution_notes = ? WHERE feedback_id = ?",
                (status, resolution_notes, fb_id)
            )
            log_audit(conn, "patient_feedback", fb_id, "UPDATE", f"Feedback status updated to {status}: {resolution_notes}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 13. TELEMEDICINE SERVICE
# =============================================================
class TelemedicineService:
    @staticmethod
    def list_appointments():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM telemedicine_appointments ORDER BY telemed_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def book_appointment(data: dict, user: str = "admin"):
        uhid = data.get("uhid", "").strip()
        patient_name = data.get("patient_name", "").strip()
        appt_time = data.get("appointment_datetime", "").strip()
        if not uhid or not patient_name or not appt_time:
            raise ValidationError("UHID, patient name, and appointment date/time are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        room_hash = f"conf-{abs(hash(uhid + appt_time)) % 100000}"
        meet_link = f"https://telemed.apex-hospital.local/room/{room_hash}"
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO telemedicine_appointments (uhid, patient_name, doctor_id, doctor_name, appointment_datetime, platform_link, chief_complaint, status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (uhid, patient_name, data.get("doctor_id", 1), data.get("doctor_name", "Dr. Ajay Bora"), appt_time, meet_link, data.get("chief_complaint", "Virtual Consultation"), "Scheduled", now_str)
            )
            tele_id = cur.lastrowid
            log_audit(conn, "telemedicine_appointments", tele_id, "INSERT", f"Booked virtual teleconsultation for {patient_name} ({uhid})", user)
            conn.commit()
            return tele_id, meet_link
        finally:
            conn.close()

    @staticmethod
    def update_status(tele_id: int, status: str = "Completed", user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute("UPDATE telemedicine_appointments SET status = ? WHERE telemed_id = ?", (status, tele_id))
            log_audit(conn, "telemedicine_appointments", tele_id, "UPDATE", f"Telemedicine appointment updated to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 14. SECURITY GATE SERVICE
# =============================================================
class SecurityGateService:
    @staticmethod
    def list_log():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM security_gate_log ORDER BY log_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def log_entry(data: dict, user: str = "security_officer"):
        visitor_name = data.get("visitor_name", "").strip()
        badge_no = data.get("badge_no", "").strip()
        entry_gate = data.get("entry_gate", "").strip()
        if not visitor_name or not badge_no or not entry_gate:
            raise ValidationError("Visitor name, badge number, and entry gate are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO security_gate_log (visitor_name, badge_no, vehicle_no, entry_gate, purpose, patient_uhid, entry_time, exit_time, status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (visitor_name, badge_no, data.get("vehicle_no"), entry_gate, data.get("purpose", "Visitor Entry"), data.get("patient_uhid"), now_str, None, "Inside", now_str)
            )
            log_id = cur.lastrowid
            log_audit(conn, "security_gate_log", log_id, "INSERT", f"Security gate entry badge {badge_no} issued to {visitor_name}", user)
            conn.commit()
            return log_id
        finally:
            conn.close()

    @staticmethod
    def log_exit(log_id: int, status: str = "Exited", user: str = "security_officer"):
        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            conn.execute("UPDATE security_gate_log SET status = ?, exit_time = ? WHERE log_id = ?", (status, now_str if status == "Exited" else None, log_id))
            log_audit(conn, "security_gate_log", log_id, "UPDATE", f"Security badge recorded as {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 15. PHARMACY RETURNS SERVICE
# =============================================================
class PharmacyReturnService:
    @staticmethod
    def list_returns():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM pharmacy_returns ORDER BY return_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def log_return(data: dict, user: str = "pharmacist"):
        uhid = data.get("uhid", "").strip()
        medicine_name = data.get("medicine_name", "").strip()
        qty = data.get("qty_returned")
        refund = data.get("refund_amount")
        if not uhid or not medicine_name or qty is None or refund is None:
            raise ValidationError("UHID, medicine name, returned quantity, and refund credit are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO pharmacy_returns (bill_id, patient_id, uhid, medicine_name, qty_returned, refund_amount, return_reason, approved_by, status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (data.get("bill_id"), data.get("patient_id"), uhid, medicine_name, int(qty), float(refund), data.get("return_reason", "Discharge return"), user, "Approved", now_str)
            )
            ret_id = cur.lastrowid
            log_audit(conn, "pharmacy_returns", ret_id, "INSERT", f"Processed pharmacy return for {qty}x {medicine_name} (Refund INR {refund})", user)
            conn.commit()
            return ret_id
        finally:
            conn.close()

    @staticmethod
    def update_status(ret_id: int, status: str = "Approved", user: str = "pharmacist"):
        conn = get_connection()
        try:
            conn.execute("UPDATE pharmacy_returns SET status = ? WHERE return_id = ?", (status, ret_id))
            log_audit(conn, "pharmacy_returns", ret_id, "UPDATE", f"Pharmacy return status set to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 16. M&M REVIEW SERVICE
# =============================================================
class MmReviewService:
    @staticmethod
    def list_reviews():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM morbid_mortality_reviews ORDER BY review_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def log_review(data: dict, user: str = "admin"):
        uhid = data.get("uhid", "").strip()
        patient_name = data.get("patient_name", "").strip()
        primary_diag = data.get("primary_diagnosis", "").strip()
        if not uhid or not patient_name or not primary_diag:
            raise ValidationError("UHID, patient name, and primary diagnosis are required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO morbid_mortality_reviews (uhid, patient_name, death_date, department, primary_diagnosis, complication, root_cause, preventability, committee_chair, status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (uhid, patient_name, data.get("death_date", now_str[:10]), data.get("department", "Cardiology"), primary_diag, data.get("complication", ""), data.get("root_cause", ""), data.get("preventability", "Potentially Preventable"), data.get("committee_chair", "Dr. Sunita Rao"), "Under Review", now_str)
            )
            rev_id = cur.lastrowid
            log_audit(conn, "morbid_mortality_reviews", rev_id, "INSERT", f"Logged M&M review case for {patient_name} ({uhid})", user)
            conn.commit()
            return rev_id
        finally:
            conn.close()

    @staticmethod
    def update_status(rev_id: int, status: str = "Closed", user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute("UPDATE morbid_mortality_reviews SET status = ? WHERE review_id = ?", (status, rev_id))
            log_audit(conn, "morbid_mortality_reviews", rev_id, "UPDATE", f"M&M review case marked {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()


# =============================================================
# 17. FACILITY SAFETY CHECKLISTS SERVICE
# =============================================================
class SafetyChecklistService:
    @staticmethod
    def list_checklists():
        conn = get_connection()
        try:
            rows = conn.execute("SELECT * FROM facility_safety_checklists ORDER BY check_id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def log_inspection(data: dict, user: str = "admin"):
        o2_psi = data.get("o2_manifold_psi")
        if o2_psi is None:
            raise ValidationError("O2 manifold pressure reading (PSI) is required")

        now_str = datetime.now().isoformat(timespec="seconds")
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO facility_safety_checklists (inspection_date, inspector_name, o2_manifold_psi, n2o_psi, vacuum_bar, fire_extinguishers_ok, smoke_alarms_ok, emergency_exits_clear, status, remarks, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (now_str[:10], user, float(o2_psi), float(data.get("n2o_psi", 55.0)), float(data.get("vacuum_bar", -0.65)), int(data.get("fire_extinguishers_ok", 1)), int(data.get("smoke_alarms_ok", 1)), int(data.get("emergency_exits_clear", 1)), data.get("status", "Compliant"), data.get("remarks", "All safety indicators within standard limits"), now_str)
            )
            check_id = cur.lastrowid
            log_audit(conn, "facility_safety_checklists", check_id, "INSERT", f"Completed safety inspection by {user} (O2: {o2_psi} PSI)", user)
            conn.commit()
            return check_id
        finally:
            conn.close()

    @staticmethod
    def update_status(check_id: int, status: str = "Compliant", user: str = "admin"):
        conn = get_connection()
        try:
            conn.execute("UPDATE facility_safety_checklists SET status = ? WHERE check_id = ?", (status, check_id))
            log_audit(conn, "facility_safety_checklists", check_id, "UPDATE", f"Safety checklist status set to {status}", user)
            conn.commit()
            return True
        finally:
            conn.close()
