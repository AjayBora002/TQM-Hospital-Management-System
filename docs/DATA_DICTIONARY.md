# HMS Data Dictionary

Generated automatically from the live SQLite schema (`117` tables) via `scripts/gen_data_dictionary.py`.

## Mapping to the Guideline's 23 Core Entities

| Core Entity | HMS Table(s) / Module | Notes |
|---|---|---|
| 1. Patient | `patients` | Direct 1:1 table (`patient_id`, UHID, ABHA, soft-delete `is_active`). |
| 2. Department | `departments` | Direct 1:1 table (`department_id`, `name`). |
| 3. Doctor | `doctors` + `doctor_profiles` | Core practitioner row in `doctors`; fee/qualification in `doctor_profiles`. |
| 4. DoctorSchedule | `doctor_schedule` | Weekly availability, start/end times, and slot duration per doctor. |
| 5. User | `users` | Authenticated account (`user_id`, `username`, `role`, `is_active`). |
| 6. Role & Permission | `users.role` + `src/auth/permissions.py` | Single role per user; fine-grained `ROLE_PERMISSIONS` matrix enforced by `@require_permission`. |
| 7. Appointment | `appointments` + `appointment_status_history` | Booking header + full status transition log. |
| 8. OPDQueue / Visit | `opd_queue` | Check-in token, triage priority, wait/consult timestamps. |
| 9. Encounter | `encounters` | Clinical SOAP/specialty consultation record. |
| 10. EncounterDiagnosis | `encounter_diagnoses` | Normalized diagnoses per encounter (`is_primary`, optional `icd10_code`). |
| 11. FollowUp | `follow_ups` | Structured follow-up due date, status (`Planned|Booked|Completed|Missed|Cancelled`), and `appointment_id`. |
| 12. VitalSign | `vitals` + `triage_assessments` | Time-series vital observations and triage acuity. |
| 13. PrescriptionItem | `prescriptions` | Each row is a PrescriptionItem; header context is `encounter_id`/`appointment_id`. |
| 14. DrugFormulary | `drug_formulary` | Editable formulary master (replaces deprecated `medicines` stock table). |
| 15. LabOrderItem & LabResult | `lab_tests` + `lab_status_history` | `lab_tests` combines LabOrderItem + LabResult; `lab_status_history` tracks transitions including `Accepted`. |
| 16. RadiologyOrder | `radiology_orders` | Imaging order + radiologist report. |
| 17. Ward & Bed | `wards` + `rooms` | Ward master and bed/room inventory (supports `Isolation` status). |
| 18. Admission | `admissions` + `bed_transfers` | IPD stay header and bed transfer history. |
| 19. Bill | `bills` | Invoice header (`total_amount`, `payment_status`, `invoice_no`). |
| 20. BillItem | `bill_items` | Normalized line items (`Consultation|Room|Medicine|Lab|Radiology|Procedure|Other`). |
| 21. Payment | `payments` | Normalized payment/refund ledger (`Paid|Partial|Refunded`, `paid_at`, `idempotency_key`). |
| 22. AuditLog | `audit_log` | Hash-chained mutation and RBAC denial audit log. |
| 23. QualityIncident & CAPA | `quality_incidents` + `capa_actions` + `defect_log` | TQM/NABH safety incidents, CAPA due-date tracking, and defect checksheets. |

## Table & Column Reference

### `admission_status_history`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `history_id` | `INTEGER` | PK | YES | `-` |
| `admission_id` | `INTEGER` | FK -> `admissions.admission_id` | NO | `-` |
| `from_status` | `TEXT` | - | YES | `-` |
| `to_status` | `TEXT` | - | NO | `-` |
| `reason` | `TEXT` | - | YES | `-` |
| `changed_by` | `TEXT` | - | YES | `-` |
| `changed_at` | `TEXT` | - | NO | `-` |

### `admissions`
Inpatient admission stays linking patient, bed, admission/discharge dates, and notes.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `admission_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `room_id` | `INTEGER` | FK -> `rooms.room_id` | NO | `-` |
| `admission_date` | `TEXT` | - | NO | `-` |
| `discharge_date` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Admitted'` |
| `diagnosis` | `TEXT` | - | YES | `-` |
| `discharge_notes` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |
| `is_mlc` | `INTEGER` | - | NO | `0` |
| `mlc_number` | `TEXT` | - | YES | `''` |
| `police_station` | `TEXT` | - | YES | `''` |
| `mlc_notes` | `TEXT` | - | YES | `''` |
| `bed_cleaned_at` | `TEXT` | - | YES | `NULL` |
| `bed_ready_at` | `TEXT` | - | YES | `NULL` |
| `created_by` | `TEXT` | - | YES | `-` |
| `updated_by` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |

### `advance_deposits`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `deposit_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `admission_id` | `INTEGER` | - | YES | `-` |
| `amount` | `REAL` | - | NO | `-` |
| `payment_method` | `TEXT` | - | NO | `-` |
| `transaction_ref` | `TEXT` | - | YES | `-` |
| `received_by` | `TEXT` | - | NO | `-` |
| `receipt_date` | `TEXT` | - | NO | `-` |
| `notes` | `TEXT` | - | YES | `-` |

### `ambulance_trips`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `trip_id` | `INTEGER` | PK | YES | `-` |
| `vehicle_number` | `TEXT` | - | NO | `-` |
| `driver_name` | `TEXT` | - | NO | `-` |
| `paramedic_name` | `TEXT` | - | YES | `-` |
| `trip_type` | `TEXT` | - | NO | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `pickup_location` | `TEXT` | - | NO | `-` |
| `drop_location` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Dispatched'` |
| `dispatch_time` | `TEXT` | - | NO | `-` |
| `completion_time` | `TEXT` | - | YES | `-` |
| `notes` | `TEXT` | - | YES | `-` |

### `appointment_status_history`
Immutable audit trail of appointment state transitions.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `history_id` | `INTEGER` | PK | YES | `-` |
| `appointment_id` | `INTEGER` | FK -> `appointments.appointment_id` | NO | `-` |
| `from_status` | `TEXT` | - | YES | `-` |
| `to_status` | `TEXT` | - | NO | `-` |
| `changed_by` | `TEXT` | - | NO | `'system'` |
| `changed_at` | `TEXT` | - | NO | `-` |
| `reason` | `TEXT` | - | YES | `-` |

### `appointments`
Scheduled outpatient appointments with conflict-prevention unique/active checks.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `appointment_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `appt_date` | `TEXT` | - | NO | `-` |
| `appt_time` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Scheduled'` |
| `notes` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |
| `created_by` | `TEXT` | - | YES | `-` |
| `updated_by` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |

### `audit_log`
Hash-chained immutable audit trail of data mutations and access events.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `log_id` | `INTEGER` | PK | YES | `-` |
| `table_name` | `TEXT` | - | NO | `-` |
| `record_id` | `INTEGER` | - | YES | `-` |
| `action` | `TEXT` | - | NO | `-` |
| `details` | `TEXT` | - | YES | `-` |
| `performed_by` | `TEXT` | - | NO | `'front_desk_user'` |
| `timestamp` | `TEXT` | - | NO | `-` |
| `prev_hash` | `TEXT` | - | YES | `''` |
| `row_hash` | `TEXT` | - | YES | `''` |

### `backup_settings`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `setting_id` | `INTEGER` | PK | YES | `-` |
| `auto_enabled` | `INTEGER` | - | NO | `1` |
| `interval_minutes` | `INTEGER` | - | NO | `360` |
| `retention_count` | `INTEGER` | - | NO | `15` |
| `last_auto_backup_at` | `TEXT` | - | YES | `''` |
| `updated_at` | `TEXT` | - | NO | `-` |

### `bed_transfers`
History of inpatient bed-to-bed transfers.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `transfer_id` | `INTEGER` | PK | YES | `-` |
| `admission_id` | `INTEGER` | FK -> `admissions.admission_id` | NO | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `from_room_id` | `INTEGER` | - | NO | `-` |
| `to_room_id` | `INTEGER` | - | NO | `-` |
| `transfer_reason` | `TEXT` | - | NO | `-` |
| `requested_by` | `TEXT` | - | NO | `-` |
| `transfer_date` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Completed'` |

### `bill_discounts`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `discount_id` | `INTEGER` | PK | YES | `-` |
| `bill_id` | `INTEGER` | FK -> `bills.bill_id` | NO | `-` |
| `item_id` | `INTEGER` | - | YES | `NULL` |
| `scope` | `TEXT` | - | NO | `'bill'` |
| `discount_type` | `TEXT` | - | NO | `'flat'` |
| `discount_value` | `REAL` | - | NO | `0` |
| `discount_amount` | `REAL` | - | NO | `0` |
| `reason_code` | `TEXT` | - | NO | `'Other'` |
| `reason_text` | `TEXT` | - | YES | `''` |
| `reference_text` | `TEXT` | - | YES | `''` |
| `status` | `TEXT` | - | NO | `'Applied'` |
| `approval_id` | `INTEGER` | - | YES | `NULL` |
| `applied_by` | `TEXT` | - | YES | `'cashier'` |
| `approved_by` | `TEXT` | - | YES | `NULL` |
| `department` | `TEXT` | - | YES | `'OPD'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `bill_items`
Normalized invoice line items mapped to charge types and service_tariffs.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `item_id` | `INTEGER` | PK | YES | `-` |
| `bill_id` | `INTEGER` | FK -> `bills.bill_id` | NO | `-` |
| `service_id` | `INTEGER` | FK -> `service_tariffs.tariff_id` | YES | `NULL` |
| `item_type` | `TEXT` | - | NO | `'Other'` |
| `description` | `TEXT` | - | NO | `-` |
| `quantity` | `REAL` | - | NO | `1` |
| `unit_price` | `REAL` | - | NO | `0` |
| `amount` | `REAL` | - | NO | `0` |
| `hsn_sac_code` | `TEXT` | - | YES | `''` |
| `gst_rate` | `REAL` | - | NO | `0` |
| `tax_category` | `TEXT` | - | NO | `'Exempt'` |
| `discount_amount` | `REAL` | - | NO | `0` |
| `taxable_amount` | `REAL` | - | NO | `0` |
| `cgst_amount` | `REAL` | - | NO | `0` |
| `sgst_amount` | `REAL` | - | NO | `0` |
| `igst_amount` | `REAL` | - | NO | `0` |
| `tax_total` | `REAL` | - | NO | `0` |
| `covered_by_scheme` | `INTEGER` | - | NO | `0` |
| `is_payable` | `INTEGER` | - | NO | `1` |
| `insurer_amount` | `REAL` | - | NO | `0` |
| `patient_amount` | `REAL` | - | NO | `0` |

### `bill_refunds`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `refund_id` | `INTEGER` | PK | YES | `-` |
| `bill_id` | `INTEGER` | FK -> `bills.bill_id` | NO | `-` |
| `payment_id` | `INTEGER` | - | YES | `NULL` |
| `base_amount` | `REAL` | - | NO | `0` |
| `cgst_amount` | `REAL` | - | NO | `0` |
| `sgst_amount` | `REAL` | - | NO | `0` |
| `igst_amount` | `REAL` | - | NO | `0` |
| `tax_total` | `REAL` | - | NO | `0` |
| `total_refund` | `REAL` | - | NO | `0` |
| `credit_note_no` | `TEXT` | - | NO | `''` |
| `reason` | `TEXT` | - | YES | `''` |
| `approved_by` | `TEXT` | - | YES | `'system'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `billing_policy_settings`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `setting_key` | `TEXT` | PK | YES | `-` |
| `setting_value_json` | `TEXT` | - | NO | `-` |
| `updated_by` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |

