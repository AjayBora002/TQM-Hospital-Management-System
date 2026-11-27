"""
test_appointments_task2.py -- Tests for Task 2: Appointments hardening, status history,
transitions, doctor schedules, and concurrency.
"""
import unittest
import threading
import sqlite3
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from database.db_manager import init_db, get_connection
import models.patient as patient_model
import models.doctor as doctor_model
import models.appointment as appointment_model
from utils.validators import validate_appointment_transition
from utils.exception_handler import ValidationError


class TestAppointmentsTask2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.patient_id1 = patient_model.add("Task2 Patient One", "Female", "1995-04-12", "B+", "+91-98765-11111", "City", None)
        cls.patient_id2 = patient_model.add("Task2 Patient Two", "Male", "1990-08-20", "O+", "+91-98765-22222", "City", None)
        cls.doctor_id = doctor_model.add("Dr. Schedule Specialist", "General Medicine", "+91-98765-33333")

    def test_01_status_transitions_valid_and_history(self):
        """Test valid state transitions write to appointment_status_history."""
        appt_id = appointment_model.add(
            self.patient_id1, self.doctor_id, "2026-12-10", "10:00",
            status="Scheduled", changed_by="receptionist", reason="Booking"
        )
        self.assertIsNotNone(appt_id)

        # Scheduled -> Confirmed
        appointment_model.update_status(appt_id, "Confirmed", changed_by="receptionist", reason="Phone confirmation")
        # Confirmed -> Checked-in
        appointment_model.update_status(appt_id, "Checked-in", changed_by="front_desk", reason="Arrived at clinic")
        # Checked-in -> Waiting
        appointment_model.update_status(appt_id, "Waiting", changed_by="nurse", reason="Vitals recorded")
        # Waiting -> In consultation
        appointment_model.update_status(appt_id, "In consultation", changed_by="doctor", reason="Called in")
        # In consultation -> Completed
        appointment_model.update_status(appt_id, "Completed", changed_by="doctor", reason="Consultation finished")

        row = appointment_model.get_by_id(appt_id)
        self.assertEqual(row["status"], "Completed")

        history = appointment_model.get_status_history(appt_id)
        # Should have 6 entries: initial + 5 transitions
        self.assertEqual(len(history), 6)
        self.assertEqual(history[0]["from_status"], None)
        self.assertEqual(history[0]["to_status"], "Scheduled")
        self.assertEqual(history[-1]["from_status"], "In consultation")
        self.assertEqual(history[-1]["to_status"], "Completed")

    def test_02_negative_invalid_status_transition(self):
        """Negative test: Disallowed transition must raise ValidationError."""
        appt_id = appointment_model.add(
            self.patient_id2, self.doctor_id, "2026-12-10", "11:00", status="Scheduled"
        )
        # Direct Scheduled -> Completed is not allowed
        with self.assertRaises(ValidationError):
            appointment_model.update_status(appt_id, "Completed", validate_transition=True)

        # Transition validator direct check
        with self.assertRaises(ValidationError):
            validate_appointment_transition("Completed", "Scheduled")

        with self.assertRaises(ValidationError):
            validate_appointment_transition("Cancelled", "In consultation")

    def test_03_negative_status_check_constraint(self):
        """Negative test: Status outside APPT_STATUS must be rejected by SQLite CHECK constraint."""
        conn = get_connection()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO appointments (patient_id, doctor_id, appt_date, appt_time, status, created_at) "
                    "VALUES (?, ?, '2026-12-15', '09:00', 'NonExistentStatus', '2026-12-15T09:00:00')",
                    (self.patient_id1, self.doctor_id)
                )
        finally:
            conn.close()

    def test_04_doctor_schedule_slot_derivation(self):
        """Test get_doctor_available_slots derives from doctor_schedule."""
        # 2026-12-11 is a Friday (weekday 4). Doctor was seeded with 09:00 - 17:00, 15 min slots.
        slots = appointment_model.get_doctor_available_slots(self.doctor_id, "2026-12-11")
        slot_names = [s["slot"] for s in slots]
        self.assertIn("09:00", slot_names)
        self.assertIn("09:15", slot_names)
        self.assertIn("09:30", slot_names)
        self.assertTrue(all(s["available"] for s in slots))

        # Book 09:15
        appointment_model.add(self.patient_id1, self.doctor_id, "2026-12-11", "09:15", "Scheduled")
        updated_slots = appointment_model.get_doctor_available_slots(self.doctor_id, "2026-12-11")
        s_0915 = next(s for s in updated_slots if s["slot"] == "09:15")
        self.assertFalse(s_0915["available"])

    def test_05_cancelled_and_noshow_slot_release(self):
        """Partial UNIQUE index ignores Cancelled and No-show, freeing the slot."""
        date_str = "2026-12-12"
        slot_str = "10:15"
        appt_id = appointment_model.add(self.patient_id1, self.doctor_id, date_str, slot_str, "Scheduled")

        # Cancelling allows re-booking the exact same slot
        appointment_model.update_status(appt_id, "Cancelled", changed_by="patient", reason="Patient cancelled")
        appt_id2 = appointment_model.add(self.patient_id2, self.doctor_id, date_str, slot_str, "Scheduled")
        self.assertIsNotNone(appt_id2)

    def test_06_concurrency_double_booking_one_succeeds(self):
        """Concurrency test: Two threads attempting to book the exact same slot; exactly one succeeds."""
        date_str = "2026-12-14"
        slot_str = "14:15"
        results = []
        errors = []

        def book(pid):
            try:
                new_id = appointment_model.add(pid, self.doctor_id, date_str, slot_str, "Scheduled")
                results.append(new_id)
            except Exception as e:
                errors.append(e)

        t1 = threading.Thread(target=book, args=(self.patient_id1,))
        t2 = threading.Thread(target=book, args=(self.patient_id2,))

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # Exactly one thread succeeds and one raises an IntegrityError or ValidationError
        self.assertEqual(len(results), 1, f"Expected 1 success, got {len(results)}. Errors: {errors}")
        self.assertEqual(len(errors), 1, f"Expected 1 error, got {len(errors)}. Successes: {results}")
        self.assertIsInstance(errors[0], (sqlite3.IntegrityError, ValidationError))


if __name__ == "__main__":
    unittest.main()
