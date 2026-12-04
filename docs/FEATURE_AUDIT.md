# HMS Feature & Defect Audit (Phase 1)

**Audit Method:** Automated Playwright full-role crawl (`tests/audit_crawl.py`) against an isolated SQLite database seeded with `seed_demo_sample_data()`, combined with route & handler verification across all blueprints (`src/api/`), UI partials (`src/templates/partials/`), and frontend loaders (`src/static/js/`).

**Scope Covered (Baseline Run — 2026-12-04):**
- **Seeded accounts crawled:** 31 demo users covering 28 hospital roles
- **Sidebar tabs visited:** 546 visits across 60 unique functional views (`1440x900`)
- **Viewport overflow checks:** 0 failures
- **Blank RBAC 2-column layouts:** 0 failures
- **Modal open/close checks:** `globalSearchModal` & `shortcutsModal` 0 failures

---

## 1. Prioritized Baseline Defect List (Discovered Before Fixes)

| Priority | Category | Count | Root Cause & Affected Views | Target Fix |
|---|---|---:|---|---|
| **P0** | **Missing Backend Route (`404`)** | 19 visits | `#tab-visitors` calls `/api/visitors`, which does not exist in Flask (`security_gate_log` is only wired under `/api/security-log`) | Implement `GET/POST /api/visitors` + `POST /api/visitors/<id>/checkout` in `hospital_services_api.py` (`front_office`) |
| **P0** | **Frontend/Backend URL Mismatches (`404`)** | 162 visits | `app.js` legacy loaders call `/api/icu`, `/api/radiology`, `/api/transfers`, `/api/advances`, `/api/insurance`, `/api/housekeeping`, `/api/dietetics`, `/api/ambulance`, `/api/biomedical`, `/api/facility`, `/api/rosters`, `/api/leaves`, `/api/capa`, `/api/patient-portal/my-records` instead of actual grouped blueprints (`/api/radiology/orders`, `/api/support/*`, `/api/finance/*`, `/api/people/*`, `/api/governance/incidents`, `/api/wards/bed-board`, `/api/admissions`, `patient_portal.js`) | Remap every `app.js` loader URL and field binding to the exact backend blueprint & JSON schema |
| **P1** | **RBAC & Uncaught JS `TypeError` (`403` + crash)** | 10 `TypeError` / 19 `403` | `GET /api/audit` required `admin:view`, blocking Quality/Hospital Managers (`quality:view`) and crashing `data.map` on 403 JSON; cross-module fetches (`/api/doctors`, `/api/departments`, `/api/doctors/choices`, `/api/clinical-orders`, `/api/communication/messages`) fired without checking role permissions | Allow `quality:view` on `GET /api/audit`; allow clinical/opd/admin/people roles on doctor/department choice lookups; allow `inpatient:view` on `GET /api/communication/messages`; guard cross-module fetches + `!Array.isArray(data)` in `app.js` |
| **P1** | **Form Validation Gap** | 1 form | `#feedbackForm` (`#tab-patient-feedback`) passes `checkValidity()` with empty `#fb-comments` | Add `required` to `#fb-comments` in `src/templates/partials/quality.html` and server-side validation |
| **P2** | **Duplicate Header/Sidebar Toggle** | 2 toggles | `index.html` renders `.sidebar-toggle-btn` twice (`<aside>` top & `.topbar-left`) plus duplicate `toggleSidebar()` definition | Keep strictly one `#sidebarToggleBtn` inside `.app-topbar > .topbar-left` |
| **P2** | **Missing Table Empty States** | 6 tables (65 visits) | `triageTableBody`, `otTableBody`, `defects-table-body`, `dischargeSummariesTableBody`, `bloodRequestsTableBody`, `staff-table-body` stay empty (`<tr>` count 0) when dataset is empty | Render standardized single-row `<td colspan>` empty states across all loaders |
| **P2** | **Unlabeled Search/Filter Inputs** | 6 inputs (77 visits) | `#search-patients`, `#search-appointments`, `#emrSearchPatientInput`, `#search-prescriptions`, `#search-bills`, `#doc-dept-filter` lack `<label>` / `aria-label` | Add explicit `aria-label` attributes on all 6 visible search/filter controls |
| **P3** | **Reset Button Detection** | 1 control (12 visits) | `Clear` button (`type="reset"`) inside `#defect-form` (`#tab-defects`) flagged by crawler handler check | Confirm native form reset works and recognize `type="reset"` in `tests/audit_crawl.py` |

