# Known Scope Boundaries & Operational Limits

1. **Pharmacy Out-of-Scope Boundary:** Pharmacy dispensing and stock are out of scope in this version; prescribing and drug safety checks are in scope. Prescriptions are issued via the editable Drug Formulary and printed with `"Medicines to be purchased from the pharmacy of the patient's choice"`. Legacy `medicines`, `purchase_orders`, and `pharmacy_returns` tables remain non-destructively marked deprecated in `docs/ER_Diagram.md`.
2. **ABDM / FHIR Boundary:** Health ID / ABHA input masking and UHID formatting follow structural guidelines locally; live national ABDM HIE-CM / FHIR API exchange is not connected.
3. **NABH Reference Alignment:** Quality audits, CAPA tracking, SPC control charts, and incident registers are modeled on NABH workflows for academic TQM verification and do not constitute formal accreditation certification.
4. **Offline / Synthetic Demonstration Boundary:** Built for offline single-clinic/campus SQLite deployment. Sample records under Demo Mode are synthetic.
5. **Appointment `Requested` State & Slot Holds:** Appointments enter directly as `Scheduled` (checked against `doctor_schedule` and approved `staff_leaves`). A pre-booking `Requested` approval queue and temporary TTL slot hold are intentionally deferred (`docs/COMMERCIALISATION_ROADMAP.md`).
