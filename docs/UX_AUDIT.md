# Apex HMS — Phase 1 Usability & Cleanliness Audit

**Baseline Audit Date:** 2026-12-02  
**Viewport Audited:** `1440×900` Desktop across 62 views (`screenshots/ux_audit/*.png` & [`screenshots/ux_audit/_metrics.json`](../screenshots/ux_audit/_metrics.json))  
**Test Suite Baseline:** `py -3.14 -m unittest discover tests -p "test_[!p]*.py"` -> **221 passed (OK)**

---

## 1. Executive Summary of Core Problems Observed at 1440px

Inspecting all 62 rendered views at `1440px` (`screenshots/ux_audit/`) surfaced five systemic friction patterns that force first-time users (faculty evaluators, receptionists, clinicians) to hunt, scroll horizontally, or read technical jargon:

1. **Navigation Clutter & Technical Jargon**
   - Sidebar shows **all groups expanded by default**, with `Clinical Care` rendering **15 items** and `Support Services` rendering **9 items** (far above a scannable 7-item cap).
   - No **"My tasks"** quick-action pin for a role's top 3 jobs, and no **"Recent"** history in the global search (`Search Patient, UHID...`) modal.
   - Menu labels expose developer/TQM jargon (`Patients & UHID`, `Invoices & Billing`, `Laboratory LIS`, `EMR & SOAP Notes`, `Doctors Directory`) instead of plain clinical terms (`Patients`, `Bills`, `Lab`, `EMR`, `Doctors`).
   - Breadcrumbs in `.app-topbar` wrap onto two vertical lines (`Front\nOffice`, `Clinical\nCare`) and steal topbar alignment.
2. **Dense, Unstructured Forms with Jargon Labels**
   - `patients`: **8 stacked fields** with internal TQM tags (`Gender (Q07 Dropdown) *`, `Blood Group (Q07 Dropdown) *`, `Phone Number (Q07 Masking) *`, `Known Drug Allergies (Clinical Poka-Yoke) *`), zero progressive collapse for optional address/room, no Enter-to-next / `Ctrl+Enter`, and toast-only feedback that doesn't prompt the next clinical step (`Book an appointment?`).
   - `appointments`: **5 fields** (`Q07 Auto-Complete`, `Q07 Dropdown`), empty default date instead of today's date, `Free Slots` tucked beside the time picker, and no inline contextual guidance.
   - `billing`: **6 fields** with `Q07` labels stacked on the left; `Save`/`Generate Bill` scrolls off on shorter screens (no sticky form footer).
3. **Wide Tables Cutting Off Action Buttons at 1440px**
   - `patients` (**9 cols**), `billing` (**9 cols**), `prescriptions` (**10 cols**), `lab` (**9 cols**), `admissions` (**9 cols**): On `1440px`, the fixed `380px` left form + `224px` sidebar leaves `~780px` for `.table-card`, so the rightmost **`Actions` column is pushed off-screen into horizontal scroll** in `patients.png` and `billing.png`!
   - Missing sticky filter bars (`status`, `date`, `Clear filters`, live result count), missing `Columns` visibility toggle, missing row-click detail drawer (`Back to list` + actions), and misleading defaults (e.g., `lab.png` displays `"Pathologist Verified"` for `Ordered` / `Billing Pending` rows when `verified_by` is null).
4. **Overcrowded Multi-Panel Pages & Excessive Dashboard Tiles**
   - `dashboard.png`: Admin dashboard renders **11 stat cards** above the fold (`5 + 5 + 1` orphan tile) beneath a banner card containing **4 nested action cards** (card-in-card nesting). Role dashboards include multi-clause paragraphs in subtitles and up to 5 tiles.
   - `opd-desk.png`: Top header buttons wrap below the subtitle; `Active Department Summary` nests 3 stat cards + an info card + a refresh button inside a form card (**3 nested cards**); left/right cards + bottom queue table stack 4 distinct panels.
   - `nursing.png`: **3 separate table headers/panels**, emoji leaked back into button text (`🔄 Refresh Station`, `🩺 Record Inpatient Vitals`), and dead JS function references (`ReferenceError: loadNursingData is not defined`, `loadBedBoard is not defined`, `loadCommsData is not defined`, `loadDepartments is not defined`).
   - `emr.png`: Missing page title/subtitle header and missing action button in the empty state.
