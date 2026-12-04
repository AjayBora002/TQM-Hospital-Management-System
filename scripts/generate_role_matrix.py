#!/usr/bin/env python3
"""
generate_role_matrix.py -- Generates docs/STAKEHOLDER_PLAN.md Role x Module
RBAC Matrix directly from src/auth/permissions.py (single source of truth).
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from auth.permissions import ALL_ROLES, ROLE_PERMISSIONS  # noqa: E402

PLAN_PATH = os.path.join(BASE_DIR, "docs", "STAKEHOLDER_PLAN.md")

ROLE_INFO_LEVEL = {
    "Hospital Owner": ("L1 (Aggregated KPIs Only)", "Board/Owner oversight: revenue, bed occupancy, dept census; zero PII"),
    "System Administrator": ("L2 / Masked L4", "Users, masters, backups, technical logs; clinical & patient PII masked unless break-glass"),
    "Hospital Manager": ("L2 / L3 Operational", "Hospital operations oversight, approvals, SLA monitoring, quality audits"),
    "Finance Admin": ("L3 Financial", "Tariff review, billing approvals, revenue ledger, TPA & advance settlement"),
    "HR Admin": ("L2 Workforce", "Staff directory, department shifts, leaves, rosters, workload review"),
    "Compliance Officer": ("L5 Audit & SoD", "Immutable hash-chained audit logs, break-glass review, SoD approvals, CAPA"),
    "Demo Evaluator": ("L1-L4 Read-Only", "Academic/product evaluation account; strictly read-only across all modules (403 on write)"),
    "Vendor Support": ("L5 Infra (Time-Limited)", "Diagnostic/backup maintenance during approved unexpired vendor support window; no PII"),
    "Doctor": ("L4 Clinical", "OPD/IPD consultations, SOAP notes, prescriptions, lab orders, referrals, EMR timeline"),
    "Nurse": ("L4 Nursing (Ward-Scoped)", "Triage vitals, NEWS2 escalation, MAR administration, shift handover"),
    "Ward Manager": ("L3 Ward Ops", "Bed allocation, transfers, housekeeping requests (ward-scoped)"),
    "Receptionist": ("L3 Front Office", "UHID registration, duplicate prevention, appointments, fee slips, visitor passes"),
    "OPD Desk Attendant": ("L3 Token Desk", "Department check-in, sequential token issue, call-next/skip/no-show"),
    "Lab Technician": ("L4 Diagnostics", "Sample accession, lab result entry, verification, release"),
    "Cashier": ("L3 Billing Desk", "Invoice creation, payments, receipts, advance deposits"),
    "Patient": ("L4 Self-Record", "Own appointments, prescriptions, diagnostic reports, bills"),
    "Quality Manager": ("L5 Quality & Q07", "Defect checksheets, SPC/Pareto analysis, CAPA, NABH audits, M&M reviews"),
    "Radiologist": ("L4 Diagnostics", "Imaging orders, scan reporting & release"),
    "OT Manager": ("L3 Surgical Suite", "OT scheduling, pre-op/WHO surgical safety checklists"),
    "Blood Bank Technician": ("L4 Diagnostics", "Donor registry, blood units, crossmatching"),
    "Housekeeping Supervisor": ("L2 Support", "Room sanitation turnarounds & biohazard cleaning checklists"),
    "Biomedical Engineer": ("L2 Equipment", "Medical equipment preventive maintenance & calibration"),
    "HR Manager": ("L2 Workforce", "Staff profiles, shifts, leave administration"),
    "Store/Inventory Manager": ("L2 Inventory", "General consumables & non-drug stores management"),
    "Insurance/TPA Desk": ("L3 Claims", "TPA pre-authorization, claims submission & tracking"),
    "Ambulance Dispatcher": ("L2 Fleet", "Emergency vehicle dispatch & trip logs"),
    "Dietitian": ("L3 Nutrition", "Inpatient clinical diet plans & allergy cross-check"),
    "MRD Officer": ("L4 Archives", "Medical records indexing, MLC tracking, certificates"),
    "Mortuary Attendant": ("L3 Mortuary", "Mortuary cold-storage & body release documentation"),
    "CSSD Technician": ("L2 Sterilization", "Autoclave batch sterilization & instrument pack tracking"),
    "Infection Control Nurse": ("L4 HAI Surveillance", "Infection surveillance, isolation protocols, audits"),
    "Physiotherapist": ("L4 Rehab", "Rehabilitation assessments & physiotherapy sessions"),
    "Security Officer": ("L2 Security", "Gate logs, visitor screening & incident escalation"),
    "Telemedicine Doctor": ("L4 Tele-Consult", "Remote consultations & digital follow-up orders"),
}


def build_matrix_markdown() -> str:
    all_modules = []
    seen = set()
    for role in ALL_ROLES:
        for m in ROLE_PERMISSIONS.get(role, {}).keys():
            if m not in seen:
                seen.add(m)
                all_modules.append(m)

    lines = []
    lines.append("## 1. Stakeholder Register & L1-L5 Classification\n")
    lines.append("| Stakeholder Role | Information Tier | Primary Operational Scope |")
    lines.append("|---|---|---|")
    for role in ALL_ROLES:
        tier, desc = ROLE_INFO_LEVEL.get(role, ("L3 Operational", "Domain module operations"))
        lines.append(f"| **{role}** | {tier} | {desc} |")

    lines.append("\n## 2. Role x Module Permission Matrix (Auto-Generated)\n")
    lines.append("> Actions key: `V` View · `C` Create · `E` Edit · `D` Delete · `A` Approve\n")
    lines.append("| Role | " + " | ".join(f"`{m}`" for m in all_modules) + " |")
    lines.append("|---|" + "|".join(["---"] * len(all_modules)) + "|")

    abbr = {"view": "V", "create": "C", "edit": "E", "delete": "D", "approve": "A"}
    for role in ALL_ROLES:
        perms = ROLE_PERMISSIONS.get(role, {})
        cells = []
        for m in all_modules:
            acts = perms.get(m, [])
            if acts:
                cells.append("".join(abbr.get(a, a[0].upper()) for a in acts))
            else:
                cells.append("-")
        lines.append(f"| **{role}** | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_plan():
    os.makedirs(os.path.dirname(PLAN_PATH), exist_ok=True)
    header = """# Stakeholder Register, Data Classification & RBAC Matrix