### `bills`
Patient invoices (OPD/IPD/consultation-fee) with charge totals and payment status.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `bill_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `room_charges` | `REAL` | - | NO | `0` |
| `consultation_charges` | `REAL` | - | NO | `0` |
| `medicine_charges` | `REAL` | - | NO | `0` |
| `total_amount` | `REAL` | - | NO | `0` |
| `payment_method` | `TEXT` | - | NO | `-` |
| `payment_status` | `TEXT` | - | NO | `'Pending'` |
| `created_at` | `TEXT` | - | NO | `-` |
| `invoice_no` | `TEXT` | - | YES | `''` |
| `discount_amount` | `REAL` | - | NO | `0.0` |
| `discount_reason` | `TEXT` | - | YES | `''` |
| `refund_reason` | `TEXT` | - | YES | `''` |
| `tariff_items_json` | `TEXT` | - | YES | `'[]'` |
| `package_id` | `INTEGER` | - | YES | `-` |
| `appointment_id` | `INTEGER` | - | YES | `-` |
| `idempotency_key` | `TEXT` | - | YES | `''` |
| `collection_source` | `TEXT` | - | YES | `'billing'` |
| `payer_type` | `TEXT` | - | YES | `'Self'` |
| `coverage_id` | `INTEGER` | - | YES | `NULL` |
| `insurer_share` | `REAL` | - | NO | `0` |
| `patient_share` | `REAL` | - | NO | `0` |
| `subtotal` | `REAL` | - | NO | `0` |
| `discount_total` | `REAL` | - | NO | `0` |
| `discount_reason_code` | `TEXT` | - | YES | `''` |
| `discount_status` | `TEXT` | - | YES | `'None'` |
| `taxable_amount` | `REAL` | - | NO | `0` |
| `cgst_amount` | `REAL` | - | NO | `0` |
| `sgst_amount` | `REAL` | - | NO | `0` |
| `igst_amount` | `REAL` | - | NO | `0` |
| `tax_total` | `REAL` | - | NO | `0` |
| `rounded_total` | `REAL` | - | NO | `0` |
| `created_by` | `TEXT` | - | YES | `-` |
| `updated_by` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |
| `co_pay_amount` | `REAL` | - | NO | `0` |
| `non_payable_amount` | `REAL` | - | NO | `0` |
| `room_rent_excess` | `REAL` | - | NO | `0` |

### `biomedical_equipment`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `equip_id` | `INTEGER` | PK | YES | `-` |
| `equipment_name` | `TEXT` | - | NO | `-` |
| `model` | `TEXT` | - | NO | `-` |
| `serial_number` | `TEXT` | - | NO | `-` |
| `department_id` | `INTEGER` | - | YES | `-` |
| `location` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'In store'` |
| `last_service_date` | `TEXT` | - | YES | `-` |
| `next_service_date` | `TEXT` | - | YES | `-` |
| `calibration_due` | `TEXT` | - | YES | `-` |
| `vendor_contact` | `TEXT` | - | YES | `-` |
| `asset_tag` | `TEXT` | - | YES | `-` |
| `category` | `TEXT` | - | NO | `'Other'` |
| `make` | `TEXT` | - | YES | `-` |
| `serial_no` | `TEXT` | - | YES | `-` |
| `purchase_date` | `TEXT` | - | YES | `-` |
| `purchase_cost` | `REAL` | - | YES | `0` |
| `vendor` | `TEXT` | - | YES | `-` |
| `warranty_expiry` | `TEXT` | - | YES | `-` |
| `amc_vendor` | `TEXT` | - | YES | `-` |
| `amc_expiry` | `TEXT` | - | YES | `-` |
| `calibration_interval_days` | `INTEGER` | - | YES | `365` |
| `last_calibrated_on` | `TEXT` | - | YES | `-` |
| `next_calibration_due` | `TEXT` | - | YES | `-` |
| `criticality` | `TEXT` | - | NO | `'Medium'` |
| `current_location_id` | `INTEGER` | FK -> `equipment_locations.location_id` | YES | `-` |
| `commissioning_status` | `TEXT` | - | NO | `'Accepted'` |
| `commissioned_on` | `TEXT` | - | YES | `-` |
| `commissioned_by` | `TEXT` | - | YES | `-` |
| `po_id` | `INTEGER` | - | YES | `-` |
| `grn_id` | `INTEGER` | - | YES | `-` |

### `blood_donors`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `donor_id` | `INTEGER` | PK | YES | `-` |
| `full_name` | `TEXT` | - | NO | `-` |
| `blood_group` | `TEXT` | - | NO | `-` |
| `phone` | `TEXT` | - | NO | `-` |
| `age` | `INTEGER` | - | NO | `-` |
| `weight_kg` | `REAL` | - | NO | `-` |
| `hemoglobin` | `REAL` | - | NO | `-` |
| `donation_date` | `TEXT` | - | NO | `-` |
| `screening_status` | `TEXT` | - | NO | `'Passed'` |
| `deferral_reason` | `TEXT` | - | YES | `-` |

### `blood_inventory`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `unit_id` | `INTEGER` | PK | YES | `-` |
| `donor_id` | `INTEGER` | FK -> `blood_donors.donor_id` | YES | `-` |
| `blood_group` | `TEXT` | - | NO | `-` |
| `component_type` | `TEXT` | - | NO | `-` |
| `bag_number` | `TEXT` | - | NO | `-` |
| `collection_date` | `TEXT` | - | NO | `-` |
| `expiry_date` | `TEXT` | - | NO | `-` |
| `storage_location` | `TEXT` | - | NO | `'Refrigerator A (2-6 C)'` |
| `status` | `TEXT` | - | NO | `'Available'` |

### `blood_requests`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `request_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `blood_group` | `TEXT` | - | NO | `-` |
| `component_type` | `TEXT` | - | NO | `-` |
| `units_requested` | `INTEGER` | - | NO | `1` |
| `urgency` | `TEXT` | - | NO | `'Routine'` |
| `status` | `TEXT` | - | NO | `'Requested'` |
| `requested_at` | `TEXT` | - | NO | `-` |
| `issued_unit_id` | `INTEGER` | FK -> `blood_inventory.unit_id` | YES | `-` |

### `break_glass_logs`
Emergency break-glass access audit records.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `bg_id` | `INTEGER` | PK | YES | `-` |
| `user_id` | `INTEGER` | - | YES | `-` |
| `username` | `TEXT` | - | NO | `-` |
| `role` | `TEXT` | - | NO | `-` |
| `patient_id` | `INTEGER` | - | YES | `-` |
| `reason` | `TEXT` | - | NO | `-` |
| `duration_minutes` | `INTEGER` | - | NO | `30` |
| `expires_at` | `TEXT` | - | NO | `-` |
| `review_status` | `TEXT` | - | NO | `'Pending Review'` |
| `reviewed_by` | `TEXT` | - | YES | `''` |
| `review_notes` | `TEXT` | - | YES | `''` |
| `reviewed_at` | `TEXT` | - | YES | `''` |
| `created_at` | `TEXT` | - | NO | `-` |

### `capa_actions`
Corrective and Preventive Actions (CAPA) with due dates and verification.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `capa_id` | `INTEGER` | PK | YES | `-` |
| `incident_id` | `INTEGER` | FK -> `quality_incidents.incident_id` | NO | `-` |
| `root_cause` | `TEXT` | - | NO | `-` |
| `corrective_action` | `TEXT` | - | NO | `-` |
| `preventive_action` | `TEXT` | - | NO | `-` |
| `assigned_to` | `TEXT` | - | NO | `-` |
| `due_date` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Open'` |
| `verified_by` | `TEXT` | - | YES | `-` |
| `completed_at` | `TEXT` | - | YES | `-` |

### `cashier_day_end`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `closing_id` | `INTEGER` | PK | YES | `-` |
| `closing_date` | `TEXT` | - | NO | `-` |
| `closed_by` | `TEXT` | - | NO | `-` |
| `total_cash` | `REAL` | - | NO | `0.0` |
| `total_card` | `REAL` | - | NO | `0.0` |
| `total_upi` | `REAL` | - | NO | `0.0` |
| `total_insurance` | `REAL` | - | NO | `0.0` |
| `total_collected` | `REAL` | - | NO | `0.0` |
| `bill_count` | `INTEGER` | - | NO | `0` |
| `notes` | `TEXT` | - | YES | `''` |
| `closed_at` | `TEXT` | - | NO | `-` |

