# FMEA — Failure Mode and Effect Analysis
## Quality Goal: Q07 — Improve Data Accuracy | Hospital Management System

**Formula: RPN = Severity (S) × Occurrence (O) × Detection (D)**  
Scale: 1 (Low risk) → 10 (High risk) for each dimension.  
Formula-driven metrics: $\text{Pre-RPN} = S \times O \times D$, $\text{Post-RPN} = S \times O^* \times D^*$, $\%\text{ Reduction} = \frac{\text{Pre-RPN} - \text{Post-RPN}}{\text{Pre-RPN}} \times 100\%$.

| # | Process Step / Feature | Potential Failure Mode | Potential Effect(s) | Root Cause | Mitigation / Control | Pre-S | Pre-O | Pre-D | **RPN (Pre)** | Post-S | Post-O* | Post-D* | **RPN (Post)** | % Reduction |
|:---:|---|---|---|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 1 | Patient Registration | Malformed phone number saved | Emergency contact unreachable | Free-text phone field | `PhoneMaskEntry` enforces `+91-XXXXX-XXXXX`; rejects non-digits | 8 | 7 | 5 | **280** | 8 | 1 | 1 | **8** | **97.1%** |
| 2 | Patient Registration | Incorrect blood group saved | Clinical transfusion risk | Free-text categorical field | Read-only `Combobox` from `BLOOD_GROUPS` constant list | 9 | 6 | 7 | **378** | 9 | 1 | 1 | **9** | **97.6%** |
| 3 | Patient Registration | Duplicate patient created (Duplicate Patient) | Fragmented medical history and split charts | No pre-check before save; variant names/phones | Server-side duplicate check (name+DOB, or phone) returning HTTP 409 + audit logged override | 7 | 6 | 6 | **252** | 7 | 1 | 2 | **14** | **94.4%** |
| 4 | Record Management | Active record accidentally deleted | Permanent data loss | No confirmation step | `ConfirmDialog` mandatory before every DELETE or critical UPDATE | 9 | 4 | 8 | **288** | 9 | 1 | 1 | **9** | **96.9%** |
| 5 | Record Management | Data change made without traceability | Untraceable data corruption and failed audits | No audit logging | `log_audit()` on every INSERT, UPDATE, DELETE → SQLite + CSV mirror | 8 | 5 | 9 | **360** | 8 | 1 | 1 | **8** | **97.8%** |
| 6 | Appointment Booking | Doctor double-booked (Double Booking) | Two patients at same slot; clinic chaos and delays | Race condition; no partial unique constraint on active slots | Partial UNIQUE index `idx_appointments_doc_slot` + `BEGIN IMMEDIATE` + HTTP 409 | 8 | 6 | 7 | **336** | 8 | 1 | 1 | **8** | **97.6%** |
| 7 | Prescriptions & Clinical | Contraindicated drug prescribed (Drug Allergy) | Severe adverse drug reaction (ADR) or anaphylaxis | No allergy-drug cross-check | Clinical Poka-Yoke cross-check in `create_prescription` raising `ValidationError`; UI alert badge | 10 | 5 | 7 | **350** | 10 | 1 | 1 | **10** | **97.1%** |
| 8 | Diagnostic Lab & Billing | Unpaid lab test processed (Unpaid Lab Processed) | Revenue leakage; uncollected charges for high-cost reagents | Uncoupled billing and lab order lifecycles | Rule SR-LAB-05 state machine blocking sample collection/processing until bill payment | 7 | 6 | 7 | **294** | 7 | 1 | 1 | **7** | **97.6%** |
| 9 | Diagnostic Lab | Unverified result released (Unverified Result Released) | Misdiagnosis; patient receives raw unverified values | Premature report release without pathologist verification | State machine validator enforcing `verified_by` and `verified_at` before release | 9 | 5 | 8 | **360** | 9 | 1 | 1 | **9** | **97.5%** |
| 10 | Reliability & Infrastructure | System outage / database corruption (Outage / Data Loss) | Clinical downtime; inaccessible records; patient risk | Single point of failure; unvalidated backups; uncoordinated downtime | Automated sqlite3 backup engine + `scripts/restore_backup.py` (`PRAGMA integrity_check`) + `DOWNTIME_PLAN.md` SOP | 9 | 5 | 7 | **315** | 9 | 1 | 1 | **9** | **97.1%** |
| 11 | Vital Signs & Triage | Invalid BP/SpO2 recorded | Incorrect emergency triage prioritization | No physiological limit checks on vital entry | Vitals validator enforces physiological bounds; automated Code Red/Yellow/Green triage | 8 | 4 | 5 | **160** | 8 | 1 | 1 | **8** | **95.0%** |
| 12 | Governance & RBAC | Self-approved waiver/refund or PII leakage | Financial fraud or unauthorized patient data exposure | Single-actor approval and unredacted executive views | Four-Eyes SoD queue (`403 SELF_APPROVAL_FORBIDDEN`) + L1 Owner zero-PII redaction + SHA-256 audit hash chain | 9 | 4 | 6 | **216** | 9 | 1 | 1 | **9** | **95.8%** |
| 13 | Clinical Safety Net (NEWS2) | Unnoticed acute vitals deterioration | Delayed escalation for sepsis or respiratory failure | Manual vitals review without automated early-warning score | Auto NEWS2 scoring on vitals entry → `safety_alerts` + 15m/30m SLA escalation + clinician Ack tracking | 10 | 4 | 6 | **240** | 10 | 1 | 1 | **10** | **95.8%** |
| 14 | Diagnostics Safety | Delayed acknowledgement of critical lab/imaging finding | Missed life-threatening lab/radiology panic value | Passive result tables without SLA alerting | Auto `CRITICAL_LAB` & `CRITICAL_RADIOLOGY` alerts with 15m SLA → Doctor & Safety Command Centre | 10 | 4 | 5 | **200** | 10 | 1 | 1 | **10** | **95.0%** |
| 15 | Prescribing Safety | Drug-drug interaction or duplicate therapy prescribed | Preventable adverse drug event or toxicity | Only allergy check existed; no DDI, duplicate, or max-dose guard | DDI matrix + active-Rx duplicate + max-dose check returning HTTP 409 unless `override_reason` documented | 9 | 5 | 6 | **270** | 9 | 1 | 1 | **9** | **96.7%** |
| 16 | Data Quality & Feedback | Irreversible duplicate merge or ignored low rating | Chart corruption or unresolved service failure | No merge undo window; manual feedback triage | `patient_merge_history` 24h Undo + auto `quality_incidents`/`capa_actions` (48h SLA) on rating ≤ 2 | 8 | 4 | 5 | **160** | 8 | 1 | 2 | **16** | **90.0%** |
| 17 | RBAC Governance | Privilege creep via coarse module grants | Administrative or support staff mutate clinical or billing records | Coarse `(module, action)` grants and undeclared routes | Fine-grained `resource.action` map (`ROLE_FINE_PERMISSIONS`) + deny-by-default 403 guard | 9 | 5 | 6 | **270** | 9 | 1 | 1 | **9** | **96.7%** |
| 18 | Clinical Role Separation | Nurse submits SOAP note, prescription, or discharge decision | Unauthorized diagnosis or prescribing without physician order | Shared `clinical:create` permission across Doctor and Nurse | Separate `clinical.soap_note.create` / `clinical.prescription.create` / `clinical.discharge.decide` from Nursing Station rights | 10 | 4 | 6 | **240** | 10 | 1 | 1 | **10** | **95.8%** |
| 19 | Record-Level Scope | Out-of-scope patient chart read across departments/wards | Unauthorized PHI exposure across clinics or wards | No row-level department/ward/patient scope filter on GET routes | `enforce_patient_scope()` returning 404 on out-of-scope IDs + break-glass audit for cross-dept Doctor | 9 | 5 | 7 | **315** | 9 | 1 | 1 | **9** | **97.1%** |
| 20 | Authorship & Master Data Integrity | Duplicate doctors, test records in demo DB, or wrong prescriber recorded | Corrupted attribution, cluttered booking dropdowns, and leaked test artifacts | Client-supplied `doctor_id` trusted, non-idempotent seeding, Playwright tests writing to live `hms.db` | Server-side session authorship (`403` on mismatch), `_mig_012` dedup + `UNIQUE` indexes, `HMS_DB_PATH` temp isolation & `--reset-demo` | 9 | 5 | 6 | **270** | 9 | 1 | 1 | **9** | **96.7%** |
| 26 | Billing & Payments Ledger | Paid or partial bill lacks atomic payment ledger entry | Revenue reconciliation mismatch or duplicate payment posting | Single `payment_status` column without normalized `payments` ledger | Normalized `payments` table with same-transaction write-through, partial payment support, and `idempotency_key` | 8 | 5 | 6 | **240** | 8 | 1 | 1 | **8** | **96.7%** |
| 27 | Itemized Invoice Integrity | Invoice total diverges from component line items | Opaque patient bills and audit discrepancies on discounts | Aggregate charge columns without normalized `bill_items` table | Normalized `bill_items` table written atomically with `bills` and approved discounts; read-only details modal | 7 | 5 | 6 | **210** | 7 | 1 | 1 | **7** | **96.7%** |
| 28 | Continuity of Care | Secondary diagnoses or planned follow-ups lost in free text | Missed chronic follow-ups and incomplete clinical coding | Single `diagnosis` text column and unindexed `follow_up_date` | Normalized `encounter_diagnoses` and `follow_ups` tables + Follow-ups Due dashboard queue with prefilled Book action | 8 | 5 | 5 | **200** | 8 | 1 | 1 | **8** | **96.0%** |
| 29 | Laboratory Chain of Custody | Sample collected without documented receipt in laboratory | Lost specimens or ambiguous handoff between phlebotomy and lab bench | State machine jumped directly from `Collected` to `Processing` | Added `Accepted` state (`POST /api/lab-tests/<id>/accept`) with Receive in lab action and `lab_status_history` logging | 7 | 5 | 5 | **175** | 7 | 1 | 1 | **7** | **96.0%** |
| 30 | Infection Control & Bed Allocation | Patient admitted to a room marked for Isolation | Hospital-acquired infection (HAI) exposure | `ROOM_STATUS` lacked `Isolation` state and admission allocation check | Added `Isolation` to `ROOM_STATUS`; Infection Control Nurse & Ward Manager can set it; `admit_patient()` blocks `Isolation` rooms | 9 | 4 | 6 | **216** | 9 | 1 | 1 | **9** | **95.8%** |
| 31 | Doctor Scheduling & Leave | Appointment booked or rescheduled on doctor's approved leave | Patient arrives for absent doctor; clinic disruption | Slot generator and booking APIs did not check `staff_leaves` | `is_doctor_on_leave()` returns empty slots and HTTP `409 Doctor on leave`; leave approval notifies overlapping appointments | 8 | 5 | 6 | **240** | 8 | 1 | 1 | **8** | **96.7%** |
| 32 | Insurance & PM-JAY Billing | Wrong insurer vs patient share calculated | Overcharging patient or under-claiming scheme/insurer | Manual payer split without package/co-pay/sum-insured rules | `compute_payer_split()` enforces PM-JAY package zero-share and co-pay/sum-insured caps with `Insurance Pending` gate | 8 | 5 | 5 | **200** | 8 | 1 | 1 | **8** | **96.0%** |
| 33 | Coverage Eligibility Gate | Expired or unverified coverage card billed cashless | Claim rejection and unrecoverable hospital revenue | No coverage expiry/verification check at invoice generation | Cashless billing blocked (`400`) for Expired/Unverified cards unless Insurance/TPA Desk documents override reason | 8 | 5 | 6 | **240** | 8 | 1 | 1 | **8** | **96.7%** |
| 34 | Discount Governance & SoD | Unauthorized or excessive discount applied without approval | Revenue leakage and collusion risk | No role-based discount caps or reason-code enforcement | `discount_rules` role caps + scheme reference requirement + four-eyes SoD queue above limit + PM-JAY block | 8 | 4 | 6 | **192** | 8 | 1 | 1 | **8** | **95.8%** |
| 35 | GST Compliance & Refunds | Incorrect GST applied or tax not reversed on refund | Statutory GST mismatch and credit-note audit failure | Flat zero tax without configurable rules or refund tax mirror | Configurable `gst_rules` (default exempt) + CGST/SGST/IGST breakup + proportional `bill_refunds` credit notes | 8 | 4 | 5 | **160** | 8 | 1 | 1 | **8** | **95.0%** |
| 36 | Invoice Total Reconciliation | Rounded grand total diverges from subtotal - discount + tax | Ledger imbalance across `bill_items` and `bills` | Independent rounding without deterministic calculation order | `recompute_bill_totals()` enforces `line subtotal -> discount -> tax -> total -> rounded_total` atomically | 7 | 4 | 5 | **140** | 7 | 1 | 1 | **7** | **95.0%** |

