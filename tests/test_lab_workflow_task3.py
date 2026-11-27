"""
test_lab_workflow_task3.py -- Unit tests for Task 3: Lab workflow state machine,
billing gates (SR-LAB-05), verification gates, and status history.
"""
import unittest
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from database.db_manager import init_db, get_connection
import models.patient as patient_model
import models.doctor as doctor_model
import models.lab_test as lab_model
import models.bill as bill_model
from utils.validators import validate_lab_order_transition
from utils.exception_handler import ValidationError


class TestLabWorkflowTask3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.patient_id = patient_model.add("Lab Workflow Patient", "Male", "1988-06-15", "O+", "+91-99887-11111", "Haridwar", None)
        cls.doctor_id = doctor_model.add("Dr. Lab Director", "General Medicine", "+91-99887-22222")

    def test_01_full_state_machine_happy_path_and_history(self):
        """Happy path: Ordered -> Billing Pending -> Paid -> Sample Pending -> Collected -> Processing -> Verified -> Released -> Completed."""
        test_id = lab_model.order_test(
            patient_id=self.patient_id,
            doctor_id=self.doctor_id,
            test_name="Hemoglobin",
            status="Ordered",
            performed_by="dr_smith"
        )
        self.assertIsNotNone(test_id)
        test = lab_model.get_by_id(test_id)
        self.assertEqual(test["status"], "Ordered")

        # Create bill and link it
        bill_id, _ = bill_model.add(self.patient_id, 0, 0, 350.0, "Cash", "Unpaid")
        lab_model.link_bill(test_id, bill_id)
        test = lab_model.get_by_id(test_id)
        self.assertEqual(test["status"], "Billing Pending")

        # Mark bill as paid -> order can transition to Paid
        bill_model.update_status(bill_id, "Paid")
        lab_model.update_status(test_id, "Paid", changed_by="cashier", reason="Bill paid in full")
        test = lab_model.get_by_id(test_id)
        self.assertEqual(test["status"], "Paid")

        # Paid -> Sample Pending
        lab_model.update_status(test_id, "Sample Pending", changed_by="lab_desk", reason="Ready for phlebotomy")
        test = lab_model.get_by_id(test_id)
        self.assertEqual(test["status"], "Sample Pending")

        # Sample Pending -> Collected
        lab_model.collect_sample(test_id, collected_by="phlebotomist_rahul", notes="Blood drawn from left arm")
        test = lab_model.get_by_id(test_id)
        self.assertEqual(test["status"], "Collected")
        self.assertIsNotNone(test["sample_collected_at"])

        # Collected -> Processing
        lab_model.update_status(test_id, "Processing", changed_by="lab_tech", reason="Loaded into hematology analyzer")
        test = lab_model.get_by_id(test_id)
        self.assertEqual(test["status"], "Processing")

        # Record result
        lab_model.record_result(test_id, 14.2, notes="Normal adult male reading", performed_by="lab_tech")

        # Processing -> Verified
        lab_model.verify_result(test_id, verified_by="dr_pathologist", notes="Quality controls within limit")
        test = lab_model.get_by_id(test_id)
        self.assertEqual(test["status"], "Verified")
        self.assertEqual(test["verified_by"], "dr_pathologist")
        self.assertIsNotNone(test["verified_at"])

        # Verified -> Released
        lab_model.release_result(test_id, released_by="dr_pathologist", notes="Released to patient portal")
        test = lab_model.get_by_id(test_id)
        self.assertEqual(test["status"], "Released")

        # Released -> Completed
        lab_model.update_status(test_id, "Completed", changed_by="system", reason="Delivered")
        test = lab_model.get_by_id(test_id)
        self.assertEqual(test["status"], "Completed")

        # Verify status history captures every transition
        history = lab_model.get_status_history(test_id)
        self.assertGreaterEqual(len(history), 8)
        statuses = [h["to_status"] for h in history]
        self.assertIn("Ordered", statuses)
        self.assertIn("Billing Pending", statuses)
        self.assertIn("Paid", statuses)
        self.assertIn("Sample Pending", statuses)
        self.assertIn("Collected", statuses)
        self.assertIn("Processing", statuses)
        self.assertIn("Verified", statuses)
        self.assertIn("Released", statuses)

    def test_02_negative_unpaid_order_blocks_collection(self):
        """Negative test (SR-LAB-05): Sample collection must be blocked while linked bill is unpaid."""
        test_id = lab_model.order_test(
            patient_id=self.patient_id,
            doctor_id=self.doctor_id,
            test_name="Lipid Profile",
            status="Ordered"
        )
        bill_id, _ = bill_model.add(self.patient_id, 0, 0, 750.0, "Card", "Unpaid")
        lab_model.link_bill(test_id, bill_id)

        # Attempting to jump to Collected with unpaid bill
        with self.assertRaises(ValidationError) as ctx:
            lab_model.update_status(test_id, "Collected", validate_transition=False)
        self.assertIn("unpaid", str(ctx.exception).lower())

        # Attempting to jump to Processing with unpaid bill
        with self.assertRaises(ValidationError) as ctx:
            lab_model.update_status(test_id, "Processing", validate_transition=False)
        self.assertIn("unpaid", str(ctx.exception).lower())

    def test_03_negative_skipped_state_rejected(self):
        """Negative test: Transition validator blocks skipped workflow states."""
        test_id = lab_model.order_test(
            patient_id=self.patient_id,
            doctor_id=self.doctor_id,
            test_name="Thyroid Profile",
            status="Ordered"
        )
        # Cannot jump from Ordered directly to Collected
        with self.assertRaises(ValidationError):
            lab_model.update_status(test_id, "Collected", validate_transition=True)

        # Direct transition validator checks
        with self.assertRaises(ValidationError):
            validate_lab_order_transition("Ordered", "Processing")

        with self.assertRaises(ValidationError):
            validate_lab_order_transition("Sample Pending", "Verified")

        with self.assertRaises(ValidationError):
            validate_lab_order_transition("Completed", "Ordered")

    def test_04_negative_unverified_release_rejected(self):
        """Negative test: Result cannot be released before medical verification."""
        test_id = lab_model.order_test(
            patient_id=self.patient_id,
            doctor_id=self.doctor_id,
            test_name="Urine Routine",
            status="Ordered"
        )
        # Advance to Processing
        lab_model.update_status(test_id, "Billing Pending", validate_transition=False)
        lab_model.update_status(test_id, "Paid", validate_transition=False)
        lab_model.update_status(test_id, "Sample Pending", validate_transition=False)
        lab_model.update_status(test_id, "Collected", validate_transition=False)
        lab_model.update_status(test_id, "Processing", validate_transition=False)

        # Attempt release directly from Processing without verification
        with self.assertRaises(ValidationError):
            lab_model.update_status(test_id, "Released", validate_transition=True)

        # Even with validate_transition=False, verification gate check blocks release if unverified
        with self.assertRaises(ValidationError) as ctx:
            lab_model.update_status(test_id, "Released", validate_transition=False)
        self.assertIn("verif", str(ctx.exception).lower())


if __name__ == "__main__":
    unittest.main()