### `claim_status_history`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `history_id` | `INTEGER` | PK | YES | `-` |
| `claim_id` | `INTEGER` | FK -> `insurance_claims.claim_id` | NO | `-` |
| `from_status` | `TEXT` | - | YES | `-` |
| `to_status` | `TEXT` | - | NO | `-` |
| `changed_by` | `TEXT` | - | YES | `-` |
| `changed_at` | `TEXT` | - | NO | `-` |
| `note` | `TEXT` | - | YES | `-` |

### `clinical_orders`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `order_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `doctor_name` | `TEXT` | - | YES | `-` |
| `order_type` | `TEXT` | - | NO | `-` |
| `order_text` | `TEXT` | - | NO | `-` |
| `urgency` | `TEXT` | - | NO | `'Routine'` |
| `status` | `TEXT` | - | NO | `'Ordered'` |
| `ward_id` | `INTEGER` | - | YES | `-` |
| `bed_number` | `TEXT` | - | YES | `-` |
| `ordered_at` | `TEXT` | - | NO | `-` |
| `acknowledged_by` | `TEXT` | - | YES | `-` |
| `acknowledged_at` | `TEXT` | - | YES | `-` |
| `completed_by` | `TEXT` | - | YES | `-` |
| `completed_at` | `TEXT` | - | YES | `-` |
| `execution_notes` | `TEXT` | - | YES | `-` |

### `cssd_cycles`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `cycle_id` | `INTEGER` | PK | YES | `-` |
| `set_name` | `TEXT` | - | NO | `-` |
| `set_code` | `TEXT` | - | NO | `-` |
| `department_name` | `TEXT` | - | NO | `-` |
| `autoclave_id` | `TEXT` | - | NO | `-` |
| `cycle_type` | `TEXT` | - | NO | `-` |
| `temp_c` | `REAL` | - | NO | `-` |
| `pressure_psi` | `REAL` | - | NO | `-` |
| `bio_indicator` | `TEXT` | - | NO | `'Passed (Negative)'` |
| `status` | `TEXT` | - | NO | `'Sterile - Released'` |
| `operator_name` | `TEXT` | - | NO | `-` |
| `cycle_date` | `TEXT` | - | NO | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `defect_log`
TQM defect/bug checksheet log feeding Pareto and SPC analytics.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `defect_id` | `INTEGER` | PK | YES | `-` |
| `category` | `TEXT` | - | NO | `-` |
| `description` | `TEXT` | - | NO | `-` |
| `severity` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Open'` |
| `logged_at` | `TEXT` | - | NO | `-` |

### `departments`
Clinical and operational hospital departments.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `department_id` | `INTEGER` | PK | YES | `-` |
| `name` | `TEXT` | - | NO | `-` |
| `code` | `TEXT` | - | NO | `-` |
| `description` | `TEXT` | - | YES | `-` |
| `head_doctor_id` | `INTEGER` | - | YES | `-` |
| `location` | `TEXT` | - | YES | `-` |
| `phone` | `TEXT` | - | YES | `-` |
| `has_opd` | `INTEGER` | - | NO | `1` |
| `has_ipd` | `INTEGER` | - | NO | `1` |
| `created_at` | `TEXT` | - | NO | `-` |
| `type` | `TEXT` | - | NO | `'Clinical'` |
| `head_of_dept` | `TEXT` | - | NO | `''` |
| `active` | `INTEGER` | - | NO | `1` |

### `dialysis_sessions`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `session_id` | `INTEGER` | PK | YES | `-` |
| `uhid` | `TEXT` | - | NO | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `machine_no` | `TEXT` | - | NO | `-` |
| `dialyzer_type` | `TEXT` | - | NO | `-` |
| `pre_weight` | `REAL` | - | YES | `-` |
| `post_weight` | `REAL` | - | YES | `-` |
| `heparin_units` | `INTEGER` | - | YES | `-` |
| `session_date` | `TEXT` | - | NO | `-` |
| `doctor_name` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Scheduled'` |
| `bill_id` | `INTEGER` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `diet_orders`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `order_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `admission_id` | `INTEGER` | - | YES | `-` |
| `diet_type` | `TEXT` | - | NO | `-` |
| `meal_type` | `TEXT` | - | NO | `-` |
| `allergies` | `TEXT` | - | YES | `-` |
| `calories_kcal` | `INTEGER` | - | YES | `1800` |
| `dietitian_notes` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Ordered'` |
| `delivery_date` | `TEXT` | - | NO | `-` |
| `dietitian_id` | `INTEGER` | - | YES | `-` |

### `discount_rules`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `rule_id` | `INTEGER` | PK | YES | `-` |
| `role` | `TEXT` | - | NO | `-` |
| `max_percent` | `REAL` | - | NO | `0` |
| `max_amount` | `REAL` | - | NO | `0` |
| `active` | `INTEGER` | - | NO | `1` |
| `updated_by` | `TEXT` | - | YES | `'system'` |
| `updated_at` | `TEXT` | - | NO | `-` |

### `doctor_nurse_messages`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `message_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | - | YES | `-` |
| `sender_user_id` | `INTEGER` | FK -> `users.user_id` | NO | `-` |
| `sender_name` | `TEXT` | - | NO | `-` |
| `sender_role` | `TEXT` | - | NO | `-` |
| `recipient_role` | `TEXT` | - | NO | `'All'` |
| `recipient_user_id` | `INTEGER` | - | YES | `-` |
| `department` | `TEXT` | - | YES | `-` |
| `subject` | `TEXT` | - | NO | `-` |
| `message_body` | `TEXT` | - | NO | `-` |
| `urgency` | `TEXT` | - | NO | `'Normal'` |
| `is_read` | `INTEGER` | - | NO | `0` |
| `created_at` | `TEXT` | - | NO | `-` |

### `doctor_profiles`
Extended doctor consultation fee, qualification, and registration details.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `profile_id` | `INTEGER` | PK | YES | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `user_id` | `INTEGER` | FK -> `users.user_id` | YES | `-` |
| `specialization` | `TEXT` | - | NO | `-` |
| `qualifications` | `TEXT` | - | NO | `-` |
| `experience_years` | `INTEGER` | - | NO | `5` |
| `consultation_fee` | `REAL` | - | NO | `500.0` |
| `room_number` | `TEXT` | - | YES | `-` |
| `max_daily_patients` | `INTEGER` | - | NO | `30` |
| `is_available` | `INTEGER` | - | NO | `1` |

### `doctor_schedule`
Doctor OPD shift days, start/end times, and slot duration.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `schedule_id` | `INTEGER` | PK | YES | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `weekday` | `INTEGER` | - | NO | `-` |
| `start_time` | `TEXT` | - | NO | `-` |
| `end_time` | `TEXT` | - | NO | `-` |
| `slot_minutes` | `INTEGER` | - | NO | `15` |
| `created_at` | `TEXT` | - | NO | `-` |

### `doctors`
Registered medical practitioners, departments, and availability.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `doctor_id` | `INTEGER` | PK | YES | `-` |
| `full_name` | `TEXT` | - | NO | `-` |
| `department` | `TEXT` | - | NO | `-` |
| `phone` | `TEXT` | - | NO | `-` |
| `created_at` | `TEXT` | - | NO | `-` |
| `is_active` | `INTEGER` | - | NO | `1` |

### `emergency_cases`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `emergency_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | YES | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `triage_color` | `TEXT` | - | NO | `-` |
| `chief_complaint` | `TEXT` | - | NO | `-` |
| `vitals_summary` | `TEXT` | - | YES | `-` |
| `trauma_details` | `TEXT` | - | YES | `-` |
| `attending_doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | YES | `-` |
| `arrival_mode` | `TEXT` | - | NO | `'Walk-in'` |
| `arrival_time` | `TEXT` | - | NO | `-` |
| `disposition` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Active'` |

### `encounter_diagnoses`
Normalized diagnoses (primary/secondary + optional ICD-10) per encounter.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `diagnosis_id` | `INTEGER` | PK | YES | `-` |
| `encounter_id` | `INTEGER` | FK -> `encounters.encounter_id` | NO | `-` |
| `diagnosis_text` | `TEXT` | - | NO | `-` |
| `icd10_code` | `TEXT` | - | YES | `NULL` |
| `is_primary` | `INTEGER` | - | NO | `1` |
| `created_by` | `TEXT` | - | YES | `'doctor'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `encounters`
Clinical SOAP/specialty consultation notes with diagnosis and follow-up date.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `encounter_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `appointment_id` | `INTEGER` | - | YES | `-` |
| `encounter_date` | `TEXT` | - | NO | `-` |
| `chief_complaint` | `TEXT` | - | NO | `-` |
| `history_illness` | `TEXT` | - | YES | `-` |
| `examination` | `TEXT` | - | YES | `-` |
| `diagnosis` | `TEXT` | - | NO | `-` |
| `plan` | `TEXT` | - | YES | `-` |
| `doctor_notes` | `TEXT` | - | YES | `-` |
| `follow_up_date` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |
| `specialty` | `TEXT` | - | NO | `'General SOAP'` |
| `specialty_data` | `TEXT` | - | NO | `'{}'` |
| `created_by` | `TEXT` | - | YES | `-` |
| `updated_by` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |

### `equipment_locations`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `location_id` | `INTEGER` | PK | YES | `-` |
| `name` | `TEXT` | - | NO | `-` |
| `location_type` | `TEXT` | - | NO | `-` |
| `department_id` | `INTEGER` | FK -> `departments.department_id` | YES | `-` |
| `is_active` | `INTEGER` | - | NO | `1` |

### `equipment_maintenance_log`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `log_id` | `INTEGER` | PK | YES | `-` |
| `equipment_id` | `INTEGER` | FK -> `biomedical_equipment.equip_id` | NO | `-` |
| `type` | `TEXT` | - | NO | `-` |
| `performed_on` | `TEXT` | - | NO | `-` |
| `performed_by` | `TEXT` | - | NO | `-` |
| `vendor` | `TEXT` | - | YES | `-` |
| `cost` | `REAL` | - | YES | `0` |
| `notes` | `TEXT` | - | YES | `-` |
| `next_due` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | YES | `-` |

