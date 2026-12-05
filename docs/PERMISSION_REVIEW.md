# Role Permission Review (Least Privilege Audit)

| Role | Removed Over-Broad Rights | Added Missing / Fine-Grained Rights |
|---|---|---|
| **System Administrator** | Removed `inpatient.*`, `opd_desk.*`, `formulary.*`, `support_services.*`, `mortuary.*`, `cssd.*`, `laundry.*`, `health_packages.*`, `security.*`, `safety_checklists.*`, `clinical:view` | `admin.users.manage`, `admin.roles.manage`, `admin.masters.manage`, `admin.settings.manage`, `admin.backups.manage`, `admin.logs.view`, `admin.health.view`, `admin.break_glass.use`, `governance.approval.manage` |
| **Hospital Administrator** | Removed clinical/financial mutation | `governance.approval.manage`, `admin.masters.manage`, `people.shift.manage`, `people.nurse_assignment.manage`, `reports.operational.view`, `clinical.summary.view` |
| **Hospital Manager** | Removed clinical edit & user management | `reports.operational.view`, `opd_desk.queue.view`, `inpatient.bed.view`, `people.roster.view`, `billing.discount.approve`, `quality.safety_net.manage` |
| **Hospital Owner** | Removed any patient-identifiable or config access | `reports.l1_owner.view`, `quality.spc_fmea.view` |
| **Quality Manager** | Removed clinical & billing edits | `quality.incident.manage`, `quality.capa.manage`, `quality.audit.manage`, `quality.spc_fmea.view`, `quality.feedback.manage`, `quality.safety_net.manage`, `reports.operational.view` |
| **Compliance Officer** | Removed clinical/billing/admin write rights | `compliance.audit.view`, `compliance.access_review.manage`, `compliance.break_glass.review`, `compliance.consent.view`, `admin.logs.view` |
| **Finance Admin** | Removed `front_office:view`, clinical data, user management | `billing.tariff.manage`, `billing.discount.approve`, `billing.refund.approve`, `billing.day_end.reconcile`, `reports.financial.view` |
| **HR Admin** | Removed clinical & patient financial data | `people.staff.manage`, `people.shift.manage`, `people.leave.manage`, `people.payroll.manage`, `people.nurse_assignment.manage` |
| **Demo Evaluator** | Removed any write/mutation capability | Read-only `.view` rights in Demo Mode only (writes return 403 + audited) |
| **Doctor** | Removed billing edit, bed allocation, MAR administration, lab result entry | `clinical.soap_note.create/edit_own/addendum`, `clinical.prescription.create`, `clinical.order.create`, `clinical.diagnosis.edit`, `clinical.discharge.decide`, `admin.break_glass.use` |
| **Telemedicine Doctor** | Scoped strictly to telemedicine appointments | `clinical.telemedicine.consult` + Doctor clinical subset for telemedicine cases |
| **Nurse** | Removed SOAP notes, prescriptions, order creation, diagnosis, discharge decision, billing | `clinical.vitals.record`, `clinical.mar.administer/schedule`, `clinical.order.acknowledge`, `clinical.nursing_note.create`, `clinical.handover.manage`, `inpatient.bed.status_update` (ward-scoped) |
| **Ward Manager** | Removed clinical edits & billing | `inpatient.bed.allocate/transfer/status_update`, `people.roster.view`, `support.housekeeping.manage`, `clinical.summary.view` |
| **OT Manager** | Removed billing & SOAP/Rx | `ot.schedule.manage`, `ot.checklist.manage`, `ot.view`, `clinical.summary.view` (scheduled cases) |
| **Receptionist** | Removed clinical tabs (`emr`, `nursing`, `bedboard`, `admissions`) | `front_office.patient.register/edit/view`, `front_office.appointment.book/edit/view`, `front_office.visitor.manage`, `billing.view` |
| **OPD Desk Attendant** | Removed clinical notes, Rx, billing | `opd_desk.checkin`, `opd_desk.token.issue`, `opd_desk.queue.view`, `clinical.vitals.record` |
| **Cashier** | Removed refund approval & clinical data | `billing.invoice.create`, `billing.payment.take`, `billing.receipt.print`, `billing.advance.manage`, `billing.refund.request`, `billing.day_end.reconcile` |
| **Insurance/TPA Desk** | Removed clinical/billing mutations outside claims | `insurance.claims.manage`, `insurance.view`, `billing.view`, `clinical.summary.view` |
| **Lab / Radiology / Blood Bank** | Removed Rx & billing; scoped to own routed orders | `diagnostics.sample.collect`, `diagnostics.result.enter/verify/release`, `diagnostics.radiology.report`, `diagnostics.bloodbank.manage` |
| **Dietitian / Physiotherapist / MRD / Infection Control** | Scoped to inpatients / referred / clinical doc read-only / surveillance | `support.dietetics.manage`, `support.physiotherapy.manage`, `mrd.record.index/release.manage/certificate.issue`, `support.infection_control.manage` |
| **Support Roles (Housekeeping, Biomedical, Ambulance, Security, Store, Mortuary, CSSD)** | Removed cross-module visibility & clinical identity | Strictly own `support.<domain>.manage` queue & location details |
| **Patient** | Restricted strictly to own records | `patient_portal.self.view/book/pay/feedback` |
| **Vendor Support** | Removed all patient data access | `vendor.session.audited`, `admin.health.view`, `admin.logs.view` |

