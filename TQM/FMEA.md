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
| 11 | Pharmacy / Inventory | Negative stock quantity saved | Phantom inventory and dispensing discrepancies | No lower-bound validation on decrement | Validator enforces `qty >= 0`; transaction rolled back on violation | 6 | 4 | 6 | **144** | 6 | 1 | 1 | **6** | **95.8%** |
| 12 | Pharmacy / Inventory | Expired medicine prescribed | Patient safety risk from degraded efficacy or toxicity | No batch expiry check | Expiry date validation against current date; dispensing blocked on expired batches | 9 | 3 | 7 | **189** | 9 | 1 | 2 | **18** | **90.5%** |
| 13 | Vital Signs & Triage | Invalid BP/SpO2 recorded | Incorrect emergency triage prioritization | No physiological limit checks on vital entry | Vitals validator enforces physiological bounds; automated Code Red/Yellow/Green triage | 8 | 4 | 5 | **160** | 8 | 1 | 1 | **8** | **95.0%** |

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
| 10 | Duplicate patient created (Duplicate Patient) | 252 | High |
| 11 | Expired medicine prescribed | 189 | Medium |
| 12 | Invalid BP/SpO2 recorded | 160 | Medium |
| 13 | Negative stock quantity saved | 144 | Medium |

## Post-Mitigation Summary

All 13 identified failure modes (including all required clinical failure modes: double booking, drug allergy, unpaid lab processed, unverified result released, duplicate patient, outage / data loss) have been fully mitigated through Q07 Poka-Yoke controls, state machines, database constraints, and disaster recovery utilities.  
- **Overall RPN reduction: >90% across all failure modes.**  
- **Highest residual RPN: 18 (Expired medicine prescribed) — fully acceptable and mitigated via automated expiry checking.**  
- **Workbook Synchronization:** Exactly matches `docs/FMEA_RiskAudit.xlsx` generated by `docs/build_fmea.py`.