5. **Missing Feedback, Contextual Safety & First-Run Orientation**
   - Destructive confirmations use generic wording instead of naming the record (`Cancel appointment for Rohan Sharma at 10:30?`) and offer zero **8-second Undo**.
   - Missing dismissible first-run hints on role landing pages and no per-page `?` 5-line plain-language guide drawer.
   - Several sub-routes (`/api/visitors`, `/api/triage`, `/api/icu`, `/api/radiology`, `/api/transfers`, `/api/advances`, `/api/insurance`, `/api/capa`, etc.) emit unhandled `404` responses without clear recovery messaging.

---

## 2. Six-Role Core Task Audit (Before vs. Target / Measured After)

> **Click counting definition:** Every user pointer interaction from the role's landing screen required to complete the end-to-end task (`nav click` + `input focus/selection` + `dropdown/date/slot click` + `submit click` + `confirm modal click` where required). Field count counts visible form controls interacted with or exposed simultaneously.

| Role | # | Core Task | Landing Page | Visible Fields (Before) | Clicks (Before) | Friction Found | Clicks (After) | Fields Shown First (After) |
|---|---|---|---|---:|---:|---|---:|---:|
| **Receptionist** | 1 | Register a new patient | `#patients` | 8 | 10 | All 8 fields exposed (`Q07` jargon), no progressive collapse, toast gives no next-step link | **4** | 4 required (`More details` collapsed) |
| **Receptionist** | 2 | Book an appointment (check free slot + submit) | `#patients` | 5 | 8 | Must open Appointments group, search patient, select doctor, pick date (no default today), click `Free Slots`, pick slot, click `Book Appointment` | **4** | 4 required (`Date` defaults to today) |
| **Receptionist** | 3 | Find & edit/view a patient record | `#patients` | 9 cols | 5+ (scroll) | `Actions` column clipped horizontally at 1440px; no row-click drawer or Recent history | **2** | 6 default cols + Slide-Over Drawer |
| **OPD Desk Attendant** | 1 | Search patient & issue sequential token (`Check in`) | `#opd-desk` | 2 + nested cards | 6 | Must focus search, click Search, change priority, click `Issue Token` inside search box | **3** | Flat single Check-in strip |
| **OPD Desk Attendant** | 2 | Call next waiting patient in queue | `#opd-desk` | — | 2 | Header CTA wrapped under subtitle instead of top-right; nested summary cards distract | **1** | 1 top-right primary CTA |
| **OPD Desk Attendant** | 3 | Mark patient completed / open Page guide / Display | `#opd-desk` | 8 cols | 3–4 | Wrapped secondary actions + wide queue table without urgent-first sort | **2–3** | Urgent-sorted cols + `...` menu |
| **Doctor** | 1 | Open patient EMR & review timeline (`Recent` / search) | `#emr` | 1 (no header) | 5 | Must focus search, type, click `Load Patient EMR`, open `/` modal cleanly; no Recent list | **2** | Global `/` Recent (5) + `Back to list` |
| **Doctor** | 2 | Prescribe medication with allergy check | `#emr` | 7 | 10 | Must expand/find Clinical Care -> e-Prescriptions, fill 7 ungrouped fields (`Q07` label) | **5** | Stepwise required (4) + `"My tasks"` pin |
| **Doctor** | 3 | Write clinical / lab order | `#emr` | modal | 6 | Sidebar hop -> `+ Write New Order` -> fill patient, type, urgency, instruction, submit | **3** | Pinned in `"My tasks"` + quick modal |
| **Nurse** | 1 | Review ward inpatients & open patient details | `#nursing` | 9 cols | Broken / `∞` | `loadNursingData is not defined` leaves table stuck on `"Loading ward inpatients..."` | **1–2** | Clean Patients subtab + row drawer |
| **Nurse** | 2 | Record inpatient vitals & SpO2 alert | `#nursing` | 6 | 8 | 3 panels crowded on page; must fill 5 inputs + dropdown (`SpO2` last); emoji labels | **4** | Tabbed Vitals section + smart defaults |
| **Nurse** | 3 | Acknowledge / complete doctor order (MAR) | `#nursing` | — | Broken / 4+ | `Pending Doctor Clinical Orders` failed to load due to `ReferenceError` | **2** | Tabbed Orders subtab + 1-click Complete |
| **Lab Technician** | 1 | Collect sample / transition lab order state | `#lab` | 9 cols | 5+ | Table only exposes `Print Report` button; no quick state action or row drawer; column overflow | **1** | 6 default cols + urgent sort (`Collect sample`) |
| **Lab Technician** | 2 | Enter numeric test result & range check | `#lab` | modal | 6 | Requires modal hunt; `Sample Status` wording vs order state machine (`Collected` -> `Processing`) | **2** | Inline `Enter result` -> clean modal |
| **Lab Technician** | 3 | Verify & release lab report (`SR-LAB-05`) | `#lab` | 9 cols | 5+ | Missing `"Pathologist Verification"` status clarity (hardcoded `"Pathologist Verified"` when null) | **2** (`5` end-to-end) | Honest badge + inline `Verify` / `Release` |
| **Cashier** | 1 | Generate patient bill / invoice | `#billing` | 6 | 8 | `Q07 Auto-Complete` / `Q07 Dropdown` labels; 6 ungrouped fields; no post-save print next step | **3** | Required first + `"Print receipt?"` CTA |
| **Cashier** | 2 | Take payment (`Mark Paid`) on unpaid bill | `#billing` | 9 cols | 4+ (scroll!) | **`Actions` column pushed off-screen horizontally at 1440px** due to 9 columns | **1** | 6 default cols + `Unpaid` sorted first + 8s Undo |
| **Cashier** | 3 | Print receipt or view unpaid bills filter | `#billing` | 9 cols | 4+ (scroll!) | No status filter (`Unpaid` first) or result count; Print hidden off-screen to the right | **2** | Row click Detail Drawer + Receipt action |

