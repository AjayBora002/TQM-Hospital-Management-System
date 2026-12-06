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
| `dpmo_sigma` | Process Sigma & DPMO | Operational defect checksheet yield & Sigma (`src/utils/sigma_calculator.py`) | Sigma / DPMO | `>= 3.0σ` | Admin, Hospital Manager, Quality Manager |

> **Skipped KPI Note — Bed Turnaround Time:** Bed turnaround time (discharge/dirty -> cleaned/available) is intentionally omitted because the current `rooms` and `admissions` schema does not store `bed_cleaned_at` / `bed_ready_at` timestamps; adding those timestamps without changing existing tables is tracked in `docs/KNOWN_LIMITS.md`.
