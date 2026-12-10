# ER Diagram

The logical data model for the Hospital Management System (HMS), reflecting Q07 Data Accuracy hardening, patient identity architectures, scheduling engines, and diagnostic lab state machines:

```mermaid
erDiagram
    PATIENT ||--o{ PATIENT_IDENTIFIERS : holds
    PATIENT ||--o{ APPOINTMENT : has
    PATIENT ||--o{ BILL : receives
    PATIENT ||--o{ LAB_TEST : ordered_for
    PATIENT }o--o| ROOM : "assigned to"
    DOCTOR ||--o{ APPOINTMENT : conducts
    DOCTOR ||--o{ DOCTOR_SCHEDULE : maintains
    APPOINTMENT ||--o{ APPOINTMENT_STATUS_HISTORY : logs
    LAB_TEST ||--o{ LAB_STATUS_HISTORY : logs
    BILL ||--o{ LAB_TEST : covers
    ROOM ||--o{ PATIENT : accommodates
    STAFF }o--|| ROOM : monitors
    MEDICINE ||--o{ PRESCRIPTION : "deprecated_fk [DEPRECATED - Out of Scope]"
    FORMULARY ||--o{ PRESCRIPTION : referenced_by
    PATIENT ||--o{ SAFETY_ALERTS : triggers
    PATIENT ||--o{ PATIENT_MERGE_HISTORY : tracks
    PATIENT ||--o{ PATIENT_CONSENTS : signs
    PATIENT ||--o{ MEDICAL_CERTIFICATES : receives
    PATIENT ||--o{ ENCOUNTERS : has
    DOCTOR ||--o{ ENCOUNTERS : authors
    ENCOUNTERS ||--o{ ENCOUNTER_DIAGNOSES : records
    ENCOUNTERS ||--o{ FOLLOW_UPS : schedules
    FOLLOW_UPS }o--o| APPOINTMENT : books
    BILL ||--o{ BILL_ITEMS : itemizes
    BILL ||--o{ PAYMENTS : settles
    PATIENT ||--o{ PATIENT_COVERAGES : holds
    PATIENT_COVERAGES ||--o{ BILL : pays_for
    BILL ||--o{ BILL_DISCOUNTS : applies
    BILL ||--o{ BILL_REFUNDS : reverses_tax
    AUDIT_LOG }o--|| PATIENT : tracks
    AUDIT_LOG }o--|| DOCTOR : tracks
    AUDIT_LOG }o--|| APPOINTMENT : tracks
    DEFECT_LOG ||--o{ AUDIT_LOG : feeds

    PATIENT {
        int patient_id PK
        string uhid UK "Format: UHID-2026-XXXXX"
        string abha_number "14-digit National Health ID"
        string full_name
        string gender
        string dob
        string blood_group
        string phone
        string address
        int room_id FK
    }

    PATIENT_IDENTIFIERS {
        int identifier_id PK
        int patient_id FK
        string id_type "Aadhaar, ABHA, Passport, Driving License"
        string id_value "Masked for Aadhaar (XXXX-XXXX-1234)"
        datetime verified_at
        datetime created_at
    }

    DOCTOR {
        int doctor_id PK
        string full_name
        string department
        string phone
    }

    DOCTOR_SCHEDULE {
        int schedule_id PK
        int doctor_id FK
        int weekday "0=Mon ... 6=Sun"
        string start_time "HH:MM"
        string end_time "HH:MM"
        int slot_minutes "Default: 15"
    }

    APPOINTMENT {
        int appointment_id PK
        int patient_id FK
        int doctor_id FK
        string appt_date
        string appt_time
        string status "CHECK constraint: APPT_STATUS"
        datetime created_at
    }

    APPOINTMENT_STATUS_HISTORY {
        int history_id PK
        int appointment_id FK
        string from_status
        string to_status
        string changed_by
        datetime changed_at
        string reason
    }

    LAB_TEST {
        int test_id PK
        int patient_id FK
        int doctor_id FK
        string test_name
        string category
        float result_value
        string unit
        float ref_min
        float ref_max
        string status "LAB_ORDER_STATUS FSM"
        int abnormal_flag
        int bill_id FK "Rule SR-LAB-05 linkage"
        datetime sample_collected_at
        string verified_by
        datetime verified_at
    }

    LAB_STATUS_HISTORY {
        int history_id PK
        int test_id FK
        string from_status
        string to_status
        string changed_by
        datetime changed_at
        string reason
    }

    ROOM {
        int room_id PK
        string room_number UK
        string room_type
        string status "Available, Occupied, Cleaning"
        float rate_per_day
    }

    STAFF {
        int staff_id PK
        string full_name
        string role
        string shift
        string phone
    }

    MEDICINE {
        int medicine_id PK
        string name
        string category
        int stock_qty "DEPRECATED - pharmacy stock out of scope"
        float unit_price "DEPRECATED - pharmacy billing out of scope"
        int reorder_level "DEPRECATED"
    }

    FORMULARY {
        int formulary_id PK
        string name
        string form
        string strength
        string category
        string allergy_class
        datetime created_at
    }

    PURCHASE_ORDERS {
        int po_id PK "DEPRECATED - pharmacy PO out of scope; retained without drop"
    }

    PHARMACY_RETURNS {
        int return_id PK "DEPRECATED - pharmacy dispensing/returns out of scope; retained without drop"
    }

    BILL {
        int bill_id PK
        int patient_id FK
        float room_charges
        float consultation_charges
        float medicine_charges
        float total_amount
        string payment_method
        string payment_status "Paid, Pending, Refunded"
        datetime created_at
    }

    AUDIT_LOG {
        int log_id PK
        string table_name
        int record_id
        string action "INSERT, UPDATE, DELETE"
        string details
        string performed_by
        datetime timestamp
    }

    DEFECT_LOG {
        int defect_id PK
        string category
        string description
        string severity
        string status
        datetime logged_at
    }

    NURSE_ASSIGNMENTS {
        int assignment_id PK
        int nurse_user_id FK
        int doctor_id FK
        int ward_id FK
        string shift
        datetime effective_from
        datetime effective_to
        int assigned_by FK
        int is_active
    }
```