### `equipment_movements`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `move_id` | `INTEGER` | PK | YES | `-` |
| `equipment_id` | `INTEGER` | FK -> `biomedical_equipment.equip_id` | NO | `-` |
| `movement_type` | `TEXT` | - | NO | `-` |
| `from_location_id` | `INTEGER` | FK -> `equipment_locations.location_id` | YES | `-` |
| `to_location_id` | `INTEGER` | FK -> `equipment_locations.location_id` | YES | `-` |
| `moved_by` | `TEXT` | - | NO | `-` |
| `received_by` | `TEXT` | - | YES | `-` |
| `moved_at` | `TEXT` | - | NO | `-` |
| `expected_return_at` | `TEXT` | - | YES | `-` |
| `returned_at` | `TEXT` | - | YES | `-` |
| `purpose` | `TEXT` | - | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | YES | `-` |
| `condition_out` | `TEXT` | - | YES | `-` |
| `condition_in` | `TEXT` | - | YES | `-` |
| `notes` | `TEXT` | - | YES | `-` |

### `equipment_po_items`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `item_id` | `INTEGER` | PK | YES | `-` |
| `po_id` | `INTEGER` | FK -> `equipment_purchase_orders.po_id` | NO | `-` |
| `equipment_name` | `TEXT` | - | NO | `-` |
| `category` | `TEXT` | - | NO | `'Other'` |
| `quantity_ordered` | `INTEGER` | - | NO | `-` |
| `quantity_received` | `INTEGER` | - | NO | `0` |
| `unit_cost` | `REAL` | - | NO | `0` |
| `calibration_interval_days` | `INTEGER` | - | YES | `-` |

### `equipment_purchase_orders`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `po_id` | `INTEGER` | PK | YES | `-` |
| `po_no` | `TEXT` | - | NO | `-` |
| `supplier_name` | `TEXT` | - | NO | `-` |
| `order_date` | `TEXT` | - | NO | `-` |
| `expected_delivery_date` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Ordered'` |
| `ordered_by` | `TEXT` | - | NO | `-` |
| `notes` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |

### `equipment_receipt_items`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `receipt_item_id` | `INTEGER` | PK | YES | `-` |
| `grn_id` | `INTEGER` | FK -> `equipment_receipts.grn_id` | NO | `-` |
| `po_item_id` | `INTEGER` | FK -> `equipment_po_items.item_id` | NO | `-` |
| `qty_received` | `INTEGER` | - | NO | `-` |
| `serial_numbers` | `TEXT` | - | YES | `-` |

### `equipment_receipts`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `grn_id` | `INTEGER` | PK | YES | `-` |
| `po_id` | `INTEGER` | FK -> `equipment_purchase_orders.po_id` | NO | `-` |
| `received_on` | `TEXT` | - | NO | `-` |
| `received_by` | `TEXT` | - | NO | `-` |
| `supplier_invoice_no` | `TEXT` | - | YES | `-` |
| `challan_no` | `TEXT` | - | YES | `-` |
| `condition` | `TEXT` | - | NO | `'OK'` |
| `notes` | `TEXT` | - | YES | `-` |
| `receiving_location_id` | `INTEGER` | FK -> `equipment_locations.location_id` | YES | `-` |
| `created_at` | `TEXT` | - | YES | `-` |

### `facility_safety_checklists`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `check_id` | `INTEGER` | PK | YES | `-` |
| `inspection_date` | `TEXT` | - | NO | `-` |
| `inspector_name` | `TEXT` | - | NO | `-` |
| `o2_manifold_psi` | `REAL` | - | NO | `-` |
| `n2o_psi` | `REAL` | - | NO | `-` |
| `vacuum_bar` | `REAL` | - | NO | `-` |
| `fire_extinguishers_ok` | `INTEGER` | - | NO | `1` |
| `smoke_alarms_ok` | `INTEGER` | - | NO | `1` |
| `emergency_exits_clear` | `INTEGER` | - | NO | `1` |
| `status` | `TEXT` | - | NO | `'Compliant'` |
| `remarks` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `facility_tickets`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `ticket_id` | `INTEGER` | PK | YES | `-` |
| `department_id` | `INTEGER` | - | YES | `-` |
| `ward_id` | `INTEGER` | - | YES | `-` |
| `location` | `TEXT` | - | NO | `-` |
| `issue_category` | `TEXT` | - | NO | `-` |
| `description` | `TEXT` | - | NO | `-` |
| `urgency` | `TEXT` | - | NO | `'Medium'` |
| `status` | `TEXT` | - | NO | `'Open'` |
| `reported_by` | `TEXT` | - | NO | `-` |
| `assigned_to` | `TEXT` | - | YES | `-` |
| `reported_at` | `TEXT` | - | NO | `-` |
| `resolved_at` | `TEXT` | - | YES | `-` |
| `equipment_id` | `INTEGER` | FK -> `biomedical_equipment.equip_id` | YES | `-` |

### `follow_ups`
Structured patient follow-up plan linked to encounter, doctor, and optional booked appointment.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `follow_up_id` | `INTEGER` | PK | YES | `-` |
| `encounter_id` | `INTEGER` | FK -> `encounters.encounter_id` | NO | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `due_date` | `TEXT` | - | NO | `-` |
| `reason` | `TEXT` | - | YES | `''` |
| `status` | `TEXT` | - | NO | `'Planned'` |
| `appointment_id` | `INTEGER` | FK -> `appointments.appointment_id` | YES | `NULL` |
| `created_at` | `TEXT` | - | NO | `-` |

### `formulary`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `formulary_id` | `INTEGER` | PK | YES | `-` |
| `name` | `TEXT` | - | NO | `-` |
| `form` | `TEXT` | - | NO | `-` |
| `strength` | `TEXT` | - | NO | `-` |
| `category` | `TEXT` | - | NO | `-` |
| `allergy_class` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `gst_rules`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `rule_id` | `INTEGER` | PK | YES | `-` |
| `applies_to` | `TEXT` | - | NO | `-` |
| `condition_json` | `TEXT` | - | NO | `'{}'` |
| `rate` | `REAL` | - | NO | `0` |
| `active` | `INTEGER` | - | NO | `0` |
| `note` | `TEXT` | - | NO | `'verify with a chartered accountant'` |
| `updated_by` | `TEXT` | - | YES | `'system'` |
| `updated_at` | `TEXT` | - | NO | `-` |
| `effective_from` | `TEXT` | - | YES | `-` |
| `notes` | `TEXT` | - | YES | `-` |

### `health_packages`
Bundled preventive/OPD health checkup packages.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `package_id` | `INTEGER` | PK | YES | `-` |
| `package_name` | `TEXT` | - | NO | `-` |
| `code` | `TEXT` | - | NO | `-` |
| `description` | `TEXT` | - | YES | `-` |
| `price` | `REAL` | - | NO | `-` |
| `tests_included` | `TEXT` | - | NO | `-` |
| `active` | `INTEGER` | - | NO | `1` |
| `created_at` | `TEXT` | - | NO | `-` |

### `hospital_licenses`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `licence_id` | `INTEGER` | PK | YES | `-` |
| `licence_type` | `TEXT` | - | NO | `-` |
| `licence_no` | `TEXT` | - | NO | `-` |
| `issuing_authority` | `TEXT` | - | NO | `-` |
| `issued_on` | `TEXT` | - | YES | `-` |
| `valid_until` | `TEXT` | - | NO | `-` |
| `reminder_days` | `INTEGER` | - | NO | `60` |
| `note` | `TEXT` | - | YES | `-` |
| `document_ref` | `TEXT` | - | YES | `-` |
| `created_by` | `TEXT` | - | YES | `-` |
| `updated_by` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |
| `holder_name` | `TEXT` | - | YES | `-` |
| `responsible_user_id` | `INTEGER` | - | YES | `-` |
| `responsible_role` | `TEXT` | - | YES | `-` |
| `authority_contact` | `TEXT` | - | YES | `-` |

### `hospital_profile`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `profile_id` | `INTEGER` | PK | YES | `-` |
| `hospital_name` | `TEXT` | - | NO | `-` |
| `address` | `TEXT` | - | YES | `''` |
| `phone` | `TEXT` | - | YES | `''` |
| `registration_no` | `TEXT` | - | YES | `''` |
| `tagline` | `TEXT` | - | YES | `''` |
| `logo_data` | `TEXT` | - | YES | `''` |
| `is_setup_complete` | `INTEGER` | - | NO | `0` |
| `created_at` | `TEXT` | - | NO | `-` |
| `updated_at` | `TEXT` | - | NO | `-` |
| `gstin` | `TEXT` | - | YES | `NULL` |
| `pan` | `TEXT` | - | YES | `NULL` |
| `state_code` | `TEXT` | - | YES | `NULL` |
| `discounts_enabled` | `INTEGER` | - | NO | `1` |

### `housekeeping_tasks`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `task_id` | `INTEGER` | PK | YES | `-` |
| `room_id` | `INTEGER` | FK -> `rooms.room_id` | YES | `-` |
| `ward_id` | `INTEGER` | - | YES | `-` |
| `area_name` | `TEXT` | - | NO | `-` |
| `task_type` | `TEXT` | - | NO | `-` |
| `priority` | `TEXT` | - | NO | `'Routine'` |
| `status` | `TEXT` | - | NO | `'Pending'` |
| `assigned_to` | `TEXT` | - | YES | `-` |
| `requested_by` | `TEXT` | - | NO | `-` |
| `requested_at` | `TEXT` | - | NO | `-` |
| `completed_at` | `TEXT` | - | YES | `-` |
| `notes` | `TEXT` | - | YES | `-` |

