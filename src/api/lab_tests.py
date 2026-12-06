"""
lab_tests.py -- REST API Blueprint for Diagnostic Laboratory & Pathology Testing with RBAC.
"""
from flask import Blueprint, request, jsonify, session
import models.lab_test as lab_model
from auth.permissions import require_permission, require_any_permission
import config

lab_tests_bp = Blueprint("lab_tests", __name__)


@lab_tests_bp.route("/lab-tests", methods=["GET"])
@require_any_permission("diagnostics.lab.view", "diagnostics.radiology.view", "diagnostics.bloodbank.view")
def get_lab_tests():
    patient_id = request.args.get("patient_id")
    abnormal_only = request.args.get("abnormal", "0") == "1"

    if patient_id:
        try:
            p_id = int(patient_id)
            tests = lab_model.list_by_patient(p_id)
        except ValueError:
            return jsonify({"error": "Invalid patient_id"}), 400
    elif abnormal_only:
        tests = lab_model.list_abnormal()
    else:
        tests = lab_model.list_all()

    return jsonify(tests), 200


@lab_tests_bp.route("/lab-tests/<int:test_id>", methods=["GET"])
@require_any_permission("diagnostics.lab.view", "diagnostics.radiology.view", "diagnostics.bloodbank.view")
def get_lab_test(test_id):
    test = lab_model.get_by_id(test_id)
    if not test:
        return jsonify({"error": f"Lab test #{test_id} not found"}), 404
    return jsonify(test), 200


@lab_tests_bp.route("/lab-tests", methods=["POST"])
@require_permission("diagnostics.lab.order")
def order_lab_test():
    data = request.get_json() or {}
    user = session.get("username", "doctor")
    status = data.get("status", "Ordered")
    bill_id = data.get("bill_id")
    new_id = lab_model.order_test(
        patient_id=data.get("patient_id"),
        doctor_id=data.get("doctor_id"),
        test_name=data.get("test_name"),
        category=data.get("category"),
        unit=data.get("unit"),
        ref_min=data.get("ref_min"),
        ref_max=data.get("ref_max"),
        notes=data.get("notes", ""),
        performed_by=user,
        status=status,
        bill_id=bill_id
    )
    test = lab_model.get_by_id(new_id)
    return jsonify({"message": "Lab test ordered successfully", "lab_test": test}), 201


@lab_tests_bp.route("/lab-tests/<int:test_id>/status", methods=["PUT"])
@require_any_permission("diagnostics.result.enter", "diagnostics.result.verify", "diagnostics.result.release", "diagnostics.radiology.report", "diagnostics.bloodbank.manage")
def update_lab_test_status(test_id):
    data = request.get_json() or {}
    user = session.get("username", "lab_technician")
    new_status = data.get("status")
    reason = data.get("reason")
    verified_by = data.get("verified_by")
    if not new_status:
        return jsonify({"error": "Missing 'status' in request body."}), 400

    updated = lab_model.update_status(
        test_id=test_id,
        new_status=new_status,
        changed_by=user,
        reason=reason,
        validate_transition=True,
        verified_by=verified_by
    )
    return jsonify({"message": f"Status updated to {new_status}", "lab_test": updated}), 200


@lab_tests_bp.route("/lab-tests/<int:test_id>/collect", methods=["POST"])
@require_any_permission("diagnostics.result.enter", "diagnostics.result.verify", "diagnostics.result.release", "diagnostics.radiology.report", "diagnostics.bloodbank.manage")
def collect_lab_sample(test_id):
    data = request.get_json() or {}
    user = session.get("username", "phlebotomist")
    notes = data.get("notes", "")
    updated = lab_model.collect_sample(test_id=test_id, collected_by=user, notes=notes)
    return jsonify({"message": "Sample collected successfully", "lab_test": updated}), 200


@lab_tests_bp.route("/lab-tests/<int:test_id>/accept", methods=["POST"])
@require_any_permission("diagnostics.result.enter", "diagnostics.result.verify", "diagnostics.result.release")
def accept_lab_sample(test_id):
    data = request.get_json() or {}
    user = session.get("username", "lab_technician")
    notes = data.get("notes", "")
    updated = lab_model.accept_sample(test_id=test_id, accepted_by=user, notes=notes)
    return jsonify({"message": "Sample accepted in lab", "lab_test": updated}), 200