*(Click counts above were measured end-to-end via automated Playwright verification in [`tests/test_playwright_ux_tasks.py`](../tests/test_playwright_ux_tasks.py).)*

---

## 3. Page-by-Page Audit Metrics (1440×900 Baseline)

Key screenshots saved in `screenshots/ux_audit/` and DOM telemetry from [`_metrics.json`](../screenshots/ux_audit/_metrics.json):

| Page / Tab | Form Inputs | Table Cols | Cards / Nested | Observed Issues (1440px) |
|---|---:|---:|---:|---|
| `login.png` | 2 + directory | — | 2 panes | Functional; good two-pane baseline |
| `dashboard.png` | 0 | 6 | 3 / 0 (+11 tiles) | **11 KPI/stat tiles above the fold** (`5+5+1` orphan); 4 nested sub-cards in banner; needs `<= 4` tiles above fold |
| `patients.png` | **8** | **9** | 2 / 0 | **Actions col cut off at 1440px**; `Q07` / `Poka-Yoke` jargon in labels; phones wrap across 3 lines |
| `doctors.png` | 3 | 6 | 2 / 0 | Inconsistent header (`Medical Staff & Doctors` without right CTA); `Created At` noisy |
| `appointments.png` | 5 | 7 | 2 / 0 | Blank Date default; `Q07` jargon; missing status/date filter bar & result count |
| `opd-desk.png` | 2 | **8** | **3 / 3** | Buttons wrap under subtitle; **3 nested stat cards inside form card**; queue needs urgent priority sort |
| `emr.png` | 1 | 0 | 0 / 0 | Missing page title/subtitle bar and empty-state CTA button |
| `prescriptions.png` | 7 | **10** | 2 / 0 | **10 columns** overflow table width; 7 fields shown at once; `✓` glyph in button |
| `lab.png` | 0 | **9** | 1 / 0 | **9 columns**; missing sample/verify/release controls in table/drawer; fake `"Pathologist Verified"` fallback when null |
| `nursing.png` | 6 | **9** | 3 panels | **`ReferenceError: loadNursingData is not defined`** leaves empty spinners; 3 panels + emojis (`🔄`, `🩺`) |
| `bedboard.png` | 0 | 0 | — | **`ReferenceError: loadBedBoard is not defined`** leaves page unrendered |
| `billing.png` | 6 | **9** | 2 / 0 | **`Actions` column clipped horizontally at 1440px**; `Q07` label jargon; no Unpaid-first filter/sort |
| `departments.png` | 5 | **15** | 3 | **`ReferenceError: loadDepartments is not defined`**; 2 stacked wide tables (15 total header cols) |