### `icu_monitoring_logs`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `log_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `bed_id` | `INTEGER` | - | YES | `-` |
| `ventilator_mode` | `TEXT` | - | YES | `-` |
| `fio2` | `REAL` | - | YES | `-` |
| `peep` | `REAL` | - | YES | `-` |
| `cvp` | `REAL` | - | YES | `-` |
| `gcs_score` | `INTEGER` | - | YES | `-` |
| `urine_output_ml` | `REAL` | - | YES | `-` |
| `infusion_rates` | `TEXT` | - | YES | `-` |
| `recorded_at` | `TEXT` | - | NO | `-` |
| `recorded_by` | `TEXT` | - | NO | `-` |

### `infection_control_surveillance`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `surveillance_id` | `INTEGER` | PK | YES | `-` |
| `uhid` | `TEXT` | - | NO | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `infection_type` | `TEXT` | - | NO | `-` |
| `organism_isolated` | `TEXT` | - | YES | `-` |
| `ward_name` | `TEXT` | - | NO | `-` |
| `isolation_flag` | `TEXT` | - | NO | `'Contact Precaution'` |
| `status` | `TEXT` | - | NO | `'Active Surveillance'` |
| `onset_date` | `TEXT` | - | NO | `-` |
| `reported_by` | `TEXT` | - | NO | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `insurance_claims`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `claim_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `bill_id` | `INTEGER` | FK -> `bills.bill_id` | YES | `-` |
| `tpa_name` | `TEXT` | - | NO | `-` |
| `policy_number` | `TEXT` | - | NO | `-` |
| `claim_amount` | `REAL` | - | NO | `-` |
| `approved_amount` | `REAL` | - | YES | `0` |
| `pre_auth_status` | `TEXT` | - | NO | `'Pending'` |
| `pre_auth_number` | `TEXT` | - | YES | `-` |
| `claim_status` | `TEXT` | - | NO | `'Draft'` |
| `submission_date` | `TEXT` | - | YES | `-` |
| `settled_date` | `TEXT` | - | YES | `-` |
| `notes` | `TEXT` | - | YES | `-` |
| `preauth_requested_amount` | `REAL` | - | YES | `0` |
| `preauth_approved_amount` | `REAL` | - | YES | `0` |
| `preauth_enhancement_amount` | `REAL` | - | YES | `0` |
| `utr_reference` | `TEXT` | - | YES | `-` |
| `settled_amount` | `REAL` | - | YES | `0` |
| `deduction_amount` | `REAL` | - | YES | `0` |
| `deduction_reason` | `TEXT` | - | YES | `-` |
| `checklist_json` | `TEXT` | - | YES | `'{}'` |

### `inventory_items`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `item_id` | `INTEGER` | PK | YES | `-` |
| `item_code` | `TEXT` | - | NO | `-` |
| `item_name` | `TEXT` | - | NO | `-` |
| `category` | `TEXT` | - | NO | `-` |
| `unit` | `TEXT` | - | NO | `'Pieces'` |
| `stock_qty` | `INTEGER` | - | NO | `0` |
| `reorder_level` | `INTEGER` | - | NO | `20` |
| `unit_cost` | `REAL` | - | NO | `0` |
| `location` | `TEXT` | - | NO | `'Central Store Rack A'` |
| `last_restocked` | `TEXT` | - | YES | `-` |

### `inventory_transactions`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `txn_id` | `INTEGER` | PK | YES | `-` |
| `item_id` | `INTEGER` | FK -> `inventory_items.item_id` | NO | `-` |
| `txn_type` | `TEXT` | - | NO | `-` |
| `qty` | `INTEGER` | - | NO | `-` |
| `ward_id` | `INTEGER` | - | YES | `-` |
| `reference_no` | `TEXT` | - | YES | `-` |
| `performed_by` | `TEXT` | - | NO | `-` |
| `notes` | `TEXT` | - | YES | `-` |
| `txn_date` | `TEXT` | - | NO | `-` |

### `lab_status_history`
Immutable audit trail of lab order status transitions.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `history_id` | `INTEGER` | PK | YES | `-` |
| `test_id` | `INTEGER` | FK -> `lab_tests.test_id` | NO | `-` |
| `from_status` | `TEXT` | - | YES | `-` |
| `to_status` | `TEXT` | - | NO | `-` |
| `changed_by` | `TEXT` | - | NO | `'system'` |
| `changed_at` | `TEXT` | - | NO | `-` |
| `reason` | `TEXT` | - | YES | `-` |

### `lab_test_catalog`
Master catalog of laboratory tests, reference intervals, units, and prices.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `catalog_id` | `INTEGER` | PK | YES | `-` |
| `test_code` | `TEXT` | - | NO | `-` |
| `test_name` | `TEXT` | - | NO | `-` |
| `category` | `TEXT` | - | NO | `-` |
| `unit` | `TEXT` | - | NO | `-` |
| `ref_min` | `REAL` | - | NO | `0.0` |
| `ref_max` | `REAL` | - | NO | `0.0` |
| `price` | `REAL` | - | NO | `300.0` |
| `is_active` | `INTEGER` | - | NO | `1` |
| `created_at` | `TEXT` | - | NO | `-` |

### `lab_tests`
Diagnostic lab orders, specimen barcode, status workflow, and quantitative results.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `test_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `test_name` | `TEXT` | - | NO | `-` |
| `category` | `TEXT` | - | NO | `-` |
| `result_value` | `REAL` | - | YES | `-` |
| `unit` | `TEXT` | - | NO | `-` |
| `ref_min` | `REAL` | - | NO | `-` |
| `ref_max` | `REAL` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Ordered'` |
| `abnormal_flag` | `INTEGER` | - | NO | `0` |
| `notes` | `TEXT` | - | YES | `-` |
| `sample_collected_at` | `TEXT` | - | YES | `-` |
| `verified_by` | `TEXT` | - | YES | `-` |
| `verified_at` | `TEXT` | - | YES | `-` |
| `bill_id` | `INTEGER` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |
| `completed_at` | `TEXT` | - | YES | `-` |
| `sample_barcode` | `TEXT` | - | YES | `-` |
| `created_by` | `TEXT` | - | YES | `-` |
| `updated_by` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |

### `laundry_linen`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `linen_id` | `INTEGER` | PK | YES | `-` |
| `ward_name` | `TEXT` | - | NO | `-` |
| `linen_type` | `TEXT` | - | NO | `-` |
| `qty_clean` | `INTEGER` | - | NO | `0` |
| `qty_soiled` | `INTEGER` | - | NO | `0` |
| `qty_dispatched` | `INTEGER` | - | NO | `0` |
| `status` | `TEXT` | - | NO | `'In Circulation'` |
| `updated_at` | `TEXT` | - | NO | `-` |

### `login_attempts`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `username` | `TEXT` | PK | YES | `-` |
| `failed_count` | `INTEGER` | - | NO | `0` |
| `last_failed_at` | `REAL` | - | NO | `-` |
| `locked_until` | `REAL` | - | NO | `0` |

### `maternity_nursery`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `delivery_id` | `INTEGER` | PK | YES | `-` |
| `mother_uhid` | `TEXT` | - | NO | `-` |
| `mother_name` | `TEXT` | - | NO | `-` |
| `baby_gender` | `TEXT` | - | NO | `-` |
| `birth_weight_kg` | `REAL` | - | NO | `-` |
| `birth_datetime` | `TEXT` | - | NO | `-` |
| `apgar_1min` | `INTEGER` | - | YES | `-` |
| `apgar_5min` | `INTEGER` | - | YES | `-` |
| `delivery_type` | `TEXT` | - | NO | `-` |
| `pediatrician_name` | `TEXT` | - | NO | `-` |
| `nursery_bed` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Delivered'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `medical_certificates`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `cert_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `doctor_id` | `INTEGER` | - | YES | `-` |
| `cert_type` | `TEXT` | - | NO | `-` |
| `start_date` | `TEXT` | - | YES | `''` |
| `end_date` | `TEXT` | - | YES | `''` |
| `diagnosis_summary` | `TEXT` | - | NO | `''` |
| `remarks` | `TEXT` | - | YES | `''` |
| `issued_by` | `TEXT` | - | NO | `-` |
| `issued_at` | `TEXT` | - | NO | `-` |

### `medical_records`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `record_id` | `INTEGER` | PK | YES | `-` |
| `uhid` | `TEXT` | - | NO | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `icd_code` | `TEXT` | - | YES | `-` |
| `diagnosis` | `TEXT` | - | YES | `-` |
| `location_shelf` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Archived'` |
| `requested_by` | `TEXT` | - | YES | `-` |
| `issue_date` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `medicines`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `medicine_id` | `INTEGER` | PK | YES | `-` |
| `name` | `TEXT` | - | NO | `-` |
| `category` | `TEXT` | - | NO | `-` |
| `stock_qty` | `INTEGER` | - | NO | `0` |
| `unit_price` | `REAL` | - | NO | `0` |
| `reorder_level` | `INTEGER` | - | NO | `10` |
| `batch_no` | `TEXT` | - | NO | `'BAT-2026-01'` |
| `expiry_date` | `TEXT` | - | NO | `'2027-12-31'` |

