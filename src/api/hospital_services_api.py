"""
hospital_services_api.py -- REST API Blueprint for Extended Hospital Services & Clinical Specialties.
Thin controller layer: parses request, enforces RBAC, delegates business logic & data access to service layer.
Covers 17 clinical and operational specialties:
  1. Medical Records (MRD)
  2. Mortuary Register & Decedents
  3. Central Sterile Services (CSSD)
  4. Laundry and Linen
  5. Infection Control & HAI Surveillance
  6. Dialysis Scheduling & Hemodialysis
  7. Maternity, Labour & Nursery
  8. Physiotherapy Sessions & Rehabilitation
  9. Health Checkup Packages
  10. Vaccination & Immunization Register
  11. Referral Management (Inbound / Outbound)
  12. Patient Feedback & Complaints
  13. Telemedicine Appointments & Virtual Care
  14. Security Gate & Campus Access Log
  15. Pharmacy Returns & Medicine Credit
  16. Mortality & Morbidity (M&M) Review
  17. Medical Gas & Fire Safety Checklists
"""
from flask import Blueprint, request, jsonify, session
from auth.permissions import require_permission, require_any_permission
from database.db_manager import get_connection
from utils.exception_handler import ValidationError
from services.hospital_service import (
    MrdService,
    MortuaryService,
    CssdService,
    LaundryService,
    InfectionControlService,
    DialysisService,
    MaternityService,
    PhysiotherapyService,
    HealthPackageService,
    VaccinationService,
    ReferralService,
    FeedbackService,
    TelemedicineService,
    SecurityGateService,
    PharmacyReturnService,
    MmReviewService,
    SafetyChecklistService,
)

hospital_services_bp = Blueprint("hospital_services_api", __name__)


# -------------------------------------------------------------
# 1. MEDICAL RECORDS (MRD)
# -------------------------------------------------------------
@hospital_services_bp.route("/medical-records", methods=["GET"])
@hospital_services_bp.route("/mrd", methods=["GET"])
@require_permission("mrd.clinical_doc.view")
def list_medical_records():
    q = request.args.get("q", "")
    records = MrdService.list_records(q)
    return jsonify(records), 200