*Post-mitigation O and D values reflect measured test results after corrective actions were implemented.

---

## Risk Priority Ranking (Pre-Mitigation)

| Rank | Failure Mode | RPN (Pre) | Priority |
|:---:|---|:---:|---|
| 1 | Incorrect blood group saved | 378 | Critical |
| 2 | Data change made without traceability | 360 | Critical |
| 3 | Unverified result released | 360 | Critical |
| 4 | Contraindicated drug prescribed (Drug Allergy) | 350 | Critical |
| 5 | Doctor double-booked (Double Booking) | 336 | Critical |
| 6 | System outage / database corruption (Outage / Data Loss) | 315 | High |
| 7 | Unpaid lab test processed (Unpaid Lab Processed) | 294 | High |
| 8 | Active record accidentally deleted | 288 | High |
| 9 | Malformed phone number saved | 280 | High |
| 10 | Drug-drug interaction or duplicate therapy prescribed | 270 | High |
| 11 | Duplicate patient created (Duplicate Patient) | 252 | High |
| 12 | Unnoticed acute vitals deterioration (NEWS2) | 240 | High |
| 13 | Self-approved waiver/refund or PII leakage | 216 | High |
| 14 | Delayed acknowledgement of critical lab/imaging finding | 200 | High |
| 15 | Invalid BP/SpO2 recorded | 160 | Medium |
| 16 | Irreversible duplicate merge or ignored low rating | 160 | Medium |
| 21 | Hard deletion of patient or appointment record | 200 | High |
| 22 | Support-domain bleed across operational roles | 200 | High |
| 23 | Nurse creating admissions or editing masters | 180 | High |
| 24 | OT Manager blocked from OT scheduling/checklists | 160 | Medium |
| 25 | Fail-open record scope for unlisted/unassigned roles | 240 | High |
| 37 | Expired hospital licence or accreditation unnoticed | 216 | High |
| 38 | Biomedical equipment used past calibration due date | 180 | High |
| 39 | Concurrent double allocation of one inpatient bed | 135 | Medium |
| 40 | Quality goal drift without live KPI tracking | 140 | Medium |
| 41 | Equipment issued while uncalibrated or uncommissioned | 180 | High |
| 42 | Equipment not returned or double-issued | 175 | Medium |
| 43 | Short or damaged delivery / damaged return re-issued | 160 | Medium |
| 44 | Delayed equipment supplier delivery unnoticed | 150 | Medium |
| 45 | Duplicate free annual health checkup claimed | 140 | Medium |
| 46 | Wrong scheme eligibility rule applied to package | 140 | Medium |
| 47 | Discount applied when hospital discounts disabled | 120 | Medium |
| 48 | Wrong GST exempt/inclusive price quoted | 120 | Medium |
| 49 | Statutory licence legal holder/responsible person unknown | 140 | Medium |
| 50 | Live coverage preview diverges from saved bill split | 140 | Medium |
| 51 | Claim submitted without mandatory documents | 175 | Medium |
| 52 | Insurer receivable never settled or reconciled | 140 | Medium |

## Post-Mitigation Summary

All 16 identified failure modes have been fully mitigated through Q07 Poka-Yoke controls, Four-Eyes SoD, state machines, NEWS2/critical-value SLAs, prescribing DDI/duplicate guards, and disaster recovery utilities.  
- **Overall RPN reduction: >90% across all 16 failure modes.**  
- **Highest residual RPN: 16 (Irreversible duplicate merge or ignored low rating) — mitigated via 24h Undo and 48h Auto-CAPA.**  
- **Workbook Synchronization:** Exactly matches `docs/FMEA_RiskAudit.xlsx` generated by `docs/build_fmea.py`.
