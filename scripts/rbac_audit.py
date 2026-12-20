#!/usr/bin/env python3
"""
scripts/rbac_audit.py - fast, token-free RBAC audit for the HMS project.

Loads the real Flask app on a throw-away database, reads the permission each API
route declares (decorator attributes _required_permission / _required_any_permissions)
and checks what every role can really do against the EXPECT tables below.

  py -3.14 scripts/rbac_audit.py                 # full audit, exit code 1 on any failure
  py -3.14 scripts/rbac_audit.py --role Nurse    # list everything a role can WRITE
  py -3.14 scripts/rbac_audit.py --csv out.csv   # role x route matrix

Edit the EXPECT tables if you disagree with a rule. Patterns are "METHOD /path"
(ids written as *, METHOD may be *), matched with fnmatch, path without the /api prefix.
"""
import argparse
import csv
import fnmatch
import os
import re
import sys
import tempfile
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="rbac_audit_")
os.environ["HMS_DB_PATH"] = os.path.join(_tmp, "audit.db")
os.environ["HMS_DEMO_MODE"] = "1"
sys.path.insert(0, os.path.join(ROOT, "src"))

# ----------------------------------------------------------------------------------
# EXPECT tables
# ----------------------------------------------------------------------------------
# Only these roles may call the route. Any other role that can is a FAILURE.
ONLY_ROLES = {
    # patient safety / data integrity
    "DELETE /patients/*": set(),                       # nobody hard-deletes a patient
    "POST /patients/*/deactivate": {"Hospital Administrator", "System Administrator"},
    "POST /patients/*/break-glass": {"Doctor", "System Administrator"},
    "POST /dqi/merge-patients*": {"Quality Manager", "System Administrator"},
    "POST /patients": {"Receptionist"},
    "DELETE /appointments/*": set(),                   # cancel with a reason, never delete
    # front office / queue
    "POST /opd-queue/token": {"Receptionist", "OPD Desk Attendant"},
    "POST /health-packages": {"Finance Admin", "Hospital Administrator", "System Administrator"},
    "POST /referrals": {"Doctor", "Telemedicine Doctor"},
    "GET /follow-ups": {"Doctor", "Telemedicine Doctor", "Receptionist", "OPD Desk Attendant"},
    "PUT /follow-ups/*/status": {"Doctor", "Telemedicine Doctor", "Receptionist", "OPD Desk Attendant"},
    # clinical orders and records
    "POST /radiology/orders": {"Doctor", "Telemedicine Doctor"},
    "* /radiology/orders/*/report": {"Radiologist"},
    "POST /lab-tests": {"Doctor", "Telemedicine Doctor"},
    "POST /lab-tests/*/accept": {"Lab Technician"},
    "POST /emergency": {"Doctor", "Nurse", "Receptionist"},
    "POST /certificates": {"Doctor", "Telemedicine Doctor", "MRD Officer"},
    "POST /mlc": {"Doctor", "MRD Officer"},
    "POST /ot/schedules": {"OT Manager", "Doctor"},
    "PUT /ot/schedules/*/checklist": {"OT Manager", "Doctor", "Nurse"},
    "POST /blood-bank/donors": {"Blood Bank Technician"},
    "* /blood-bank/requests/*/crossmatch": {"Blood Bank Technician"},
    "POST /blood-bank/requests": {"Doctor", "Nurse", "Blood Bank Technician"},
    "POST /communication/broadcast-vitals-alert": {"Doctor", "Telemedicine Doctor", "Nurse"},
    # inpatient / infrastructure
    "POST /admissions": {"Doctor", "Ward Manager", "Hospital Administrator"},
    "POST /admissions/*/discharge": {"Doctor", "Ward Manager", "Hospital Administrator"},
    "POST /rooms": {"System Administrator", "Hospital Administrator"},
    "DELETE /rooms/*": {"System Administrator", "Hospital Administrator"},
    "* /wards/*/incharge": {"System Administrator", "Hospital Administrator"},
    # finance
    "POST /bills/day-end": {"Cashier", "Finance Admin"},
    "POST /finance/advance-deposits": {"Cashier", "Finance Admin"},
    "POST /bills/accrue-ipd": {"Cashier", "Finance Admin"},
    "POST /bills/*/refund-request": {"Cashier", "Finance Admin"},
    "POST /bills/*/discount-request": {"Cashier", "Finance Admin"},
    "POST /finance/insurance-claims": {"Insurance/TPA Desk", "Finance Admin"},
    "PUT /finance/insurance-claims/*/settle": {"Insurance/TPA Desk", "Finance Admin"},
    "POST /bills/consultation-fee": {"Receptionist", "Cashier"},
    "POST /bills/*/payments": {"Cashier", "Finance Admin"},
    "POST /patients/*/coverages": {"Receptionist", "Cashier", "Insurance/TPA Desk"},
    "PUT /coverages/*": {"Receptionist", "Cashier", "Insurance/TPA Desk"},
    "POST /coverages/*/verify": {"Insurance/TPA Desk"},
    "POST /bills/*/discount": {"Cashier", "Hospital Manager", "Finance Admin"},
    "PUT /discount-rules/*": {"Finance Admin"},
    "POST /gst-rules": {"Finance Admin"},
    "PUT /gst-rules/*": {"Finance Admin"},
    "PUT /hospital-profile/tax": {"Finance Admin"},
    # admin & integrity extensions
    "GET /quality-goals": {"Hospital Administrator", "Quality Manager", "System Administrator", "Hospital Manager", "Hospital Owner"},
    "GET /quality-goals/*": {"Hospital Administrator", "Quality Manager", "System Administrator", "Hospital Manager", "Hospital Owner"},
    "POST /quality-goals": {"Hospital Administrator", "Quality Manager"},
    "PUT /quality-goals/*": {"Hospital Administrator", "Quality Manager"},
    "GET /licences": {"Hospital Administrator", "System Administrator", "Compliance Officer", "Quality Manager", "Hospital Owner"},
    "GET /licences/alerts": {"Hospital Administrator", "System Administrator", "Compliance Officer", "Quality Manager", "Hospital Owner"},
    "POST /licences": {"Hospital Administrator", "System Administrator"},
    "PUT /licences/*": {"Hospital Administrator", "System Administrator"},
    "POST /licences/*/renew": {"Hospital Administrator", "System Administrator"},
    "POST /licences/*/document": {"Hospital Administrator", "System Administrator"},
    "GET /equipment": {"Biomedical Engineer", "Ward Manager", "OT Manager", "Hospital Manager", "Quality Manager", "Compliance Officer"},
    "GET /equipment/alerts": {"Biomedical Engineer", "Ward Manager", "OT Manager", "Hospital Manager", "Quality Manager", "Compliance Officer"},
    "GET /equipment/*": {"Biomedical Engineer", "Ward Manager", "OT Manager", "Hospital Manager", "Quality Manager", "Compliance Officer"},
    "POST /equipment": {"Biomedical Engineer"},
    "PUT /equipment/*": {"Biomedical Engineer"},
    "PUT /equipment/*/status": {"Biomedical Engineer"},
    "POST /equipment/*/maintenance": {"Biomedical Engineer"},
    "POST /equipment/*/calibrate": {"Biomedical Engineer"},
    # equipment lifecycle & movement
    "GET /equipment-flow/locations": {"Store/Inventory Manager", "Biomedical Engineer", "Hospital Administrator", "Nurse", "Ward Manager", "OT Manager", "Hospital Manager", "Quality Manager", "Compliance Officer"},
    "GET /equipment-flow/pos": {"Store/Inventory Manager", "Biomedical Engineer", "Hospital Administrator", "Ward Manager", "OT Manager", "Hospital Manager", "Quality Manager", "Compliance Officer"},
    "POST /equipment-flow/pos": {"Store/Inventory Manager", "Biomedical Engineer", "Hospital Administrator"},
    "POST /equipment-flow/pos/*/receive": {"Store/Inventory Manager", "Biomedical Engineer", "Hospital Administrator"},
    "POST /equipment-flow/*/commission": {"Biomedical Engineer"},
    "POST /equipment-flow/issue": {"Nurse", "Ward Manager", "OT Manager", "Biomedical Engineer", "Store/Inventory Manager"},
    "POST /equipment-flow/return": {"Nurse", "Ward Manager", "OT Manager", "Biomedical Engineer", "Store/Inventory Manager"},
    "POST /equipment-flow/transfer": {"Nurse", "Ward Manager", "OT Manager", "Biomedical Engineer", "Store/Inventory Manager"},
    "GET /equipment-flow/stock": {"Store/Inventory Manager", "Biomedical Engineer", "Hospital Administrator", "Ward Manager", "OT Manager", "Hospital Manager", "Quality Manager", "Compliance Officer"},
    "GET /equipment-flow/desk/available": {"Nurse", "Ward Manager", "OT Manager", "Biomedical Engineer", "Store/Inventory Manager"},
    "GET /equipment-flow/open-issues": {"Nurse", "Ward Manager", "OT Manager", "Biomedical Engineer", "Store/Inventory Manager", "Hospital Manager", "Quality Manager", "Compliance Officer"},
    "GET /equipment-flow/*/timeline": {"Store/Inventory Manager", "Biomedical Engineer", "Hospital Administrator", "Ward Manager", "OT Manager", "Hospital Manager", "Quality Manager", "Compliance Officer"},
    "GET /equipment-flow/lifecycle-alerts": {"Store/Inventory Manager", "Biomedical Engineer", "Hospital Administrator", "Nurse", "Ward Manager", "OT Manager", "Hospital Manager", "Quality Manager", "Compliance Officer"},
    # billing policy & licence additions
    "GET /health-packages/*/eligibility": {"Finance Admin", "Insurance/TPA Desk", "Cashier", "Receptionist", "Hospital Administrator"},
    "GET /settings/discounts": {"Finance Admin", "Hospital Administrator", "Hospital Manager", "Cashier", "Receptionist", "Insurance/TPA Desk", "Demo Evaluator"},
    "PUT /settings/discounts": {"Finance Admin", "Hospital Administrator"},
    "GET /gst-policy": {"Finance Admin", "Cashier", "Receptionist", "Insurance/TPA Desk", "Hospital Administrator", "Hospital Manager", "Demo Evaluator"},
    "GET /scheme-rules": {"Finance Admin", "Insurance/TPA Desk", "Cashier", "Receptionist"},
    "POST /scheme-rules": {"Finance Admin", "Insurance/TPA Desk"},
    "PUT /scheme-rules/*": {"Finance Admin", "Insurance/TPA Desk"},
    "GET /licences/*/document": {"Hospital Administrator", "System Administrator", "Compliance Officer", "Quality Manager", "Hospital Owner"},
    "GET /licences/inspection-pack": {"Hospital Administrator", "System Administrator", "Compliance Officer", "Quality Manager", "Hospital Owner"},
    # insurance at billing & claim tracking
    "POST /bills/preview-coverage": {"Cashier", "Finance Admin", "Receptionist", "Insurance/TPA Desk", "Hospital Administrator", "Hospital Manager", "Demo Evaluator"},
    "GET /settings/billing-policy": {"Finance Admin", "Cashier", "Insurance/TPA Desk", "Receptionist", "Hospital Administrator", "Hospital Manager", "Demo Evaluator"},
    "PUT /settings/billing-policy": {"Finance Admin"},
    "PUT /finance/insurance-claims/*/checklist": {"Insurance/TPA Desk", "Finance Admin"},
    "PUT /finance/insurance-claims/*/transition": {"Insurance/TPA Desk", "Finance Admin"},
    "PUT /finance/insurance-claims/*/record-settlement": {"Insurance/TPA Desk", "Finance Admin"},
    "GET /finance/insurance-claims/*/history": {"Cashier", "Finance Admin", "Insurance/TPA Desk", "Receptionist", "Demo Evaluator"},
    "GET /finance/insurance-receivables": {"Cashier", "Finance Admin", "Insurance/TPA Desk", "Receptionist", "Demo Evaluator"},
    "GET /finance/insurance-receivables/export": {"Cashier", "Finance Admin", "Insurance/TPA Desk", "Receptionist", "Demo Evaluator"},
    "GET /coverages": {"Receptionist", "Cashier", "Insurance/TPA Desk"},
    # missing-dose, discharge summary approval & IT downtime
    "GET /nursing/mar/missing-doses": {"Nurse", "Ward Manager", "OT Manager", "Doctor", "Telemedicine Doctor", "Hospital Manager", "Quality Manager", "Demo Evaluator", "Dietitian", "Hospital Administrator", "Infection Control Nurse"},
    "POST /admissions/*/approve-discharge-summary": {"Doctor", "Telemedicine Doctor"},
    "GET /system/downtime": {"System Administrator", "Hospital Administrator", "Hospital Manager", "Compliance Officer", "Quality Manager", "Hospital Owner", "Demo Evaluator", "Finance Admin", "Vendor Support"},
    "POST /system/downtime": {"System Administrator", "Hospital Administrator"},
    "PUT /system/downtime/*/resolve": {"System Administrator", "Hospital Administrator"},
    # support services: one owner per domain
    "POST /support/ambulance-trips": {"Ambulance Dispatcher"},
    "POST /support/biomedical": {"Biomedical Engineer"},
    "POST /support/diet-orders": {"Dietitian", "Doctor", "Nurse"},
    "POST /support/facility-tickets": {"Housekeeping Supervisor", "Biomedical Engineer", "Ward Manager", "Nurse"},
    "POST /support/housekeeping": {"Housekeeping Supervisor", "Ward Manager", "Nurse", "Infection Control Nurse"},
    "PUT /support/housekeeping/*/complete": {"Housekeeping Supervisor"},
    "POST /inventory/items": {"Store/Inventory Manager"},
    "POST /inventory/issue-ward": {"Store/Inventory Manager", "Housekeeping Supervisor", "Ward Manager"},
}