## UI Elements Removed Per Role (DOM Trimming)

| Role | UI Elements Removed From DOM |
|---|---|
| **Radiologist** | Front Office sidebar group (`Patients`, `Appointments`), `Lab`, `Blood Bank`, `Order Radiology Scan` form, `Global Patient Search` button |
| **Receptionist** | `Add Doctor` form, all Clinical/Nursing/Inpatient tabs (`EMR`, `Prescriptions`, `Orders`, `Nursing`, `Bedboard`, `Admissions`, `Handover`) |
| **Nurse** | `EMR` consultation, `Prescriptions`, `Clinical Orders`, `Admissions`, `Billing`, `Transfers` (keeps `Nursing Station` workspace) |
| **System Administrator** | All clinical/patient-entry tabs, `Global Patient Search` button, patient tip cards |
| **Hospital Owner** | All patient-identifiable tabs (`Patients`, `Billing`, `EMR`, `Appointments`), `Global Patient Search` button, `Dashboard Audit/Backup` cards |
| **Doctor** | `MAR Administration`, `Billing`, `Bed Allocation`, `Admin` & `People` tabs |
| **Cashier** | All clinical tabs (`EMR`, `Prescriptions`, `Orders`, `Nursing`, `Bedboard`, `Admissions`, `Triage`) |
| **Lab / Blood Bank / Support Roles** | Cross-module tabs, `Global Patient Search` button, `Dashboard Audit/Backup` cards |

## Over-Trimming & Core Tasks Audit Additions

| Role | Fix Applied |
|---|---|
| **Receptionist** | Restored `opd_desk.checkin` & `opd_desk.queue.view`; trimmed `health-packages` & `referrals` from sidebar; My Tasks set to `Register patient`, `Book appointment`, `Issue visitor pass` |
| **System Administrator** | Added `admin.masters.manage` alignment on `/api/health-packages`; removed unfiltered fallback quick-links |
| **All 34 Roles** | Added `CORE_TASKS` + `validate_role_core_tasks()` startup check (`0` errors) and filtered `renderRoleWorkspace()` quick-links via `isTabPermittedByFinePerms()` |

## RBAC Hardening Audit (`scripts/rbac_audit.py`)

| Metric | Before Hardening | After Hardening |
|---|---|---|
| Total Roles Audited | 34 | 34 |
| API Routes with Permission Gate | 297 | 306 |
| Undeclared Routes | 0 | 0 |
| `scripts/rbac_audit.py` Failures | 159 | 0 |
| Key Controls Added | Legacy `@require_permission` module-level fallback; hard-delete routes; fail-open scope | Pure fine-grained decorators; read-only runtime guard; soft-deactivate SoD; domain-split support & clinical keys; `nurse_assignments`; front-desk fee collection; patient portal self-service |