### `morbid_mortality_reviews`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `review_id` | `INTEGER` | PK | YES | `-` |
| `uhid` | `TEXT` | - | NO | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `death_date` | `TEXT` | - | NO | `-` |
| `department` | `TEXT` | - | NO | `-` |
| `primary_diagnosis` | `TEXT` | - | NO | `-` |
| `complication` | `TEXT` | - | NO | `-` |
| `root_cause` | `TEXT` | - | NO | `-` |
| `preventability` | `TEXT` | - | NO | `'Potentially Preventable'` |
| `committee_chair` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Under Review'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `mortuary_register`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `case_id` | `INTEGER` | PK | YES | `-` |
| `deceased_uhid` | `TEXT` | - | YES | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `age` | `INTEGER` | - | YES | `-` |
| `gender` | `TEXT` | - | YES | `-` |
| `cause_of_death` | `TEXT` | - | YES | `-` |
| `date_time_of_death` | `TEXT` | - | NO | `-` |
| `freezer_number` | `TEXT` | - | NO | `-` |
| `claimant_name` | `TEXT` | - | YES | `-` |
| `id_proof_type` | `TEXT` | - | YES | `-` |
| `release_date` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Admitted'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `notifications`
In-app notifications for doctors, nurses, and staff.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `notification_id` | `INTEGER` | PK | YES | `-` |
| `user_id` | `INTEGER` | - | YES | `-` |
| `role` | `TEXT` | - | NO | `'All'` |
| `title` | `TEXT` | - | NO | `-` |
| `message` | `TEXT` | - | NO | `-` |
| `type` | `TEXT` | - | NO | `'INFO'` |
| `is_read` | `INTEGER` | - | NO | `0` |
| `link` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `nurse_assignments`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `id` | `INTEGER` | PK | YES | `-` |
| `nurse_user_id` | `INTEGER` | FK -> `users.user_id` | NO | `-` |
| `department_id` | `INTEGER` | FK -> `departments.department_id` | NO | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | YES | `-` |
| `shift` | `TEXT` | - | NO | `-` |
| `start_date` | `TEXT` | - | NO | `-` |
| `end_date` | `TEXT` | - | YES | `-` |
| `is_active` | `INTEGER` | - | NO | `1` |
| `created_by` | `TEXT` | - | NO | `'system'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `nurse_profiles`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `nurse_profile_id` | `INTEGER` | PK | YES | `-` |
| `staff_id` | `INTEGER` | FK -> `staff.staff_id` | YES | `-` |
| `user_id` | `INTEGER` | FK -> `users.user_id` | NO | `-` |
| `ward_id` | `INTEGER` | FK -> `wards.ward_id` | YES | `-` |
| `department` | `TEXT` | - | NO | `-` |
| `shift` | `TEXT` | - | NO | `'Morning'` |
| `qualifications` | `TEXT` | - | YES | `-` |
| `assigned_patients` | `TEXT` | - | YES | `''` |

### `nursing_mar`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `mar_id` | `INTEGER` | PK | YES | `-` |
| `admission_id` | `INTEGER` | - | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `prescription_id` | `INTEGER` | FK -> `prescriptions.prescription_id` | YES | `-` |
| `medicine_name` | `TEXT` | - | NO | `-` |
| `dosage` | `TEXT` | - | NO | `-` |
| `route` | `TEXT` | - | NO | `'Oral'` |
| `scheduled_time` | `TEXT` | - | NO | `-` |
| `administered_time` | `TEXT` | - | YES | `-` |
| `administered_by` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Scheduled'` |
| `vital_check` | `TEXT` | - | YES | `-` |
| `notes` | `TEXT` | - | YES | `-` |

### `opd_desk_departments`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `desk_id` | `INTEGER` | PK, FK -> `opd_desks.desk_id` | NO | `-` |
| `department_id` | `INTEGER` | PK, FK -> `departments.department_id` | NO | `-` |

### `opd_desk_users`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `desk_id` | `INTEGER` | PK, FK -> `opd_desks.desk_id` | NO | `-` |
| `user_id` | `INTEGER` | PK, FK -> `users.user_id` | NO | `-` |

### `opd_desks`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `desk_id` | `INTEGER` | PK | YES | `-` |
| `desk_code` | `TEXT` | - | NO | `-` |
| `desk_name` | `TEXT` | - | NO | `-` |
| `location` | `TEXT` | - | YES | `'Ground Floor - OPD'` |
| `is_general_fallback` | `INTEGER` | - | NO | `0` |
| `is_active` | `INTEGER` | - | NO | `1` |
| `created_at` | `TEXT` | - | NO | `-` |

### `opd_queue`
Live OPD check-in tokens, triage priority, call/start/complete timestamps.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `queue_id` | `INTEGER` | PK | YES | `-` |
| `appointment_id` | `INTEGER` | - | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `department_id` | `INTEGER` | FK -> `departments.department_id` | YES | `-` |
| `token_number` | `INTEGER` | - | NO | `-` |
| `token_display` | `TEXT` | - | NO | `''` |
| `queue_date` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Waiting'` |
| `check_in_time` | `TEXT` | - | NO | `-` |
| `call_time` | `TEXT` | - | YES | `-` |
| `consult_start_time` | `TEXT` | - | YES | `-` |
| `consult_end_time` | `TEXT` | - | YES | `-` |
| `complete_time` | `TEXT` | - | YES | `-` |
| `vital_id` | `INTEGER` | - | YES | `-` |
| `priority` | `TEXT` | - | NO | `'Normal'` |

### `ot_schedules`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `ot_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `procedure_name` | `TEXT` | - | NO | `-` |
| `surgeon_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `anesthetist_name` | `TEXT` | - | NO | `-` |
| `ot_room` | `TEXT` | - | NO | `-` |
| `scheduled_start` | `TEXT` | - | NO | `-` |
| `scheduled_end` | `TEXT` | - | NO | `-` |
| `pre_op_checklist_ok` | `INTEGER` | - | NO | `0` |
| `post_op_checklist_ok` | `INTEGER` | - | NO | `0` |
| `anesthesia_type` | `TEXT` | - | NO | `'General'` |
| `status` | `TEXT` | - | NO | `'Scheduled'` |
| `notes` | `TEXT` | - | YES | `-` |

### `patient_consents`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `consent_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `template_name` | `TEXT` | - | NO | `-` |
| `version` | `TEXT` | - | NO | `'v1.0'` |
| `signed_by` | `TEXT` | - | NO | `-` |
| `witness_name` | `TEXT` | - | YES | `''` |
| `notes` | `TEXT` | - | YES | `''` |
| `status` | `TEXT` | - | NO | `'Signed'` |
| `signed_at` | `TEXT` | - | NO | `-` |

### `patient_coverages`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `coverage_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `coverage_type` | `TEXT` | - | NO | `'Private Insurance'` |
| `provider_name` | `TEXT` | - | NO | `''` |
| `card_or_policy_no` | `TEXT` | - | NO | `''` |
| `member_id` | `TEXT` | - | YES | `''` |
| `holder_name` | `TEXT` | - | YES | `''` |
| `relation` | `TEXT` | - | YES | `'Self'` |
| `valid_from` | `TEXT` | - | YES | `''` |
| `valid_to` | `TEXT` | - | YES | `''` |
| `sum_insured` | `REAL` | - | YES | `NULL` |
| `co_pay_percent` | `REAL` | - | NO | `0` |
| `status` | `TEXT` | - | NO | `'Unverified'` |
| `verified_by` | `TEXT` | - | YES | `NULL` |
| `verified_at` | `TEXT` | - | YES | `NULL` |
| `document_note` | `TEXT` | - | YES | `''` |
| `created_by` | `TEXT` | - | YES | `'staff'` |
| `created_at` | `TEXT` | - | NO | `-` |
| `room_rent_limit_per_day` | `REAL` | - | YES | `-` |
| `non_payable_note` | `TEXT` | - | YES | `-` |

### `patient_feedback`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `feedback_id` | `INTEGER` | PK | YES | `-` |
| `uhid` | `TEXT` | - | YES | `-` |
| `patient_name` | `TEXT` | - | YES | `-` |
| `department` | `TEXT` | - | NO | `-` |
| `rating` | `INTEGER` | - | NO | `-` |
| `comments` | `TEXT` | - | NO | `-` |
| `category` | `TEXT` | - | NO | `'Care Quality'` |
| `status` | `TEXT` | - | NO | `'Open'` |
| `resolution_notes` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |
| `auto_capa_id` | `INTEGER` | - | YES | `-` |

### `patient_identifiers`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `identifier_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `id_type` | `TEXT` | - | NO | `-` |
| `id_value` | `TEXT` | - | NO | `-` |
| `verified_at` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `patient_merge_history`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `merge_id` | `INTEGER` | PK | YES | `-` |
| `primary_patient_id` | `INTEGER` | - | NO | `-` |
| `merged_patient_id` | `INTEGER` | - | NO | `-` |
| `merged_snapshot_json` | `TEXT` | - | NO | `-` |
| `reassigned_ids_json` | `TEXT` | - | NO | `'{}'` |
| `merged_by` | `TEXT` | - | NO | `-` |
| `merged_at` | `TEXT` | - | NO | `-` |
| `undo_expires_at` | `TEXT` | - | NO | `-` |
| `undone_by` | `TEXT` | - | YES | `''` |
| `undone_at` | `TEXT` | - | YES | `''` |
| `status` | `TEXT` | - | NO | `'Merged'` |

### `patients`
Master patient demographic and clinical profile (UHID, ABHA, room assignment, soft-delete flag).

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `patient_id` | `INTEGER` | PK | YES | `-` |
| `uhid` | `TEXT` | - | YES | `-` |
| `abha_number` | `TEXT` | - | YES | `-` |
| `full_name` | `TEXT` | - | NO | `-` |
| `gender` | `TEXT` | - | NO | `-` |
| `dob` | `TEXT` | - | NO | `-` |
| `blood_group` | `TEXT` | - | NO | `-` |
| `phone` | `TEXT` | - | NO | `-` |
| `address` | `TEXT` | - | YES | `-` |
| `allergies` | `TEXT` | - | NO | `'None'` |
| `room_id` | `INTEGER` | FK -> `rooms.room_id` | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |
| `updated_at` | `TEXT` | - | NO | `-` |
| `is_active` | `INTEGER` | - | NO | `1` |
| `deactivated_at` | `TEXT` | - | YES | `''` |
| `deactivated_by` | `TEXT` | - | YES | `''` |
| `deactivate_reason` | `TEXT` | - | YES | `''` |

### `payments`
Normalized payment and refund ledger rows per bill (supports partial payments).

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `payment_id` | `INTEGER` | PK | YES | `-` |
| `bill_id` | `INTEGER` | FK -> `bills.bill_id` | NO | `-` |
| `amount` | `REAL` | - | NO | `0` |
| `method` | `TEXT` | - | NO | `'Cash'` |
| `reference` | `TEXT` | - | YES | `''` |
| `status` | `TEXT` | - | NO | `'Paid'` |
| `paid_at` | `TEXT` | - | NO | `-` |
| `received_by` | `TEXT` | - | YES | `'system'` |
| `idempotency_key` | `TEXT` | - | YES | `NULL` |
| `created_at` | `TEXT` | - | NO | `-` |