# The role MUST be able to call at least one route matching each pattern (core tasks).
REQUIRED = {
    "Receptionist": ["POST /patients", "PUT /patients/*", "POST /appointments", "PUT /appointments/*/status",
                     "POST /visitors", "POST /opd-desk/check-in", "POST /opd-queue/token", "POST /bills/consultation-fee"],
    "OPD Desk Attendant": ["POST /opd-desk/check-in", "POST /opd-desk/call-next", "* /opd-desk/*/status", "POST /patients/*/vitals"],
    "OT Manager": ["POST /ot/schedules", "PUT /ot/schedules/*/checklist"],
    "Nurse": ["* /nursing/mar/*/administer", "POST /patients/*/vitals", "POST /shift-handover",
              "POST /support/housekeeping", "POST /support/diet-orders", "GET /nurse-assignments/mine"],
    "Doctor": ["POST /prescriptions", "POST /clinical-orders", "POST /lab-tests", "POST /radiology/orders",
               "POST /admissions", "POST /patients/*/discharge", "GET /care-team/mine"],
    "Telemedicine Doctor": ["POST /prescriptions", "POST /clinical-orders"],
    "Lab Technician": ["* /lab-tests/*/collect", "* /lab-tests/*/result", "* /lab-tests/*/verify", "* /lab-tests/*/release"],
    "Radiologist": ["* /radiology/orders/*/report"],
    "Blood Bank Technician": ["POST /blood-bank/donors", "* /blood-bank/requests/*/crossmatch"],
    "Cashier": ["POST /bills", "PUT /bills/*/status", "POST /finance/advance-deposits", "POST /bills/day-end",
                "POST /bills/*/refund-request"],
    "Insurance/TPA Desk": ["POST /finance/insurance-claims", "PUT /finance/insurance-claims/*/settle"],
    "MRD Officer": ["POST /certificates", "* /medical-records/*/status"],
    "Ward Manager": ["POST /admissions", "PUT /wards/beds/*/status", "POST /support/housekeeping"],
    "Hospital Administrator": ["POST /nurse-assignments", "POST /patients/*/deactivate", "POST /rooms"],
    "HR Admin": ["POST /nurse-assignments"],
    "Quality Manager": ["POST /dqi/merge-patients"],
    "Hospital Manager": ["* /approvals/*/approve"],
    "Housekeeping Supervisor": ["POST /support/housekeeping", "PUT /support/housekeeping/*/complete"],
    "Biomedical Engineer": ["POST /support/biomedical"],
    "Ambulance Dispatcher": ["POST /support/ambulance-trips"],
    "Dietitian": ["POST /support/diet-orders"],
    "Store/Inventory Manager": ["POST /inventory/items", "POST /inventory/issue-ward"],
    "Patient": ["POST /appointments", "POST /feedback", "POST /patient-portal/appointments/*/cancel",
                "POST /patient-portal/appointments/*/reschedule", "POST /patient-portal/bills/*/pay"],
}