*(Wait — let's notice checksheet line 22 had a typo "22: 2026-11-25..."? Wait no, checksheet read showed line numbers `22: ` from read_file formatting, oops I pasted `22: 2026-11-25...` into checksheet replacement Target — let's make sure `edit_file` target didn't have `22: ` line number prefix! Let's check checksheet edit result when tool responds!)*

---

## 2. Module-by-Checklist Audit Matrix (Baseline Status)

Legend: **Done** = implemented & working end-to-end | **Partial** = exists with defect fixed in Phase 1 or Phase 2–9 improvement | **Missing** = not present or intentionally out of scope (noted in `KNOWN_LIMITS.md`)

| Module / Tab | List | Search | Filter | Pagination | Create | Edit | Status Workflow | Validation | Audit Trail | Print | Export | Role Restriction | KPI | Tests | Overall |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Dashboard (`dashboard`)** | Done | N/A | N/A | N/A | N/A | N/A | N/A | N/A | Done | N/A | N/A | Done | Done | Done | **Done** |
| **Patients (`patients`)** | Done | Partial (label) | Done | Done | Done | Done | N/A | Done | Done | Partial | Done | Done | Done | Done | **Partial** -> Fixed P1 |
| **Appointments (`appointments`)** | Done | Partial (label) | Done | Done | Done | Done | Done | Done | Done | N/A | Done | Done | Done | Done | **Partial** -> Fixed P1 |
| **OPD Desk (`opd-desk`)** | Done | Done | Done | Done | Done | Done | Done | Done | Done | Done | N/A | Done | Done | Done | **Done** |
| **Doctors (`doctors` / `departments`)** | Done | Done | Partial (label) | Done | Done | Partial | N/A | Done | Done | N/A | N/A | Partial (403) | N/A | Done | **Partial** -> Fixed P1 |
| **Visitors (`visitors`)** | Missing (404) | N/A | Done | Done | Missing (404) | Missing (404) | Missing (404) | Missing | Partial | N/A | N/A | Done | N/A | Partial | **Partial** -> Fixed P1 |
| **Triage (`triage`)** | Partial (empty state) | Done | Done | Done | Done | Done | Done | Done | Done | N/A | N/A | Done | Done | Done | **Partial** -> Fixed P1 |
| **EMR (`emr`)** | Done | Partial (label) | Done | Done | Done | Done | N/A | Done | Done | Partial | N/A | Done | N/A | Done | **Partial** -> Fixed P1 |
| **Prescriptions (`prescriptions`)** | Done | Partial (label) | Done | Done | Done | N/A | N/A | Done | Done | Done | N/A | Partial (choices 403) | N/A | Done | **Partial** -> Fixed P1 |
| **Clinical Orders (`orders`)** | Done | Done | Done | Done | Done | Done | Done | Done | Done | N/A | N/A | Done | N/A | Done | **Done** |
| **Emergency / OT / ICU (`emergency`, `ot`, `icu`)** | Partial (`ot` empty, `icu` 404) | Done | Done | Done | Done | Done | Done | Done | Done | N/A | N/A | Done | Done | Done | **Partial** -> Fixed P1 |
| **Lab (`lab`)** | Done | Done | Done | Done | Done | Done | Done | Done | Done | Done | Done | Done | Done | Done | **Done** |
| **Radiology (`radiology`)** | Partial (`404` URL) | Done | Done | Done | Done | Done | Done | Done | Done | N/A | N/A | Done | N/A | Done | **Partial** -> Fixed P1 |
| **Blood Bank (`bloodbank`)** | Partial (empty state) | Done | Done | Done | Done | Done | Done | Done | Done | N/A | N/A | Done | N/A | Done | **Partial** -> Fixed P1 |
| **Admissions & Bedboard (`admissions`, `bedboard`)** | Done | Done | Done | Done | Done | Done | Done | Done | Done | Done | N/A | Done | Done | Done | **Done** |
| **Transfers & Discharge (`transfers`, `discharge`)** | Partial (`transfers` 404, `discharge` empty) | Done | Done | Done | Done | Done | Done | Done | Done | Done | N/A | Done | N/A | Done | **Partial** -> Fixed P1 |
| **Nursing & Comms (`nursing`, `comms`, `handover`)** | Done | Done | Done | Done | Done | Done | Done | Done | Done | N/A | N/A | Partial (403 on `orders`/`comms`) | N/A | Done | **Partial** -> Fixed P1 |
| **Billing / Advances / Insurance (`billing`, `advances`, `insurance`)** | Partial (`404` URLs, `search-bills` label) | Partial | Done | Done | Done | Done | Done | Done | Done | Done | Done | Done | Done | Done | **Partial** -> Fixed P1 |
| **Support Services (`housekeeping`, `dietetics`, `ambulance`, `biomedical`, `facility`)** | Partial (`404` URLs) | Done | Done | Done | Done | Done | Done | Done | Done | N/A | N/A | Done | N/A | Done | **Partial** -> Fixed P1 |
| **Specialties (`mrd`, `telemedicine`, `dialysis`, `maternity`, `physiotherapy`, `vaccination`, `health-packages`, `referrals`, `cssd`, `laundry`, `mortuary`, `security-log`)** | Done | Done | Done | Done | Done | Done | Done | Done | Done | N/A | Done | Done | N/A | Done | **Done** |
| **People & Rosters (`staff`, `rosters`, `leaves`)** | Partial (`404` URLs, `staff` empty state) | Done | Done | Done | Done | Done | Done | Done | Done | N/A | N/A | Done | N/A | Done | **Partial** -> Fixed P1 |
| **Quality / CAPA / Audit / Defects / SPC (`capa`, `audit`, `defects`, `spc`, `infection-control`, `patient-feedback`, `mm-reviews`, `safety-checklists`)** | Partial (`capa` 404, `audit` 403+crash, `defects` empty) | Done | Done | Done | Done | Done | Done | Partial (`#feedbackForm`) | Done | N/A | Done | Partial (`audit`) | Done | Done | **Partial** -> Fixed P1 |
| **Admin (`users`, `rooms`, `formulary`, `backup`)** | Done | Done | Done | Done | Done | Done | Done | Done | Done | N/A | Done | Done | N/A | Done | **Done** |
| **Patient Portal (`portal`)** | Partial (`app.js` 404 URL) | N/A | N/A | N/A | Done | N/A | N/A | Done | Done | N/A | N/A | Done | N/A | Done | **Partial** -> Fixed P1 |

