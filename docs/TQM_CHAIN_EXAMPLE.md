# End-to-End TQM Chain Example: Preventing Duplicate Patient & Double-Booking Defects

This document traces one concrete clinical/operational defect through the full TQM methodology implemented in this repository.

1. **Voice of Customer (VOC):** Patients and front-desk staff reported long OPD wait times and split medical charts caused by duplicate patient registrations and accidental double-booked appointment slots (`TQM/customer_requirements.md`).
2. **CTQ Tree:** Translated VOC into measurable Critical-to-Quality metrics: `0%` double-booked active slots and `< 1%` duplicate patient registrations (`TQM/CTQ_Tree.md`).
3. **SIPOC & Process Map:** Mapped `Receptionist -> Patient Registration / Appointment Booking -> Doctor Consultation` (`TQM/SIPOC.md`, `TQM/process_map.md`).
4. **FMEA Risk Scoring:** Identified *Duplicate Patient* (Pre-RPN `252`) and *Doctor Double-Booked* (Pre-RPN `336`) as top-priority risks (`TQM/FMEA.md`, `docs/FMEA_RiskAudit.xlsx`).
5. **Poka-Yoke Controls Implemented in Code:**
   - Partial unique index `idx_appointments_doc_slot` + `BEGIN IMMEDIATE` transaction + `409 Conflict` in `src/models/appointment.py` & `src/api/appointments.py`.
   - Server-side duplicate patient detection (name+DOB or phone) returning `409 Conflict` in `src/models/patient.py` & `src/api/patients.py`.
6. **Checksheet & Pareto Analysis:** Operational data-entry defects were logged in `TQM/data/checksheet.csv` (`defect_type=operational_data_entry`) and ranked in `TQM/Pareto.md`.
7. **SPC Control Chart & Six Sigma:** Post-intervention operational defects dropped into statistical control on the SPC c-chart (`TQM/process_control.md`, `src/utils/sigma_calculator.py`).
8. **PDCA & CAPA Closure:** Tracked across PDCA Cycles 1–3 (`TQM/PDCA.md`) with verified CAPA actions in `capa_actions` and monitored via `capa_overdue_rate` on the Quality Manager dashboard.