> **Patient Soft-Delete Columns (`PATIENTS`):** `is_active` (default 1), `deactivated_at`, `deactivated_by`, `deactivate_reason`.  
> **Consultation Fee Columns (`BILLS`):** `appointment_id`, `idempotency_key`, `collection_source`.

### Admin & Integrity Extension Entities (`_mig_018`)

```mermaid
erDiagram
    QUALITY_GOALS {
        int goal_id PK
        string code UK
        string title
        string kpi_key
        float target_value
        string direction
        string owner_role
        string status
        string linked_pdca_cycle
    }
    HOSPITAL_LICENSES {
        int licence_id PK
        string licence_type
        string licence_no
        string issuing_authority
        date valid_until
        int reminder_days
        string document_ref
    }
    BIOMEDICAL_EQUIPMENT ||--o{ EQUIPMENT_MAINTENANCE_LOG : "logs"
    BIOMEDICAL_EQUIPMENT ||--o{ FACILITY_TICKETS : "linked_tickets"
    EQUIPMENT_MAINTENANCE_LOG {
        int log_id PK
        int equipment_id FK
        string type
        date performed_on
        string performed_by
        date next_due
    }
    ROOMS ||--o{ ROOM_STATUS_HISTORY : "transitions"
    ROOM_STATUS_HISTORY {
        int history_id PK
        int room_id FK
        string from_status
        string to_status
        string reason
        string changed_by
        datetime changed_at
    }
    ADMISSIONS ||--o{ ADMISSION_STATUS_HISTORY : "transitions"
    ADMISSION_STATUS_HISTORY {
        int history_id PK
        int admission_id FK
        string from_status
        string to_status
        string reason
        string changed_by
        datetime changed_at
    }
    EQUIPMENT_LOCATIONS ||--o{ BIOMEDICAL_EQUIPMENT : "stores"
    EQUIPMENT_PURCHASE_ORDERS ||--o{ EQUIPMENT_PO_ITEMS : "contains"
    EQUIPMENT_PURCHASE_ORDERS ||--o{ EQUIPMENT_RECEIPTS : "fulfilled_by"
    EQUIPMENT_RECEIPTS ||--o{ EQUIPMENT_RECEIPT_ITEMS : "details"
    BIOMEDICAL_EQUIPMENT ||--o{ EQUIPMENT_MOVEMENTS : "moves"
    EQUIPMENT_LOCATIONS {
        int location_id PK
        string name UK
        string location_type
    }
    EQUIPMENT_PURCHASE_ORDERS {
        int po_id PK
        string po_no UK
        string supplier_name
        date expected_delivery_date
        string status
    }
    EQUIPMENT_RECEIPTS {
        int grn_id PK
        int po_id FK
        date received_on
        string condition
    }
    EQUIPMENT_MOVEMENTS {
        int move_id PK
        int equipment_id FK
        string movement_type
        int from_location_id FK
        int to_location_id FK
        string moved_by
        datetime moved_at
        datetime returned_at
    }
    HEALTH_PACKAGES ||--o{ SCHEME_PACKAGE_RULES : "covered_by"
    SCHEME_PACKAGE_RULES ||--o{ SCHEME_ENTITLEMENT_USAGE : "tracks"
    SCHEME_PACKAGE_RULES {
        int rule_id PK
        string coverage_type
        int package_id FK
        string coverage_mode
        float coverage_value
        int annual_limit_count
    }
    SCHEME_ENTITLEMENT_USAGE {
        int usage_id PK
        int rule_id FK
        int patient_id FK
        int package_id FK
        int bill_id FK
        date used_on
    }
    INSURANCE_CLAIMS ||--o{ CLAIM_STATUS_HISTORY : "transitions"
    CLAIM_STATUS_HISTORY {
        int history_id PK
        int claim_id FK
        string from_status
        string to_status
        string changed_by
        datetime changed_at
    }
    BILLING_POLICY_SETTINGS {
        string setting_key PK
        string setting_value_json
        string updated_by
        datetime updated_at
    }
```
