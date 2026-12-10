# HMS KPI Definitions

All operational and quality KPIs are computed deterministically from stored SQLite timestamps in `src/models/kpi.py` (no synthetic placeholders in metric formulas).

| KPI Key | Name | Formula / Timestamp Pair | Unit | Default Target / Threshold | Dashboard Owners |
|---|---|---|---|---|---|
| `opd_waiting_time` | OPD Waiting Time | `opd_queue.called_at - opd_queue.checked_in_at` | Minutes (avg, median, % breach) | `<= 30m` | Admin, Hospital Manager, OPD Desk, Quality Manager |
| `doctor_cycle_time` | Doctor Consultation Cycle Time | `opd_queue.completed_at - opd_queue.started_at` | Minutes (avg, median, % breach) | `<= 15m` | Admin, Hospital Manager, Doctor |
| `lab_tat` | Lab Turnaround Time (TAT) | `lab_tests.verified_at - lab_tests.sample_collected_at` | Minutes (avg, median, % breach) | `<= 240m` | Admin, Hospital Manager, Lab Tech, Quality Manager |
| `billing_turnaround` | Billing Turnaround Time | `MIN(payments.paid_at) - bills.created_at` (for `Paid`/`Partial` payments) | Minutes (avg, median, % breach) | `<= 30m` | Admin, Hospital Manager, Quality Manager |
| `capa_overdue_rate` | CAPA Overdue Rate | `COUNT(capa_actions WHERE status IN ('Open','In Progress') AND due_date < today) / COUNT(open CAPA) * 100` | Percent | `<= 10%` | Admin, Hospital Manager, Quality Manager |
| `no_show_rate` | Appointment No-Show Rate | `COUNT(appointments WHERE status='No-show') / COUNT(appointments) * 100` | Percent | `<= 10%` | Admin, Hospital Manager, Receptionist, Quality Manager |
| `bed_occupancy` | Bed Occupancy Rate | `COUNT(rooms WHERE status='Occupied') / COUNT(rooms) * 100` | Percent | `<= 85%` | Admin, Hospital Manager, Ward Manager, Nurse |
| `bed_turnaround` | Bed Turnaround Time | `rooms.bed_ready_at - rooms.last_vacated_at` (with `admissions.bed_ready_at` fallback) | Minutes (avg, median, % breach) | `<= 60m` | Admin, Hospital Manager, Quality Manager |
| `dpmo_sigma` | Process Sigma & DPMO | Operational defect checksheet yield & Sigma (`src/utils/sigma_calculator.py`) | Sigma / DPMO | `>= 3.0σ` | Admin, Hospital Manager, Quality Manager |
| `discount_pct_of_billed` | Discount % of Billed Amount | `SUM(bill_discounts.discount_amount WHERE status='Applied') / SUM(bills.subtotal) * 100` | Percent | Configurable | Finance Admin |
| `equipment_calibration_overdue` | Overdue Calibration % | `COUNT(biomedical_equipment WHERE next_calibration_due < today AND status NOT IN ('Condemned','Decommissioned')) / COUNT(active) * 100` | Percent | `<= 5%` | Biomedical Engineer, Quality Manager, Hospital Manager |
| `equipment_downtime` | Equipment Downtime Hours | `SUM(facility_tickets.resolved_at - facility_tickets.reported_at WHERE equipment_id IS NOT NULL)` | Hours (total & avg) | `<= 24h` avg | Biomedical Engineer, Hospital Manager |
| `supplier_on_time_delivery` | Supplier On-Time Delivery % | `COUNT(equipment_purchase_orders WHERE last_received <= expected_delivery_date) / COUNT(received POs) * 100` | Percent | `>= 85%` | Store/Inventory Manager, Biomedical Engineer, Hospital Manager |
| `equipment_overdue_returns` | Overdue Equipment Returns | `COUNT(equipment_movements WHERE movement_type='Issue' AND returned_at IS NULL AND expected_return_at < now)` | Count | `0` | Biomedical Engineer, Ward Manager, Hospital Manager |
| `equipment_in_use` | Equipment In-Use % | `COUNT(biomedical_equipment WHERE status='In use') / COUNT(active non-condemned) * 100` | Percent | Operational | Biomedical Engineer, Hospital Manager |
| `insurance_claims_kpi` | Claims Settlement Days & Rejection % | `AVG(settled_date - submission_date)` & `COUNT(Rejected)/COUNT(claims)*100` | Days / Percent | Operational | Insurance/TPA Desk, Finance Admin |

> **Bed Turnaround Tracking:** `rooms` (`last_vacated_at`, `bed_ready_at`) and `admissions` (`bed_cleaned_at`, `bed_ready_at`) record discharge-to-ready timestamps in `_mig_016_bed_turnaround_timestamps` so `bed_turnaround` is computed live from stored timestamps.
