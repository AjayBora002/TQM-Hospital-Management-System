# Testing & Verification Strategy

Testing is a core pillar of **Quality Goal Q07 — Improve Data Accuracy** and institutional patient safety governance.

## Verification Gates & Tooling
1. **RBAC Matrix Audit (`scripts/rbac_audit.py`):** Boots the Flask app on a fresh temporary SQLite DB, logs in across all **34 roles**, and probes **316 permission-protected API routes** against `ONLY_ROLES`, `REQUIRED`, and `READ_ONLY_ROLES` (`FAILURES=0`, `undeclared=0`).
2. **End-to-End Smoke & Reconciliation Gate (`scripts/smoke_check.py`):** Exercises the full OPD clinical & billing journey (registration -> slot booking -> check-in -> encounter/diagnosis/follow-up -> prescription -> lab order/collect/accept/result/verify/release -> billing/payment -> patient portal timeline), 4 negative Poka-Yoke/RBAC probes (`409` duplicate patient, `409` double booking, `403` nurse prescribing, `400` unpaid lab blocked), and normalized-table reconciliation (`payments` vs paid bills, `bill_items` vs `bills.total_amount`, `encounter_diagnoses` vs `encounters`, `follow_ups` vs `follow_up_date`).
3. **Fake-Button / Stub Scan (`scripts/stub_scan.py`):** Scans `src/static/js/` and `src/templates/` to guarantee zero `showToast`-only stub handlers.
4. **Automated Unit & Integration Suite (`tests/`):** 53 pytest suites covering validators, boundaries, RBAC matrix, SoD four-eyes approvals, normalized billing/encounter flows, lab/room/leave workflows, KPIs, and TQM SPC/Six Sigma analytics.
5. **Reproducible Evidence (`scripts/test_evidence.py`):** Runs targeted pytest verification and writes timestamped results to `docs/TEST_EVIDENCE.md`.

## Key Test Suites
- **Core Models & Boundaries:** `test_db.py`, `test_validators.py`, `test_patient_boundaries.py`, `test_appointment_boundaries.py`, `test_staff_doctor_boundaries.py`, `test_room_boundaries.py`, `test_admission_boundaries.py`, `test_triage_boundaries.py`
- **RBAC, Security & SoD:** `test_rbac_matrix.py`, `test_api_permissions_coverage.py`, `test_roles_sod_audit_phase3.py`, `test_security_task1.py`, `test_login_all_personas.py`
- **Clinical, Lab & Billing Workflows:** `test_clinical_poka_yoke.py`, `test_lab_workflow_task3.py`, `test_billing_validation.py`, `test_patient_timeline.py`, `test_opd_desk.py`, `test_real_hospital_features_phase5.py`, `test_safety_dqi_phase6.py`
- **KPIs & TQM:** `test_kpis_task5.py`, `test_six_sigma.py`, `test_spc_chart.py`, `test_tqm_services.py`
- **Browser / UX:** `test_playwright_roles.py`, `test_playwright_ux_tasks.py`, `test_ui_polish_task2.py`