@lab_tests_bp.route("/lab-tests/<int:test_id>/verify", methods=["POST"])
@require_permission("diagnostics.result.verify")
def verify_lab_result(test_id):
    data = request.get_json() or {}
    user = session.get("username", "pathologist")
    notes = data.get("notes", "")
    updated = lab_model.verify_result(test_id=test_id, verified_by=user, notes=notes)
    return jsonify({"message": "Result verified successfully", "lab_test": updated}), 200


@lab_tests_bp.route("/lab-tests/<int:test_id>/release", methods=["POST"])
@require_permission("diagnostics.result.release")
def release_lab_result(test_id):
    data = request.get_json() or {}
    user = session.get("username", "pathologist")
    notes = data.get("notes", "")
    updated = lab_model.release_result(test_id=test_id, released_by=user, notes=notes)
    return jsonify({"message": "Result released successfully", "lab_test": updated}), 200


@lab_tests_bp.route("/lab-tests/<int:test_id>/barcode", methods=["GET"])
@require_any_permission("diagnostics.lab.view", "diagnostics.radiology.view", "diagnostics.bloodbank.view")
def get_lab_sample_barcode(test_id):
    from utils.barcode_qr import render_barcode_svg
    t = lab_model.get_by_id(test_id)
    if not t:
        return jsonify({"error": "Lab test not found"}), 404
    barcode_val = t.get("sample_barcode") or f"LAB-2026-{test_id:05d}"
    svg = render_barcode_svg(barcode_val, width=220, height=56)
    return jsonify({
        "test_id": test_id,
        "sample_barcode": barcode_val,
        "patient_name": t.get("patient_name"),
        "uhid": f"UHID-2026-{int(t.get('patient_id', 0)):04d}",
        "test_name": t.get("test_name"),
        "barcode_svg": svg,
    }), 200


@lab_tests_bp.route("/lab-tests/<int:test_id>/history", methods=["GET"])
@require_any_permission("diagnostics.lab.view", "diagnostics.radiology.view", "diagnostics.bloodbank.view")
def get_lab_test_history(test_id):
    history = lab_model.get_status_history(test_id)
    return jsonify(history), 200


@lab_tests_bp.route("/lab-tests/<int:test_id>/result", methods=["POST"])
@require_permission("diagnostics.result.enter")
def record_test_result(test_id):
    data = request.get_json() or {}
    user = session.get("username", "lab_technician")
    res_val = data.get("result_value")
    notes = data.get("notes", "")

    updated_test = lab_model.record_result(
        test_id=test_id,
        result_value=res_val,
        notes=notes,
        performed_by=user
    )
    return jsonify({
        "message": "Lab result recorded successfully",
        "lab_test": updated_test,
        "abnormal": bool(updated_test.get("abnormal_flag"))
    }), 200


@lab_tests_bp.route("/lab-tests/templates", methods=["GET"])
@require_any_permission("diagnostics.lab.view", "diagnostics.radiology.view", "diagnostics.bloodbank.view")
def get_templates():
    from database.db_manager import get_connection
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT test_name, category, unit, ref_min, ref_max, price FROM lab_test_catalog WHERE is_active = 1 ORDER BY test_name"
        ).fetchall()
    except Exception:
        rows = []
    finally:
        conn.close()

    if rows:
        templates = {
            r["test_name"]: {
                "category": r["category"],
                "unit": r["unit"],
                "ref_min": r["ref_min"],
                "ref_max": r["ref_max"],
                "price": r["price"],
            }
            for r in rows
        }
        cats = sorted(list(set(config.LAB_CATEGORIES) | {r["category"] for r in rows}))
        return jsonify({"templates": templates, "categories": cats}), 200

    return jsonify({
        "templates": config.LAB_TEST_TEMPLATES,
        "categories": config.LAB_CATEGORIES
    }), 200