# These roles may not change anything except these harmless calls.
READ_ONLY_ROLES = {"Demo Evaluator", "Hospital Owner"}
READ_ONLY_OK = ["POST /appointments/check-conflict", "POST /triage/evaluate", "POST /patients/*/allergy-check",
                "POST /bills/preview-coverage",
                "* /notifications/*/read", "* /communication/messages/*/read", "POST /system/backups/*/verify"]

PUBLIC_OK = {"/auth/*", "/display-data/*", "/healthz", "/setup"}   # routes allowed to have no permission


def norm_path(rule):
    p = rule[4:] if rule.startswith("/api") else rule
    return re.sub(r"<[^>]+>", "*", p)


def match(pattern, method, path):
    pm, pp = pattern.split(" ", 1)
    return (pm == "*" or pm == method) and fnmatch.fnmatch(path, pp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role")
    ap.add_argument("--csv")
    args = ap.parse_args()

    from database import db_manager
    db_manager._hash_pw = lambda pw: "audit-hash"
    db_manager.init_db()
    import web_app
    app = getattr(web_app, "app", None) or web_app.create_app()
    from auth import permissions as P

    routes, undeclared = [], []
    for rule in app.url_map.iter_rules():
        if rule.endpoint == "static" or not rule.rule.startswith("/api"):
            continue
        fn = app.view_functions[rule.endpoint]
        perms = getattr(fn, "_required_any_permissions", None) or (
            [fn._required_permission] if getattr(fn, "_required_permission", None) else [])
        path = norm_path(rule.rule)
        methods = sorted(m for m in rule.methods if m not in ("HEAD", "OPTIONS"))
        if not perms:
            if not any(fnmatch.fnmatch(path, pub) for pub in PUBLIC_OK):
                undeclared.append(f"{','.join(methods)} {path}")
            continue
        routes.append((path, methods, perms))

    def allowed(role, perms):
        for mod, act in perms:
            if P.has_permission(role, mod, act):
                return True
        return False

    roles = sorted(P.ROLE_FINE_PERMISSIONS)
    can = {r: [(p, m) for p, ms, perms in routes for m in ms if allowed(r, perms)] for r in roles}

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["route"] + roles)
            for p, ms, perms in sorted(routes):
                for m in ms:
                    w.writerow([f"{m} {p}"] + ["Y" if allowed(r, perms) else "" for r in roles])
        print("matrix written to", args.csv)

    if args.role:
        r = P.normalize_role(args.role)
        print(f"{r}: {len(can[r])} allowed routes; WRITE routes:")
        for p, m in sorted(can[r]):
            if m != "GET":
                print(f"  {m:6s} {p}")
        return 0

    fails = defaultdict(list)

    for pat, ok_roles in ONLY_ROLES.items():
        for r in roles:
            if r in ok_roles:
                continue
            hit = [f"{m} {p}" for p, m in can[r] if match(pat, m, p)]
            if hit:
                fails[r].append(f"EXTRA   {hit[0]}  (only {sorted(ok_roles) or 'nobody'} may)")

    for r, pats in REQUIRED.items():
        for pat in pats:
            exists = [(p, m) for p, ms, _ in routes for m in ms if match(pat, m, p)]
            if not exists:
                fails[r].append(f"NOROUTE {pat}  (route does not exist yet)")
            elif not any((p, m) in set(can[r]) for p, m in exists):
                fails[r].append(f"MISSING {pat}  (route exists but role cannot call it)")

    for r in READ_ONLY_ROLES:
        for p, m in can.get(r, []):
            if m != "GET" and not any(match(ok, m, p) for ok in READ_ONLY_OK):
                fails[r].append(f"WRITE   {m} {p}  (read-only role)")

    conn = db_manager.get_connection()
    have = {P.normalize_role(x[0]) for x in conn.execute("SELECT role FROM users")}
    conn.close()
    for r in roles:
        if r not in have:
            fails[r].append("NOLOGIN no demo login exists for this role")
    for r in set(P.ALL_ROLES) ^ set(P.ROLE_FINE_PERMISSIONS):
        fails["(config)"].append(f"ALL_ROLES and ROLE_FINE_PERMISSIONS disagree on '{r}'")
    for u in undeclared:
        fails["(routes)"].append(f"UNDECLARED {u}")

    total = sum(len(v) for v in fails.values())
    for r in sorted(fails):
        print(f"\n{r}  ({len(fails[r])})")
        for line in fails[r]:
            print("  " + line)
    print(f"\nroles={len(roles)} api_routes_with_permission={len(routes)} "
          f"undeclared={len(undeclared)} FAILURES={total}")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