---

## 4. Remediation Roadmap (Phases 2–7)

- **Phase 2 (Navigation):** Prune sidebar to permitted modules, default-collapse inactive groups, cap groups at 7 visible items, pin a top **"My tasks"** 3-action group per role, rename labels to plain language (technical terms on hover tooltip), add **Recent (last 5)** records in global search, normalize top-right **1 Primary CTA + `...` overflow menu**.
- **Phase 3 (Forms):** Convert long forms into progressive steps (`1 Identity -> 2 Contact -> 3 Medical info`) with collapsed `"More details"`, sticky Save footer, smart defaults (today's date, last department, autofocus, Enter -> next, `Ctrl+Enter` -> submit), live plain-language inline validation, and next-step success banners.
- **Phase 4 (Tables & Lists):** Trim default visible columns to 6–7 with a `"Columns"` toggle menu, sticky top filter bar (search + status + date + `"Clear filters"` + count), urgent-first ordering, row-click detail **side panel** with `Back to list`, friendly empty states with CTA, and confirmed bulk actions where appropriate.
- **Phase 5 (Page Layouts & Dashboards):** One clear job per page (split >3 panels like Nursing & OPD Desk into clean tabs/sections), eliminate card-inside-card nesting, enforce `<= 4` KPI tiles above the fold on dashboards, add dismissible per-role first-run hint (`localStorage`) + `"?"` 5-line help drawer.
- **Phase 6 (Feedback & Safety):** Record-named confirmation dialogs (`Cancel appointment for ...?`) + 8s Undo toast where data allows, loading skeletons & double-submit button disabling, helpful `403`/error recovery panels, breadcrumbs + `Back to list`.
- **Phase 7 (Quality Gates):** WCAG AA contrast, full keyboard nav & focus order, `>= 44px` touch targets at `390px`, Playwright end-to-end click-budget tests for all 6 roles × 3 tasks (`<= 5` clicks for core flows), zero overflow (`390/820/1440px`, light/dark), refreshed screenshots & updated docs.

---

## 5. Phase 7 Verification Summary

- **Browser E2E & Quality Gates (`tests/test_playwright_ux_tasks.py`):** Verified all 18 core flows across 6 clinical roles (`<= 5` clicks every task), Paper/Ink WCAG AA color contrast (`>= 4.5:1`), `>= 44px` mobile touch targets at `390×844`, `0px` horizontal overflow across `390px` / `820px` / `1440px` in both light and dark themes, keyboard navigation (`/` search, `Esc` modals/drawers, Enter/Ctrl+Enter forms), friendly `#tab-access-denied` 403 recovery, record-named cancel confirmation + 8-second Undo toast, and **0 browser console / HTTP >= 400 errors** (including fixing real pre-existing `/api/rooms` 403 leak, `/api/triage` 404, `/api/patients/{id}` 405, `#rx-doctor-id` / `#rx-medicine-id` `'undefined'` option values, and `SR-LAB-05` `Billing Pending` button gating).
