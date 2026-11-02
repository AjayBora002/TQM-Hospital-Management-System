# Testing Strategy

Testing is a core component of the assigned Q07 — Improve Data Accuracy quality goal and institutional patient safety governance.

## Testing Levels

### Unit / Module Testing
All data-access models (patient, doctor, department, opd_desk, appointment, room, staff, formulary, bill, audit) are tested independently without the GUI using a throwaway SQLite database.

### Validation & Poka-Yoke Testing
Every Q07 input constraint is tested with both valid and invalid inputs to confirm acceptance and rejection behaviour (regex, phone formatting, blood group fixed sets, allergy contraindication warnings).

### Integration & Authorization Testing
Interactions between the web API endpoints, RBAC permission matrices, department scoping (`user_departments`), and database transactions are verified end-to-end. Unauthorized access is asserted to return HTTP 403 Forbidden with security audit logging.

### Negative Testing
Invalid inputs, duplicate token issuance attempts, cross-department queue tampering, and boundary conditions are deliberately tested.

### Regression Testing
Previously fixed defects and structural refactorings are continuously retested after every code update.

### Multi-Role Browser Automation (Playwright)
Real headless Chromium browser tests exercise the web UI as each of the 16 institutional roles to verify tab visibility, DOM element constraints, and role-based action gating.

---

## Test Areas & Coverage Matrix

| Test Suite Domain | Test Scope & Quality Goal | Verification Proof |
|---|---|---|
| **Base Data Models** | Pure SQL CRUD, foreign keys, cascade constraints | `test_db.py`, `test_staff_doctor_boundaries.py` |
| **Poka-Yoke Validators** | Phone masking, dropdown restrictions, boundary assertions | `test_validators.py`, `test_patient_boundaries.py` |
| **Clinical Safety & MAR** | Pre-flight drug contraindications, triage vitals boundaries, formulary autocomplete | `test_clinical_poka_yoke.py`, `test_prescriptions_formulary.py` |
| **Department OPD Desks** | Sequential `<DEPT>-NNN` tokens, atomic uniqueness, scoping 403 checks, public display zero-PII | `test_opd_desk.py` |
| **Diagnostics & Labs** | Reference intervals, automated abnormal flags ($0/1$) | `test_lab_module.py` |
| **Institutional Identity** | Standardized `UHID-YYYY-XXXXX` zero-padding, timeline aggregation | `test_institutional_uhid.py`, `test_patient_timeline.py` |
| **Process State Machines** | Extended appointment and room state transitions | `test_extended_process_states.py`, `test_room_boundaries.py` |
| **Quality & SQC Analytics** | Shewhart c-chart mathematical limits, Six Sigma DPMO engine, audit dual-sync | `test_spc_chart.py`, `test_six_sigma.py`, `test_quality_audits.py` |
| **Multi-Role Browser E2E** | 16-role headless browser session, navigation tabs, RBAC visibility gating | `test_playwright_roles.py` |

**Total Automated Test Coverage:** **172 unit & integration tests across 32 test suites + 16-role Playwright browser automation (100% pass rate).**

---

## How to Run

### 1. Run Core Unit & Integration Test Suite
```bash
python -m unittest discover tests -p "test_[!p]*.py"
```

Expected result:
```text
Ran 172 tests in ~9.4s
OK
[+] Saved SPC Control Chart: sqc/spc_control_chart.png
[+] Saved SPC Metrics CSV: TQM/data/spc_metrics.csv
```

### 2. Run Multi-Role Playwright Browser Test Suite
```bash
python -m unittest tests/test_playwright_roles.py
```

Expected result:
```text
Ran 16 tests in ~15.2s
OK (All 16 institutional roles verified in headless Chromium)
```

---

## Smoke Test Verification Checklist

Before releasing or committing changes to production, verify:
- [x] All 172 unit and integration tests pass cleanly (`Ran 172 tests ... OK`).
- [x] Database migrations initialize without error on fresh startup.
- [x] Receptionist role can register patients and book appointments, but cannot save doctor profiles or dispense medications.
- [x] OPD Desk Attendant generates sequential tokens (`<DEPT>-NNN`) strictly within assigned department.
- [x] Public waiting display at `/display/<dept_code>` renders token numbers without patient names.
- [x] e-Prescriptions retrieve medicines from the read-only Drug Formulary and warn on allergies.
- [x] Application shell layout expands to full width with zero clipping on wide screens.