> Single source of truth generated by `scripts/generate_role_matrix.py` from `src/auth/permissions.py`.
> Per the Pharmacy Out-of-Scope Amendment, Pharmacy dispensing and Pharmacist roles are excluded from system scope; outpatient prescribing uses the Drug Formulary (`formulary`).

## Information Classification Model (L1-L5)

| Level | Classification | Access & Masking Rules |
|---|---|---|
| **L1** | Aggregated Operational & Financial KPIs | Hospital Owner (`GET /api/owner/summary`), Board KPI tiles. Strictly zero patient-identifiable fields (`full_name`, `phone`, `aadhaar`, clinical text excluded). |
| **L2** | Facility, Department & Workforce Metadata | Departments, room masters, staff rosters, equipment, general stores. Read-only (`view`) vs Department/Ward manager (`is_incharge`) scoping. |
| **L3** | Front-Office, Billing & Financial Transactions | Patient demographics, appointments, OPD queue, tariffs, invoices, TPA claims. Masked for `System Administrator` unless Break-Glass is active. |
| **L4** | Sensitive Clinical EMR & Diagnostic Records | Clinical notes, allergies, vitals, lab/imaging reports, ICU/OT logs. Accessible strictly to Treating Clinical Staff; zero clinical editing by System Administrator (`403`). |
| **L5** | Governance, Security & Immutable Audit Logs | SHA-256 hash-chained `audit_log` (SQLite trigger-locked), `pending_approvals` (Four-Eyes SoD), `break_glass_logs`, and time-limited `vendor_support_sessions`. |

## Four-Eyes Separation of Duties (SoD) Rules

1. **No Self-Approval & No Same-Role Approval**: Approving any queued `pending_approvals` item checks `requested_by != approver` AND `requester_role != approver_role`, returning HTTP `403` (`SELF_APPROVAL_FORBIDDEN`) and logging `FORBIDDEN_ACCESS` on violation.
2. **Sensitive Queued Operations**:
   - `CREATE_SYSADMIN`: Creating a `System Administrator` user requires approval by a different role (`Compliance Officer` or `Hospital Manager`).
   - `UPDATE_TARIFF`: Updating `service_tariffs` requires second-role approval (`Finance Admin` / `Hospital Manager`).
   - `RESTORE_BACKUP`: Triggering snapshot restore requires second-role approval (`Compliance Officer` / `Hospital Manager`).
   - `BILL_REFUND` & `BILL_DISCOUNT`: Refunds and invoice discounts above threshold require `Finance Admin` / `Hospital Manager` approval.
3. **Demo Evaluator & Vendor Support Guards**:
   - `Demo Evaluator` is enabled strictly in `HMS_DEMO_MODE=1`; every mutating HTTP method (`POST`/`PUT`/`PATCH`/`DELETE`, excluding login/logout) is rejected `403` (`EVALUATOR_READ_ONLY`) and audited.
   - `Vendor Support` API access is rejected `403` unless an unrevoked, unexpired `vendor_support_sessions` row exists.

<!-- MATRIX_START -->
"""
    footer = """
<!-- MATRIX_END -->
"""
    with open(PLAN_PATH, "w", encoding="utf-8") as f:
        f.write(header + build_matrix_markdown() + footer)
    print(f"Generated {PLAN_PATH} covering {len(ALL_ROLES)} roles.")


if __name__ == "__main__":
    write_plan()