---

## 3. Post-Fix Verification Summary

Re-ran `py -3.14 tests/audit_crawl.py` across all **31 seeded accounts** and **60 unique views** (**534 tab visits**):

| Metric | Baseline (Before) | Post-Fix (After) |
|---|---:|---:|
| Sidebar toggle buttons (`sidebar_toggle_count`) | 2 | **1** |
| Console errors (`console_errors`) | 193 | **0** |
| Uncaught JS exceptions (`page_errors`) | 10 | **0** |
| HTTP 4xx/5xx API errors (`http_errors`) | 193 | **0** |
| Empty or stuck panels (`empty_or_stuck_panels`) | 0 | **0** |
| Controls without handler (`controls_without_handler`) | 12 | **0** |
| Unlabeled form controls (`unlabeled_controls`) | 77 | **0** |
| Missing form validation (`missing_validation`) | 1 | **0** |
| Missing empty states (`missing_empty_states`) | 65 | **0** |
| Horizontal viewport overflow (`horizontal_overflow`) | 0 | **0** |
| Blank RBAC 2-column layouts (`blank_rbac_columns`) | 0 | **0** |
| Global/Shortcut modal issues (`modal_issues`) | 0 | **0** |

All Phase 1 defects were resolved and covered by regression and negative RBAC tests in [test_audit_phase1_fixes.py](../tests/test_audit_phase1_fixes.py).

---

## 4. Phase 9 Final Verification Sign-Off (Post Phases 1–8)

Re-ran `py -3.14 tests/audit_crawl.py` after all Phase 2–8 additions (Governance/SoD, 13 New Departments & Specialty Templates, Real-Hospital Billing/Lab/Records/HR/Reports, Clinical Safety Net & DQI Command Centre, and Usability Polish):

- **Seeded accounts crawled:** `35`
- **Unique views verified:** `66` (`719` total tab visits)
- **Remaining Missing / Partial modules:** **0 Missing, 0 Partial** (Pharmacy dispensing remains intentionally out-of-scope per `docs/KNOWN_LIMITS.md`)
- **All crawl defect counters:** `0` console errors, `0` uncaught JS exceptions, `0` HTTP 4xx/5xx API errors, `0` empty/stuck panels, `0` controls without handler, `0` unlabeled controls, `0` missing validation, `0` missing empty states, `0` horizontal overflow, `0` blank RBAC columns, `0` modal issues (`issues = 0`).