### `payroll_runs`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `payroll_id` | `INTEGER` | PK | YES | `-` |
| `staff_id` | `INTEGER` | FK -> `staff.staff_id` | NO | `-` |
| `pay_period` | `TEXT` | - | NO | `-` |
| `shifts_worked` | `INTEGER` | - | NO | `0` |
| `leave_days` | `INTEGER` | - | NO | `0` |
| `base_pay` | `REAL` | - | NO | `0.0` |
| `deductions` | `REAL` | - | NO | `0.0` |
| `net_pay` | `REAL` | - | NO | `0.0` |
| `status` | `TEXT` | - | NO | `'Generated'` |
| `generated_by` | `TEXT` | - | NO | `-` |
| `generated_at` | `TEXT` | - | NO | `-` |

### `pending_approvals`
Four-eyes Segregation of Duties (SoD) approval queue.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `approval_id` | `INTEGER` | PK | YES | `-` |
| `action_type` | `TEXT` | - | NO | `-` |
| `target_table` | `TEXT` | - | NO | `-` |
| `target_id` | `INTEGER` | - | YES | `-` |
| `payload_json` | `TEXT` | - | NO | `'{}'` |
| `requested_by` | `TEXT` | - | NO | `-` |
| `requester_role` | `TEXT` | - | NO | `-` |
| `approved_by` | `TEXT` | - | YES | `-` |
| `approver_role` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Pending'` |
| `decision_reason` | `TEXT` | - | YES | `''` |
| `created_at` | `TEXT` | - | NO | `-` |
| `decided_at` | `TEXT` | - | YES | `''` |

### `pharmacy_returns`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `return_id` | `INTEGER` | PK | YES | `-` |
| `bill_id` | `INTEGER` | - | YES | `-` |
| `patient_id` | `INTEGER` | - | YES | `-` |
| `uhid` | `TEXT` | - | NO | `-` |
| `medicine_name` | `TEXT` | - | NO | `-` |
| `qty_returned` | `INTEGER` | - | NO | `-` |
| `refund_amount` | `REAL` | - | NO | `-` |
| `return_reason` | `TEXT` | - | NO | `-` |
| `approved_by` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Approved'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `physiotherapy_sessions`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `session_id` | `INTEGER` | PK | YES | `-` |
| `uhid` | `TEXT` | - | NO | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `diagnosis` | `TEXT` | - | NO | `-` |
| `protocol` | `TEXT` | - | NO | `-` |
| `session_number` | `INTEGER` | - | NO | `1` |
| `total_sessions` | `INTEGER` | - | NO | `10` |
| `therapist_name` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Scheduled'` |
| `bill_id` | `INTEGER` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `prescriptions`
Medication orders authored by doctors against the Drug Formulary.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `prescription_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `appointment_id` | `INTEGER` | FK -> `appointments.appointment_id` | YES | `-` |
| `medicine_id` | `INTEGER` | FK -> `medicines.medicine_id` | NO | `-` |
| `dosage` | `TEXT` | - | NO | `-` |
| `frequency` | `TEXT` | - | NO | `-` |
| `duration_days` | `INTEGER` | - | NO | `5` |
| `instructions` | `TEXT` | - | YES | `-` |
| `prescribed_date` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Active'` |
| `safety_alerts_json` | `TEXT` | - | YES | `'[]'` |
| `override_reason` | `TEXT` | - | YES | `''` |
| `overridden_by` | `TEXT` | - | YES | `''` |
| `created_by` | `TEXT` | - | YES | `-` |
| `updated_by` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |

### `purchase_orders`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `po_id` | `INTEGER` | PK | YES | `-` |
| `medicine_id` | `INTEGER` | FK -> `medicines.medicine_id` | NO | `-` |
| `supplier_name` | `TEXT` | - | NO | `-` |
| `order_qty` | `INTEGER` | - | NO | `-` |
| `unit_cost` | `REAL` | - | NO | `-` |
| `total_cost` | `REAL` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Pending'` |
| `order_date` | `TEXT` | - | NO | `-` |
| `received_date` | `TEXT` | - | YES | `-` |

### `quality_audits`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `audit_id` | `INTEGER` | PK | YES | `-` |
| `department` | `TEXT` | - | NO | `-` |
| `standard_code` | `TEXT` | - | NO | `-` |
| `criterion` | `TEXT` | - | NO | `-` |
| `score` | `INTEGER` | - | NO | `-` |
| `max_score` | `INTEGER` | - | NO | `10` |
| `compliance_status` | `TEXT` | - | NO | `-` |
| `audited_by` | `TEXT` | - | NO | `-` |
| `audit_date` | `TEXT` | - | NO | `-` |
| `corrective_action` | `TEXT` | - | YES | `-` |

### `quality_goals`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `goal_id` | `INTEGER` | PK | YES | `-` |
| `code` | `TEXT` | - | NO | `-` |
| `title` | `TEXT` | - | NO | `-` |
| `objective` | `TEXT` | - | YES | `-` |
| `kpi_key` | `TEXT` | - | NO | `-` |
| `target_value` | `REAL` | - | NO | `-` |
| `unit` | `TEXT` | - | NO | `'%'` |
| `direction` | `TEXT` | - | NO | `'LowerIsBetter'` |
| `owner_role` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Active'` |
| `start_date` | `TEXT` | - | YES | `-` |
| `review_date` | `TEXT` | - | YES | `-` |
| `linked_features` | `TEXT` | - | YES | `'[]'` |
| `linked_fmea_ids` | `TEXT` | - | YES | `'[]'` |
| `linked_pdca_cycle` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |

### `quality_incidents`
Patient safety and quality incident reports.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `incident_id` | `INTEGER` | PK | YES | `-` |
| `incident_type` | `TEXT` | - | NO | `-` |
| `department` | `TEXT` | - | NO | `-` |
| `severity` | `TEXT` | - | NO | `-` |
| `description` | `TEXT` | - | NO | `-` |
| `reported_by` | `TEXT` | - | NO | `-` |
| `reported_at` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Reported'` |

### `radiology_orders`
Diagnostic imaging orders and radiologist findings reports.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `order_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `doctor_id` | `INTEGER` | FK -> `doctors.doctor_id` | NO | `-` |
| `modality` | `TEXT` | - | NO | `-` |
| `body_part` | `TEXT` | - | NO | `-` |
| `clinical_indication` | `TEXT` | - | YES | `-` |
| `urgency` | `TEXT` | - | NO | `'Routine'` |
| `status` | `TEXT` | - | NO | `'Ordered'` |
| `radiologist_id` | `INTEGER` | - | YES | `-` |
| `findings` | `TEXT` | - | YES | `-` |
| `impression` | `TEXT` | - | YES | `-` |
| `dicom_link` | `TEXT` | - | YES | `-` |
| `ordered_at` | `TEXT` | - | NO | `-` |
| `reported_at` | `TEXT` | - | YES | `-` |

### `referrals`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `referral_id` | `INTEGER` | PK | YES | `-` |
| `uhid` | `TEXT` | - | NO | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `referral_type` | `TEXT` | - | NO | `-` |
| `partner_hospital` | `TEXT` | - | NO | `-` |
| `doctor_name` | `TEXT` | - | NO | `-` |
| `specialty` | `TEXT` | - | NO | `-` |
| `clinical_reason` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Pending'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `room_status_history`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `history_id` | `INTEGER` | PK | YES | `-` |
| `room_id` | `INTEGER` | FK -> `rooms.room_id` | NO | `-` |
| `from_status` | `TEXT` | - | YES | `-` |
| `to_status` | `TEXT` | - | NO | `-` |
| `reason` | `TEXT` | - | YES | `-` |
| `changed_by` | `TEXT` | - | YES | `-` |
| `changed_at` | `TEXT` | - | NO | `-` |

### `room_types`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `type_id` | `INTEGER` | PK | YES | `-` |
| `type_name` | `TEXT` | - | NO | `-` |
| `default_rate` | `REAL` | - | NO | `1500.0` |
| `description` | `TEXT` | - | YES | `''` |
| `is_active` | `INTEGER` | - | NO | `1` |
| `created_at` | `TEXT` | - | NO | `-` |

### `rooms`
Individual ward rooms/beds with status (including Isolation) and daily rate.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `room_id` | `INTEGER` | PK | YES | `-` |
| `room_number` | `TEXT` | - | NO | `-` |
| `room_type` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Available'` |
| `rate_per_day` | `REAL` | - | NO | `0` |
| `ward_id` | `INTEGER` | - | YES | `-` |
| `is_active` | `INTEGER` | - | NO | `1` |
| `last_vacated_at` | `TEXT` | - | YES | `NULL` |
| `bed_ready_at` | `TEXT` | - | YES | `NULL` |
| `created_by` | `TEXT` | - | YES | `-` |
| `updated_by` | `TEXT` | - | YES | `-` |
| `updated_at` | `TEXT` | - | YES | `-` |

### `safety_alerts`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `alert_id` | `INTEGER` | PK | YES | `-` |
| `alert_type` | `TEXT` | - | NO | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `source_table` | `TEXT` | - | NO | `''` |
| `source_id` | `INTEGER` | - | YES | `-` |
| `severity` | `TEXT` | - | NO | `'Warning'` |
| `score` | `REAL` | - | YES | `-` |
| `summary` | `TEXT` | - | NO | `-` |
| `target_role` | `TEXT` | - | NO | `'Doctor'` |
| `sla_minutes` | `INTEGER` | - | NO | `15` |
| `created_at` | `TEXT` | - | NO | `-` |
| `due_at` | `TEXT` | - | NO | `-` |
| `acknowledged_by` | `TEXT` | - | YES | `''` |
| `acknowledged_at` | `TEXT` | - | YES | `''` |
| `time_to_ack_minutes` | `REAL` | - | YES | `-` |
| `escalated` | `INTEGER` | - | NO | `0` |
| `escalated_at` | `TEXT` | - | YES | `''` |
| `status` | `TEXT` | - | NO | `'Active'` |

