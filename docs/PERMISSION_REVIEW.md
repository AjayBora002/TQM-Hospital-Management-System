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
