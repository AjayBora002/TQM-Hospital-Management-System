# RBAC Matrix (Generated from ROLE_FINE_PERMISSIONS)

| Role | Fine-Grained Permissions (`resource.action`) |
|---|---|
| **System Administrator** | `admin.backups.manage`, `admin.break_glass.use`, `admin.health.view`, `admin.logs.view`, `admin.masters.manage`, `admin.roles.manage`, `admin.settings.manage`, `admin.users.manage`, `front_office.patient.view`, `governance.approval.manage` |
| **Hospital Administrator** | `admin.masters.manage`, `clinical.summary.view`, `front_office.patient.view`, `governance.approval.manage`, `inpatient.bed.view`, `opd_desk.queue.view`, `people.nurse_assignment.manage`, `people.roster.view`, `people.shift.manage`, `quality.view`, `reports.operational.view` |
| **Hospital Manager** | `billing.discount.approve`, `clinical.summary.view`, `front_office.appointment.view`, `front_office.patient.view`, `inpatient.bed.view`, `opd_desk.queue.view`, `people.roster.view`, `quality.safety_net.manage`, `quality.view`, `reports.operational.view` |
| **Hospital Owner** | `quality.spc_fmea.view`, `reports.l1_owner.view` |
| **Quality Manager** | `compliance.audit.view`, `quality.audit.manage`, `quality.capa.manage`, `quality.feedback.manage`, `quality.incident.manage`, `quality.safety_net.manage`, `quality.spc_fmea.view`, `quality.view`, `reports.operational.view` |
| **Compliance Officer** | `admin.logs.view`, `compliance.access_review.manage`, `compliance.audit.view`, `compliance.break_glass.review`, `compliance.consent.view`, `governance.approval.manage`, `reports.operational.view` |
| **Finance Admin** | `billing.day_end.reconcile`, `billing.discount.approve`, `billing.refund.approve`, `billing.tariff.manage`, `billing.view`, `governance.approval.manage`, `reports.financial.view` |
| **HR Admin** | `people.leave.manage`, `people.nurse_assignment.manage`, `people.payroll.manage`, `people.roster.view`, `people.shift.manage`, `people.staff.manage`, `reports.operational.view` |
| **Demo Evaluator** | `admin.logs.view`, `billing.view`, `clinical.summary.view`, `diagnostics.lab.view`, `diagnostics.radiology.view`, `front_office.appointment.view`, `front_office.patient.view`, `inpatient.bed.view`, `opd_desk.queue.view`, `people.roster.view`, `quality.view`, `reports.operational.view` |
| **Vendor Support** | `admin.health.view`, `admin.logs.view`, `vendor.session.audited` |
| **Doctor** | `admin.break_glass.use`, `clinical.consultation.manage`, `clinical.diagnosis.edit`, `clinical.discharge.decide`, `clinical.mar.view`, `clinical.order.create`, `clinical.order.view`, `clinical.prescription.create`, `clinical.prescription.view`, `clinical.soap_note.addendum`, `clinical.soap_note.create`, `clinical.soap_note.edit_own`, `clinical.soap_note.view`, `clinical.summary.view`, `clinical.triage.manage`, `clinical.vitals.view`, `diagnostics.lab.view`, `diagnostics.radiology.order`, `diagnostics.radiology.view`, `front_office.appointment.view`, `front_office.patient.view`, `inpatient.admission.order`, `inpatient.admission.view`, `mrd.clinical_doc.view` |
| **Telemedicine Doctor** | `clinical.consultation.manage`, `clinical.diagnosis.edit`, `clinical.order.create`, `clinical.order.view`, `clinical.prescription.create`, `clinical.prescription.view`, `clinical.soap_note.addendum`, `clinical.soap_note.create`, `clinical.soap_note.edit_own`, `clinical.soap_note.view`, `clinical.summary.view`, `clinical.telemedicine.consult`, `clinical.vitals.view`, `diagnostics.lab.view`, `diagnostics.radiology.view`, `front_office.appointment.view`, `front_office.patient.view` |
| **Nurse** | `clinical.handover.manage`, `clinical.mar.administer`, `clinical.mar.schedule`, `clinical.mar.view`, `clinical.nursing_note.create`, `clinical.order.acknowledge`, `clinical.order.view`, `clinical.summary.view`, `clinical.triage.manage`, `clinical.vitals.record`, `clinical.vitals.view`, `diagnostics.lab.view`, `diagnostics.radiology.view`, `front_office.patient.view`, `inpatient.admission.view`, `inpatient.bed.status_update`, `inpatient.bed.view` |
| **Ward Manager** | `clinical.summary.view`, `front_office.patient.view`, `inpatient.admission.view`, `inpatient.bed.allocate`, `inpatient.bed.status_update`, `inpatient.bed.transfer`, `inpatient.bed.view`, `people.roster.view`, `support.housekeeping.manage` |
| **OT Manager** | `clinical.summary.view`, `front_office.patient.view`, `ot.checklist.manage`, `ot.schedule.manage`, `ot.view` |
| **Receptionist** | `billing.view`, `front_office.appointment.book`, `front_office.appointment.edit`, `front_office.appointment.view`, `front_office.patient.edit`, `front_office.patient.register`, `front_office.patient.view`, `front_office.visitor.manage` |
| **OPD Desk Attendant** | `clinical.vitals.record`, `clinical.vitals.view`, `front_office.appointment.view`, `front_office.patient.view`, `opd_desk.checkin`, `opd_desk.queue.view`, `opd_desk.token.issue` |
| **Cashier** | `billing.advance.manage`, `billing.day_end.reconcile`, `billing.invoice.create`, `billing.payment.take`, `billing.receipt.print`, `billing.refund.request`, `billing.view`, `front_office.appointment.view`, `front_office.patient.view` |
| **Insurance/TPA Desk** | `billing.view`, `clinical.summary.view`, `front_office.patient.view`, `insurance.claims.manage`, `insurance.view` |
| **Lab Technician** | `diagnostics.lab.view`, `diagnostics.result.enter`, `diagnostics.result.release`, `diagnostics.result.verify`, `diagnostics.sample.collect`, `front_office.patient.view` |
| **Radiologist** | `diagnostics.radiology.report`, `diagnostics.radiology.view`, `front_office.patient.view` |
| **Blood Bank Technician** | `diagnostics.bloodbank.manage`, `diagnostics.bloodbank.view`, `front_office.patient.view` |
| **Dietitian** | `front_office.patient.view`, `inpatient.admission.view`, `support.dietetics.manage` |
| **Physiotherapist** | `clinical.summary.view`, `front_office.patient.view`, `support.physiotherapy.manage` |
| **MRD Officer** | `compliance.consent.view`, `front_office.patient.view`, `mrd.certificate.issue`, `mrd.clinical_doc.view`, `mrd.record.index`, `mrd.release.manage` |
| **Housekeeping Supervisor** | `support.housekeeping.manage` |
| **Biomedical Engineer** | `support.biomedical.manage` |
| **Ambulance Dispatcher** | `support.ambulance.manage` |
| **Security Officer** | `front_office.visitor.manage`, `support.security.manage` |
| **Store/Inventory Manager** | `support.store.manage` |
| **Mortuary Attendant** | `support.mortuary.manage` |
| **CSSD Technician** | `support.cssd.manage` |
| **Infection Control Nurse** | `inpatient.bed.view`, `quality.audit.manage`, `quality.view`, `support.infection_control.manage` |
| **Patient** | `patient_portal.self.book`, `patient_portal.self.feedback`, `patient_portal.self.pay`, `patient_portal.self.view` |