@hospital_services_bp.route("/medical-records", methods=["POST"])
@require_any_permission("mrd.record.index", "mrd.certificate.issue")
def create_medical_record():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        rec_id = MrdService.create_record(data, user)
        return jsonify({"message": "Medical record registered successfully", "record_id": rec_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/medical-records/<int:rec_id>/status", methods=["PUT"])
@require_permission("mrd.release.manage")
def update_medical_record_status(rec_id):
    data = request.get_json() or {}
    status = data.get("status", "").strip()
    requested_by = data.get("requested_by", "").strip()
    user = session.get("username", "admin")
    try:
        MrdService.update_status(rec_id, status, requested_by, user)
        return jsonify({"message": f"Record status updated to {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 2. MORTUARY REGISTER & DECEDENTS
# -------------------------------------------------------------
@hospital_services_bp.route("/mortuary", methods=["GET"])
@require_permission("support.mortuary.manage")
def list_mortuary_cases():
    cases = MortuaryService.list_cases()
    return jsonify(cases), 200


@hospital_services_bp.route("/mortuary", methods=["POST"])
@require_permission("support.mortuary.manage")
def admit_mortuary_case():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        case_id = MortuaryService.admit_case(data, user)
        return jsonify({"message": "Mortuary case logged", "case_id": case_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/mortuary/<int:case_id>/status", methods=["PUT"])
@require_permission("support.mortuary.manage")
def update_mortuary_status(case_id):
    data = request.get_json() or {}
    status = data.get("status", "Released")
    claimant = data.get("claimant_name", "").strip()
    id_proof = data.get("id_proof_type", "").strip()
    user = session.get("username", "admin")
    try:
        MortuaryService.update_status(case_id, status, claimant, id_proof, user)
        return jsonify({"message": f"Mortuary status updated to {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 3. CENTRAL STERILE SERVICES (CSSD)
# -------------------------------------------------------------
@hospital_services_bp.route("/cssd", methods=["GET"])
@require_permission("support.cssd.manage")
def list_cssd_cycles():
    cycles = CssdService.list_cycles()
    return jsonify(cycles), 200


@hospital_services_bp.route("/cssd", methods=["POST"])
@require_permission("support.cssd.manage")
def log_cssd_cycle():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        cycle_id = CssdService.log_cycle(data, user)
        return jsonify({"message": "CSSD sterilization cycle logged", "cycle_id": cycle_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/cssd/<int:cycle_id>/status", methods=["PUT"])
@require_permission("support.cssd.manage")
def update_cssd_cycle_status(cycle_id):
    data = request.get_json() or {}
    status = data.get("status", "Sterile - Released")
    user = session.get("username", "admin")
    try:
        CssdService.update_status(cycle_id, status, user)
        return jsonify({"message": f"Cycle status updated to {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 4. LAUNDRY & LINEN MANAGEMENT
# -------------------------------------------------------------
@hospital_services_bp.route("/laundry", methods=["GET"])
@require_permission("support.housekeeping.manage")
def list_laundry_linen():
    linen = LaundryService.list_linen()
    return jsonify(linen), 200


@hospital_services_bp.route("/laundry", methods=["POST"])
@require_permission("support.housekeeping.manage")
def log_laundry_linen():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        linen_id = LaundryService.log_linen(data, user)
        return jsonify({"message": "Linen inventory logged", "linen_id": linen_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/laundry/<int:linen_id>/status", methods=["PUT"])
@require_permission("support.housekeeping.manage")
def update_laundry_status(linen_id):
    data = request.get_json() or {}
    status = data.get("status", "In Circulation")
    clean = int(data.get("qty_clean", 0))
    soiled = int(data.get("qty_soiled", 0))
    user = session.get("username", "admin")
    try:
        LaundryService.update_status(linen_id, status, clean, soiled, user)
        return jsonify({"message": f"Linen status updated to {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 5. INFECTION CONTROL & HAI SURVEILLANCE
# -------------------------------------------------------------
@hospital_services_bp.route("/infection-control", methods=["GET"])
@require_permission("support.infection_control.manage")
def list_infection_surveillance():
    surv = InfectionControlService.list_surveillance()
    return jsonify(surv), 200


@hospital_services_bp.route("/infection-control", methods=["POST"])
@require_permission("support.infection_control.manage")
def log_infection_surveillance():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        surv_id = InfectionControlService.log_surveillance(data, user)
        return jsonify({"message": "Infection surveillance flagged", "surveillance_id": surv_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/infection-control/<int:surv_id>/status", methods=["PUT"])
@require_permission("support.infection_control.manage")
def update_infection_surveillance_status(surv_id):
    data = request.get_json() or {}
    status = data.get("status", "Resolved")
    user = session.get("username", "admin")
    try:
        InfectionControlService.update_status(surv_id, status, user)
        return jsonify({"message": f"Infection surveillance marked {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 6. DIALYSIS SESSIONS
# -------------------------------------------------------------
@hospital_services_bp.route("/dialysis", methods=["GET"])
@require_any_permission("clinical.consultation.manage", "clinical.nursing_note.create")
def list_dialysis_sessions():
    sessions = DialysisService.list_sessions()
    return jsonify(sessions), 200


@hospital_services_bp.route("/dialysis", methods=["POST"])
@require_any_permission("clinical.consultation.manage", "clinical.nursing_note.create")
def schedule_dialysis_session():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        sess_id = DialysisService.schedule_session(data, user)
        return jsonify({"message": "Dialysis session scheduled", "session_id": sess_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/dialysis/<int:sess_id>/status", methods=["PUT"])
@require_any_permission("clinical.consultation.manage", "clinical.nursing_note.create")
def update_dialysis_status(sess_id):
    data = request.get_json() or {}
    status = data.get("status", "Completed")
    post_weight = data.get("post_weight")
    user = session.get("username", "admin")
    try:
        DialysisService.update_status(sess_id, status, post_weight, user)
        return jsonify({"message": f"Dialysis session marked {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 7. MATERNITY & NURSERY REGISTER
# -------------------------------------------------------------
@hospital_services_bp.route("/maternity", methods=["GET"])
@require_any_permission("clinical.consultation.manage", "clinical.nursing_note.create")
def list_maternity_records():
    records = MaternityService.list_records()
    return jsonify(records), 200


@hospital_services_bp.route("/maternity", methods=["POST"])
@require_any_permission("clinical.consultation.manage", "clinical.nursing_note.create")
def log_delivery():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        deliv_id = MaternityService.log_delivery(data, user)
        return jsonify({"message": "Birth event registered", "delivery_id": deliv_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/maternity/<int:deliv_id>/status", methods=["PUT"])
@require_any_permission("clinical.consultation.manage", "clinical.nursing_note.create")
def update_maternity_status(deliv_id):
    data = request.get_json() or {}
    status = data.get("status", "Discharged")
    user = session.get("username", "admin")
    try:
        MaternityService.update_status(deliv_id, status, user)
        return jsonify({"message": f"Maternity record updated to {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 8. PHYSIOTHERAPY & REHABILITATION SESSIONS
# -------------------------------------------------------------
@hospital_services_bp.route("/physiotherapy", methods=["GET"])
@require_permission("support.physiotherapy.manage")
def list_physiotherapy_sessions():
    sessions = PhysiotherapyService.list_sessions()
    return jsonify(sessions), 200


@hospital_services_bp.route("/physiotherapy", methods=["POST"])
@require_permission("support.physiotherapy.manage")
def log_physiotherapy_session():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        sess_id = PhysiotherapyService.log_session(data, user)
        return jsonify({"message": "Physiotherapy session scheduled", "session_id": sess_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/physiotherapy/<int:sess_id>/status", methods=["PUT"])
@require_permission("support.physiotherapy.manage")
def update_physiotherapy_status(sess_id):
    data = request.get_json() or {}
    status = data.get("status", "Completed")
    user = session.get("username", "admin")
    try:
        PhysiotherapyService.update_status(sess_id, status, user)
        return jsonify({"message": f"Session status updated to {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 9. HEALTH CHECKUP PACKAGES
# -------------------------------------------------------------
@hospital_services_bp.route("/health-packages", methods=["GET"])
@require_any_permission("front_office.patient.register", "billing.tariff.manage", "admin.masters.manage")
def list_health_packages():
    packages = HealthPackageService.list_packages()
    return jsonify(packages), 200


@hospital_services_bp.route("/health-packages", methods=["POST"])
@require_any_permission("billing.tariff.manage", "admin.masters.manage")
def create_health_package():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        pkg_id = HealthPackageService.create_package(data, user)
        return jsonify({"message": "Health package created", "package_id": pkg_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/health-packages/<int:pkg_id>/status", methods=["PUT"])
@require_any_permission("billing.tariff.manage", "admin.masters.manage")
def toggle_health_package_status(pkg_id):
    data = request.get_json() or {}
    active = int(data.get("active", 1))
    user = session.get("username", "admin")
    try:
        HealthPackageService.toggle_status(pkg_id, active, user)
        return jsonify({"message": f"Package active state updated to {active}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/health-packages/<int:pkg_id>/eligibility", methods=["GET"])
@require_any_permission("billing.scheme_rules.manage", "billing.scheme_rules.view", "billing.invoice.create", "front_office.patient.register")
def check_health_package_eligibility(pkg_id):
    from models.billing_ext import evaluate_package_eligibility
    patient_id = request.args.get("patient_id")
    coverage_id = request.args.get("coverage_id")
    res = evaluate_package_eligibility(
        pkg_id,
        patient_id=int(patient_id) if patient_id else None,
        coverage_id=int(coverage_id) if coverage_id else None,
    )
    return jsonify(res), 200


# -------------------------------------------------------------
# 10. VACCINATION REGISTER
# -------------------------------------------------------------
@hospital_services_bp.route("/vaccination", methods=["GET"])
@require_any_permission("clinical.consultation.manage", "clinical.nursing_note.create")
def list_vaccinations():
    vaccinations = VaccinationService.list_vaccinations()
    return jsonify(vaccinations), 200


@hospital_services_bp.route("/vaccination", methods=["POST"])
@require_any_permission("clinical.consultation.manage", "clinical.nursing_note.create")
def log_vaccination():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        vac_id = VaccinationService.log_vaccination(data, user)
        return jsonify({"message": "Vaccination record logged", "vac_id": vac_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/vaccination/<int:vac_id>/status", methods=["PUT"])
@require_any_permission("clinical.consultation.manage", "clinical.nursing_note.create")
def update_vaccination_status(vac_id):
    data = request.get_json() or {}
    status = data.get("status", "Administered")
    user = session.get("username", "admin")
    try:
        VaccinationService.update_status(vac_id, status, user)
        return jsonify({"message": f"Vaccination status updated to {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 11. REFERRALS MANAGEMENT
# -------------------------------------------------------------
@hospital_services_bp.route("/referrals", methods=["GET"])
@require_any_permission("clinical.order.create", "front_office.appointment.book")
def list_referrals():
    referrals = ReferralService.list_referrals()
    return jsonify(referrals), 200


@hospital_services_bp.route("/referrals", methods=["POST"])
@require_permission("clinical.referral.create")
def create_referral():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        ref_id = ReferralService.create_referral(data, user)
        return jsonify({"message": "Referral logged successfully", "referral_id": ref_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/referrals/<int:ref_id>/status", methods=["PUT"])
@require_permission("clinical.order.create")
def update_referral_status(ref_id):
    data = request.get_json() or {}
    status = data.get("status", "Accepted")
    user = session.get("username", "admin")
    try:
        ReferralService.update_status(ref_id, status, user)
        return jsonify({"message": f"Referral status updated to {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 12. PATIENT FEEDBACK & COMPLAINTS
# -------------------------------------------------------------
@hospital_services_bp.route("/feedback", methods=["GET"])
@require_any_permission("quality.feedback.manage", "patient_portal.self.feedback")
def list_feedback():
    feedback = FeedbackService.list_feedback()
    return jsonify(feedback), 200


@hospital_services_bp.route("/feedback", methods=["POST"])
@require_any_permission("quality.feedback.manage", "patient_portal.self.feedback")
def submit_feedback():
    data = request.get_json() or {}
    user = session.get("username", "patient")
    try:
        fb_id = FeedbackService.submit_feedback(data, user)
        return jsonify({"message": "Feedback submitted successfully", "feedback_id": fb_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/feedback/<int:fb_id>/status", methods=["PUT"])
@require_permission("quality.feedback.manage")
def resolve_feedback(fb_id):
    data = request.get_json() or {}
    status = data.get("status", "Resolved")
    resolution_notes = data.get("resolution_notes", "").strip()
    user = session.get("username", "admin")
    try:
        FeedbackService.resolve_feedback(fb_id, status, resolution_notes, user)
        return jsonify({"message": f"Feedback marked {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 13. TELEMEDICINE APPOINTMENTS & VIRTUAL CONSULTATIONS
# -------------------------------------------------------------
@hospital_services_bp.route("/telemedicine", methods=["GET"])
@require_any_permission("clinical.telemedicine.consult", "clinical.summary.view")
def list_telemedicine():
    appointments = TelemedicineService.list_appointments()
    return jsonify(appointments), 200


@hospital_services_bp.route("/telemedicine", methods=["POST"])
@require_permission("clinical.telemedicine.consult")
def book_telemedicine():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        tele_id, meet_link = TelemedicineService.book_appointment(data, user)
        return jsonify({"message": "Telemedicine appointment confirmed", "telemed_id": tele_id, "link": meet_link}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/telemedicine/<int:tele_id>/status", methods=["PUT"])
@require_permission("clinical.telemedicine.consult")
def update_telemedicine_status(tele_id):
    data = request.get_json() or {}
    status = data.get("status", "Completed")
    user = session.get("username", "admin")
    try:
        TelemedicineService.update_status(tele_id, status, user)
        return jsonify({"message": f"Appointment status updated to {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 14. SECURITY GATE & CAMPUS ACCESS LOG
# -------------------------------------------------------------
@hospital_services_bp.route("/security-log", methods=["GET"])
@require_permission("support.security.manage")
def list_security_log():
    logs = SecurityGateService.list_log()
    return jsonify(logs), 200


@hospital_services_bp.route("/security-log", methods=["POST"])
@require_permission("support.security.manage")
def log_security_entry():
    data = request.get_json() or {}
    user = session.get("username", "security_officer")
    try:
        log_id = SecurityGateService.log_entry(data, user)
        return jsonify({"message": "Security entry logged", "log_id": log_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/security-log/<int:log_id>/status", methods=["PUT"])
@require_permission("support.security.manage")
def log_security_exit(log_id):
    data = request.get_json() or {}
    status = data.get("status", "Exited")
    user = session.get("username", "security_officer")
    try:
        SecurityGateService.log_exit(log_id, status, user)
        return jsonify({"message": f"Gate log marked {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 16. MORTALITY & MORBIDITY (M&M) REVIEW
# -------------------------------------------------------------
@hospital_services_bp.route("/mm-reviews", methods=["GET"])
@require_permission("quality.audit.manage")
def list_mm_reviews():
    reviews = MmReviewService.list_reviews()
    return jsonify(reviews), 200


@hospital_services_bp.route("/mm-reviews", methods=["POST"])
@require_permission("quality.audit.manage")
def log_mm_review():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        rev_id = MmReviewService.log_review(data, user)
        return jsonify({"message": "M&M clinical review case submitted", "review_id": rev_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/mm-reviews/<int:rev_id>/status", methods=["PUT"])
@require_permission("quality.audit.manage")
def update_mm_review_status(rev_id):
    data = request.get_json() or {}
    status = data.get("status", "Closed")
    user = session.get("username", "admin")
    try:
        MmReviewService.update_status(rev_id, status, user)
        return jsonify({"message": f"M&M case updated to {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 17. MEDICAL GAS & FIRE SAFETY CHECKLISTS
# -------------------------------------------------------------
@hospital_services_bp.route("/safety-checklists", methods=["GET"])
@require_any_permission("ot.checklist.manage", "quality.audit.manage")
def list_safety_checklists():
    checklists = SafetyChecklistService.list_checklists()
    return jsonify(checklists), 200


@hospital_services_bp.route("/safety-checklists", methods=["POST"])
@require_any_permission("ot.checklist.manage", "quality.audit.manage")
def log_safety_inspection():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        check_id = SafetyChecklistService.log_inspection(data, user)
        return jsonify({"message": "Facility safety inspection logged", "check_id": check_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/safety-checklists/<int:check_id>/status", methods=["PUT"])
@require_any_permission("ot.checklist.manage", "quality.audit.manage")
def update_safety_checklist_status(check_id):
    data = request.get_json() or {}
    status = data.get("status", "Compliant")
    user = session.get("username", "admin")
    try:
        SafetyChecklistService.update_status(check_id, status, user)
        return jsonify({"message": f"Checklist status marked {status}"}), 200
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


# -------------------------------------------------------------
# 18. FRONT OFFICE VISITOR PASSES (COMPATIBILITY FACADE ON SECURITY GATE LOG)
# -------------------------------------------------------------
@hospital_services_bp.route("/visitors", methods=["GET"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view", "support.security.manage")
def list_visitors():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT s.log_id, s.visitor_name, s.badge_no, s.entry_gate, s.purpose,
                   s.patient_uhid, s.entry_time, s.exit_time, s.status,
                   p.full_name AS patient_name, r.room_number
            FROM security_gate_log s
            LEFT JOIN patients p ON s.patient_uhid = p.uhid
            LEFT JOIN rooms r ON p.room_id = r.room_id
            ORDER BY s.log_id DESC
        """).fetchall()
        out = []
        for row in rows:
            raw_status = row["status"]
            ui_status = "Checked In" if raw_status == "Inside" else ("Checked Out" if raw_status == "Exited" else raw_status)
            out.append({
                "visitor_id": row["log_id"],
                "visitor_name": row["visitor_name"],
                "badge_no": row["badge_no"],
                "patient_name": row["patient_name"] or row["patient_uhid"] or "General Inquiry",
                "room_number": row["room_number"] or row["entry_gate"],
                "purpose": row["purpose"],
                "check_in_time": row["entry_time"],
                "exit_time": row["exit_time"],
                "status": ui_status,
            })
        return jsonify(out), 200
    finally:
        conn.close()


@hospital_services_bp.route("/visitors", methods=["POST"])
@require_any_permission("front_office.patient.register", "front_office.appointment.book", "front_office.visitor.manage", "support.security.manage")
def create_visitor_pass():
    from datetime import datetime
    data = request.get_json() or {}
    visitor_name = (data.get("visitor_name") or "").strip()
    phone = (data.get("phone") or "").strip()
    relation = (data.get("relation") or "Visitor").strip()
    patient_ref = (data.get("patient_uhid") or "").strip()
    patient_id = data.get("patient_id")
    user = session.get("username", "reception")

    if not visitor_name:
        return jsonify({"error": "Visitor name is required"}), 400
    if phone and (not phone.isdigit() or len(phone) != 10):
        return jsonify({"error": "Contact phone must be a 10-digit number"}), 400

    resolved_uhid = patient_ref
    conn = get_connection()
    try:
        if not resolved_uhid and patient_id:
            prow = conn.execute("SELECT uhid FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
            if prow:
                resolved_uhid = prow["uhid"]
        elif resolved_uhid:
            prow = conn.execute(
                "SELECT uhid FROM patients WHERE uhid = ? OR LOWER(full_name) LIKE LOWER(?) LIMIT 1",
                (resolved_uhid, f"%{resolved_uhid}%"),
            ).fetchone()
            if prow:
                resolved_uhid = prow["uhid"]
    finally:
        conn.close()

    badge_no = (data.get("badge_no") or "").strip() or f"VIS-{datetime.now().strftime('%H%M%S')}"
    gate = (data.get("entry_gate") or "Reception Desk").strip()
    purpose = f"{relation}" + (f" ({phone})" if phone else "")
    try:
        log_id = SecurityGateService.log_entry({
            "visitor_name": visitor_name,
            "badge_no": badge_no,
            "entry_gate": gate,
            "purpose": purpose,
            "patient_uhid": resolved_uhid or None,
        }, user=user)
        return jsonify({"message": "Visitor pass issued", "visitor_id": log_id}), 201
    except ValidationError as e:
        return jsonify({"error": str(e.message)}), 400


@hospital_services_bp.route("/visitors/<int:vis_id>/checkout", methods=["POST"])
@require_any_permission("front_office.patient.edit", "front_office.appointment.edit", "support.security.manage")
def checkout_visitor_pass(vis_id):
    user = session.get("username", "reception")
    conn = get_connection()
    try:
        row = conn.execute("SELECT log_id FROM security_gate_log WHERE log_id = ?", (vis_id,)).fetchone()
        if not row:
            return jsonify({"error": "Visitor record not found"}), 404
    finally:
        conn.close()
    SecurityGateService.log_exit(vis_id, status="Exited", user=user)
    return jsonify({"message": "Visitor checked out", "visitor_id": vis_id}), 200