### `schema_version`
Applied idempotent database migration versions.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `version` | `INTEGER` | PK | YES | `-` |
| `name` | `TEXT` | - | NO | `-` |
| `applied_at` | `TEXT` | - | NO | `-` |

### `scheme_entitlement_usage`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `usage_id` | `INTEGER` | PK | YES | `-` |
| `rule_id` | `INTEGER` | FK -> `scheme_package_rules.rule_id` | NO | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `package_id` | `INTEGER` | FK -> `health_packages.package_id` | NO | `-` |
| `bill_id` | `INTEGER` | FK -> `bills.bill_id` | YES | `-` |
| `used_on` | `TEXT` | - | NO | `-` |
| `override_reason` | `TEXT` | - | YES | `-` |
| `created_by` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | YES | `-` |

### `scheme_package_rules`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `rule_id` | `INTEGER` | PK | YES | `-` |
| `coverage_type` | `TEXT` | - | NO | `-` |
| `provider_name` | `TEXT` | - | YES | `-` |
| `package_id` | `INTEGER` | FK -> `health_packages.package_id` | NO | `-` |
| `coverage_mode` | `TEXT` | - | NO | `-` |
| `coverage_value` | `REAL` | - | NO | `0` |
| `annual_limit_count` | `INTEGER` | - | NO | `1` |
| `min_age` | `INTEGER` | - | YES | `-` |
| `max_age` | `INTEGER` | - | YES | `-` |
| `requires_preauth` | `INTEGER` | - | NO | `0` |
| `valid_from` | `TEXT` | - | YES | `-` |
| `valid_to` | `TEXT` | - | YES | `-` |
| `active` | `INTEGER` | - | NO | `1` |
| `note` | `TEXT` | - | YES | `-` |
| `created_by` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | YES | `-` |

### `security_gate_log`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `log_id` | `INTEGER` | PK | YES | `-` |
| `visitor_name` | `TEXT` | - | NO | `-` |
| `badge_no` | `TEXT` | - | NO | `-` |
| `vehicle_no` | `TEXT` | - | YES | `-` |
| `entry_gate` | `TEXT` | - | NO | `-` |
| `purpose` | `TEXT` | - | NO | `-` |
| `patient_uhid` | `TEXT` | - | YES | `-` |
| `entry_time` | `TEXT` | - | NO | `-` |
| `exit_time` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Inside'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `service_tariffs`
Master hospital service tariff schedule.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `tariff_id` | `INTEGER` | PK | YES | `-` |
| `service_code` | `TEXT` | - | NO | `-` |
| `service_name` | `TEXT` | - | NO | `-` |
| `category` | `TEXT` | - | NO | `-` |
| `department_id` | `INTEGER` | FK -> `departments.department_id` | YES | `-` |
| `amount` | `REAL` | - | NO | `-` |
| `is_active` | `INTEGER` | - | NO | `1` |
| `created_at` | `TEXT` | - | NO | `-` |
| `updated_at` | `TEXT` | - | NO | `-` |
| `hsn_sac_code` | `TEXT` | - | YES | `''` |
| `gst_rate` | `REAL` | - | NO | `0` |
| `tax_category` | `TEXT` | - | NO | `'Exempt'` |

### `shift_handovers`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `handover_id` | `INTEGER` | PK | YES | `-` |
| `ward_id` | `INTEGER` | - | YES | `-` |
| `department` | `TEXT` | - | NO | `-` |
| `shift_from` | `TEXT` | - | NO | `-` |
| `shift_to` | `TEXT` | - | NO | `-` |
| `handover_date` | `TEXT` | - | NO | `-` |
| `outgoing_nurse_name` | `TEXT` | - | NO | `-` |
| `incoming_nurse_name` | `TEXT` | - | NO | `-` |
| `critical_patients` | `TEXT` | - | YES | `-` |
| `pending_orders` | `TEXT` | - | YES | `-` |
| `general_notes` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Completed'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `staff`
Hospital staff directory linked to shift rosters, leaves, and payroll.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `staff_id` | `INTEGER` | PK | YES | `-` |
| `full_name` | `TEXT` | - | NO | `-` |
| `role` | `TEXT` | - | NO | `-` |
| `shift` | `TEXT` | - | NO | `-` |
| `phone` | `TEXT` | - | NO | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `staff_leaves`
Staff leave applications, date ranges, and approval status.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `leave_id` | `INTEGER` | PK | YES | `-` |
| `staff_id` | `INTEGER` | FK -> `staff.staff_id` | NO | `-` |
| `leave_type` | `TEXT` | - | NO | `-` |
| `start_date` | `TEXT` | - | NO | `-` |
| `end_date` | `TEXT` | - | NO | `-` |
| `reason` | `TEXT` | - | NO | `-` |
| `status` | `TEXT` | - | NO | `'Pending'` |
| `approved_by` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `staff_shifts`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `shift_id` | `INTEGER` | PK | YES | `-` |
| `staff_id` | `INTEGER` | FK -> `staff.staff_id` | YES | `-` |
| `user_id` | `INTEGER` | - | YES | `-` |
| `shift_date` | `TEXT` | - | NO | `-` |
| `shift_type` | `TEXT` | - | NO | `-` |
| `department` | `TEXT` | - | NO | `-` |
| `notes` | `TEXT` | - | YES | `-` |

### `telemedicine_appointments`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `telemed_id` | `INTEGER` | PK | YES | `-` |
| `uhid` | `TEXT` | - | NO | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `doctor_id` | `INTEGER` | - | YES | `-` |
| `doctor_name` | `TEXT` | - | NO | `-` |
| `appointment_datetime` | `TEXT` | - | NO | `-` |
| `platform_link` | `TEXT` | - | NO | `-` |
| `chief_complaint` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Scheduled'` |
| `created_at` | `TEXT` | - | NO | `-` |

### `user_departments`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `user_id` | `INTEGER` | PK, FK -> `users.user_id` | NO | `-` |
| `department_id` | `INTEGER` | PK, FK -> `departments.department_id` | NO | `-` |
| `is_incharge` | `INTEGER` | - | NO | `0` |

### `user_wards`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `user_id` | `INTEGER` | PK, FK -> `users.user_id` | NO | `-` |
| `ward_id` | `INTEGER` | PK, FK -> `wards.ward_id` | NO | `-` |
| `is_incharge` | `INTEGER` | - | NO | `0` |

### `users`
System user accounts, bcrypt password hashes, single assigned role, and active status.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `user_id` | `INTEGER` | PK | YES | `-` |
| `username` | `TEXT` | - | NO | `-` |
| `password_hash` | `TEXT` | - | NO | `-` |
| `role` | `TEXT` | - | NO | `-` |
| `full_name` | `TEXT` | - | NO | `-` |
| `email` | `TEXT` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |
| `is_active` | `INTEGER` | - | NO | `1` |

### `vaccination_register`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `vac_id` | `INTEGER` | PK | YES | `-` |
| `uhid` | `TEXT` | - | NO | `-` |
| `patient_name` | `TEXT` | - | NO | `-` |
| `vaccine_name` | `TEXT` | - | NO | `-` |
| `dose_number` | `INTEGER` | - | NO | `1` |
| `batch_number` | `TEXT` | - | NO | `-` |
| `expiry_date` | `TEXT` | - | NO | `-` |
| `administered_by` | `TEXT` | - | NO | `-` |
| `administration_date` | `TEXT` | - | NO | `-` |
| `next_due_date` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Administered'` |
| `bill_id` | `INTEGER` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |

### `vendor_support_sessions`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `session_id` | `INTEGER` | PK | YES | `-` |
| `granted_by` | `TEXT` | - | NO | `-` |
| `vendor_username` | `TEXT` | - | NO | `'vendor_support'` |
| `reason` | `TEXT` | - | NO | `-` |
| `expires_at` | `TEXT` | - | NO | `-` |
| `revoked` | `INTEGER` | - | NO | `0` |
| `created_at` | `TEXT` | - | NO | `-` |

### `visitor_logs`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `visitor_id` | `INTEGER` | PK | YES | `-` |
| `visitor_name` | `TEXT` | - | NO | `-` |
| `phone` | `TEXT` | - | NO | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `pass_number` | `TEXT` | - | NO | `-` |
| `purpose` | `TEXT` | - | NO | `'Patient Visit'` |
| `check_in` | `TEXT` | - | NO | `-` |
| `check_out` | `TEXT` | - | YES | `-` |
| `status` | `TEXT` | - | NO | `'Active'` |

### `vitals_log`
Operational HMS domain table.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `vital_id` | `INTEGER` | PK | YES | `-` |
| `patient_id` | `INTEGER` | FK -> `patients.patient_id` | NO | `-` |
| `systolic` | `INTEGER` | - | YES | `-` |
| `diastolic` | `INTEGER` | - | YES | `-` |
| `pulse` | `INTEGER` | - | YES | `-` |
| `temperature` | `REAL` | - | YES | `-` |
| `spo2` | `INTEGER` | - | YES | `-` |
| `triage_status` | `TEXT` | - | NO | `'Normal'` |
| `recorded_at` | `TEXT` | - | NO | `-` |
| `recorded_by` | `TEXT` | - | NO | `'front_desk_user'` |

### `wards`
Inpatient ward definitions, floor, type, and bed capacity.

| Column | Type | Key | Nullable | Default |
|---|---|---|---|---|
| `ward_id` | `INTEGER` | PK | YES | `-` |
| `name` | `TEXT` | - | NO | `-` |
| `department_id` | `INTEGER` | FK -> `departments.department_id` | YES | `-` |
| `ward_type` | `TEXT` | - | NO | `-` |
| `floor_number` | `INTEGER` | - | NO | `1` |
| `total_beds` | `INTEGER` | - | NO | `10` |
| `manager_user_id` | `INTEGER` | FK -> `users.user_id` | YES | `-` |
| `in_charge_nurse_id` | `INTEGER` | - | YES | `-` |
| `created_at` | `TEXT` | - | NO | `-` |
