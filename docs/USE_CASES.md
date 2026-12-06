# HMS Use Cases & Stakeholder Stories

## Stakeholder User Stories
- **Receptionist:** As a Receptionist, I want to register patients with duplicate detection, book appointments from live doctor slots (respecting approved doctor leave), check in arrivals, and collect front-desk consultation fees so OPD flow starts cleanly.
- **OPD Desk Attendant:** As an OPD Desk Attendant, I want to issue queue tokens, call next patients, and record initial vitals so doctors see triaged patients without delay.
- **Doctor / Telemedicine Doctor:** As a Doctor, I want to record structured SOAP/specialty encounters with multiple coded diagnoses and follow-up dates, prescribe from the Drug Formulary with allergy checks, order lab/radiology tests, and view my Follow-ups Due queue.
- **Nurse / Ward Manager / Infection Control Nurse:** As a Ward Manager or Infection Control Nurse, I want to manage bed statuses including `Isolation` (preventing accidental allocation) and administer MAR doses safely.
- **Lab Technician:** As a Lab Technician, I want to collect paid samples, receive them into the lab (`Accepted`), enter quantitative results with automatic reference-range flagging, verify, and release reports.
- **Cashier / Finance Admin:** As a Cashier, I want to generate itemized bills (`bill_items`), record full or partial payments (`payments`), print receipts, and submit discount/refund requests through the four-eyes SoD queue.
- **Quality Manager:** As a Quality Manager, I want to monitor OPD wait, Lab TAT, Billing Turnaround, CAPA Overdue Rate, defect Pareto charts, and SPC c-charts to drive PDCA cycles.
- **Patient:** As a Patient, I want to view my appointments, released lab reports, timeline, reschedule/cancel appointments, and pay bills online.

## Core Use Cases (14)
1. **UC-01 Patient Registration & Duplicate Prevention:** Receptionist submits patient demographics (`POST /api/patients`); system enforces `+91` phone masking, UHID generation, and duplicate check (`409` unless audited override).
2. **UC-02 Slot-Based Appointment Booking & Leave Blocking:** Receptionist/Patient queries `GET /api/doctors/<id>/slots` (empty if doctor has approved leave) and books `POST /api/appointments` (`409` on conflict or doctor leave).
3. **UC-03 OPD Check-In & Triage Queue:** OPD Desk checks in (`POST /api/opd-desk/check-in`), issues token, and records vitals (`POST /api/patients/<id>/vitals`), triggering NEWS2 alerts if abnormal.
4. **UC-04 Clinical Encounter, Coded Diagnoses & Follow-up Plan:** Doctor saves consultation (`POST /api/encounters`) writing `encounters`, `encounter_diagnoses`, and `follow_ups` atomically.
5. **UC-05 Follow-up Tracking & Booking:** Doctor/Receptionist views `GET /api/follow-ups`, clicks Book to prefill appointment, and marks `PUT /api/follow-ups/<id>/status`.
6. **UC-06 Drug Formulary Prescribing & Allergy Poka-Yoke:** Doctor prescribes (`POST /api/prescriptions`); system cross-checks patient allergies and drug interactions, printing `"Medicines to be purchased from the pharmacy of the patient's choice"`.
7. **UC-07 Diagnostic Lab Order-to-Release Workflow:** Doctor orders test (`POST /api/lab-tests`); unpaid collection is blocked (`SR-LAB-05`); Lab Technician collects -> accepts (`POST /api/lab-tests/<id>/accept`) -> enters result -> verifies -> releases.
8. **UC-08 Radiology Order & Findings Report:** Doctor orders imaging; Radiologist submits structured findings (`POST /api/radiology/orders/<id>/report`).
9. **UC-09 Itemized Billing & Partial/Full Payments:** Cashier creates invoice (`POST /api/bills`) writing `bill_items`, records payments (`POST /api/bills/<id>/payments` or `PUT /api/bills/<id>/status`) writing `payments`, and prints receipt.
10. **UC-10 Four-Eyes SoD Approvals (Discounts, Refunds, Restores):** Staff submits request; a different authorized approver approves (`POST /api/approvals/<id>/approve`), blocking self-approval (`403`).
11. **UC-11 IPD Admission & Isolation Bed Protection:** Ward Manager/Infection Control Nurse marks a bed `Isolation` (`PUT /api/wards/beds/<id>/status`); `POST /api/admissions` blocks allocating `Occupied` or `Isolation` beds.
12. **UC-12 Break-Glass Emergency Chart Access:** Doctor activates time-bound break-glass (`POST /api/patients/<id>/break-glass`) with mandatory reason, logged to `break_glass_logs` and `audit_log`.
13. **UC-13 TQM Quality Monitoring & CAPA Closure:** Quality Manager logs defects/incidents, tracks SPC c-chart & Pareto, assigns CAPA with due dates, and monitors `capa_overdue_rate`.
14. **UC-14 Patient Portal Self-Service:** Patient logs in, views timeline/reports, reschedules (`POST /api/patient-portal/appointments/<id>/reschedule`), or pays bills (`POST /api/patient-portal/bills/<id>/pay`).
