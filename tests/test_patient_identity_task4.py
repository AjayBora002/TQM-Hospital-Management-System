"""
test_patient_identity_task4.py -- Tests for Task 4: UHID uniqueness, ABHA validation,
patient identifiers, duplicate checks with override, and input masking.
"""
import unittest
import tkinter as tk
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from database.db_manager import init_db, get_connection
import models.patient as patient_model
from utils.validators import validate_abha_number, validate_pincode
from utils.exception_handler import ValidationError
from widgets.masked_entries import AbhaMaskEntry, PincodeMaskEntry, DateMaskEntry


class DummyKeyEvent:
    def __init__(self, char="", keysym="", state=0):
        self.char = char
        self.keysym = keysym
        self.state = state


class TestPatientIdentityTask4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass
        conn = get_connection()
        try:
            conn.execute("DELETE FROM patients WHERE full_name IN ('UHID Test Patient', 'Aarav Sharma', 'Different Person', 'Vikram Seth', 'Identifier Test Patient') OR phone LIKE '%-99001' OR phone LIKE '%-88111' OR phone LIKE '%-77222' OR phone LIKE '%-66333'")
            conn.commit()
        finally:
            conn.close()

    def setUp(self):
        conn = get_connection()
        try:
            conn.execute("DELETE FROM patients WHERE full_name IN ('UHID Test Patient', 'Aarav Sharma', 'Different Person', 'Vikram Seth', 'Identifier Test Patient') OR phone LIKE '%-99001' OR phone LIKE '%-88111' OR phone LIKE '%-77222' OR phone LIKE '%-66333'")
            conn.commit()
        finally:
            conn.close()

    def test_01_uhid_format_and_uniqueness(self):
        """UHID must be automatically formatted and unique per patient."""
        pid = patient_model.add(
            full_name="UHID Test Patient",
            gender="Female",
            dob="1992-03-15",
            blood_group="A+",
            phone="+91-98765-99001",
            address="Dehradun",
            abha_number="12345678901234"
        )
        p = patient_model.get_by_id(pid)
        self.assertIsNotNone(p.get("uhid"))
        self.assertTrue(p["uhid"].startswith("UHID-2026-"))
        self.assertEqual(p["abha_number"], "12-3456-7890-1234")

    def test_02_abha_validation_positive_and_negative(self):
        """ABHA validation: Exactly 14 digits allowed; non-14-digit strings rejected."""
        # 14 digits valid
        cleaned = validate_abha_number("12345678901234")
        self.assertEqual(cleaned, "12-3456-7890-1234")

        # Hyphenated 14 digits valid
        cleaned_hyphen = validate_abha_number("12-3456-7890-1234")
        self.assertEqual(cleaned_hyphen, "12-3456-7890-1234")

        # Nullable
        self.assertIsNone(validate_abha_number(None))
        self.assertIsNone(validate_abha_number(""))

        # Negative: 12 digits (too short)
        with self.assertRaises(ValidationError):
            validate_abha_number("123456789012")

        # Negative: 16 digits (too long)
        with self.assertRaises(ValidationError):
            validate_abha_number("1234567890123456")

        # Negative: Letters
        with self.assertRaises(ValidationError):
            validate_abha_number("1234ABCD901234")

    def test_03_duplicate_check_blocks_creation_without_override(self):
        """Duplicate detection: Same normalized name + dob, or phone must be blocked."""
        phone = "+91-98765-88111"
        pid1 = patient_model.add(
            full_name="Aarav Sharma",
            gender="Male",
            dob="1985-07-20",
            blood_group="B+",
            phone=phone,
            check_duplicate=True
        )
        self.assertIsNotNone(pid1)

        # 1. Attempt exact duplicate (same name + dob + phone)
        with self.assertRaises(ValidationError) as ctx:
            patient_model.add(
                full_name="Aarav Sharma",
                gender="Male",
                dob="1985-07-20",
                blood_group="B+",
                phone=phone,
                check_duplicate=True
            )
        self.assertIn("duplicate", str(ctx.exception).lower())

        # 2. Attempt duplicate by phone only (different name)
        with self.assertRaises(ValidationError) as ctx:
            patient_model.add(
                full_name="Different Person",
                gender="Female",
                dob="1999-01-01",
                blood_group="O+",
                phone=phone,
                check_duplicate=True
            )
        self.assertIn("duplicate", str(ctx.exception).lower())

        # 3. Attempt duplicate by normalized name + dob (e.g. Dr. Aarav Sharma with extra spaces)
        with self.assertRaises(ValidationError) as ctx:
            patient_model.add(
                full_name="Dr.  Aarav   Sharma  ",
                gender="Male",
                dob="1985-07-20",
                blood_group="B+",
                phone="+91-91111-22222",
                check_duplicate=True
            )
        self.assertIn("duplicate", str(ctx.exception).lower())

    def test_04_duplicate_override_with_reason_succeeds_and_logs(self):
        """Duplicate creation with override=True and reason must succeed and log in audit trail."""
        phone = "+91-98765-77222"
        patient_model.add(
            full_name="Vikram Seth",
            gender="Male",
            dob="1975-11-10",
            blood_group="AB+",
            phone=phone,
            check_duplicate=True
        )

        # Override creation
        override_reason = "Verified distinct individual with identical name/phone"
        pid2 = patient_model.add(
            full_name="Vikram Seth",
            gender="Male",
            dob="1975-11-10",
            blood_group="AB+",
            phone=phone,
            override=True,
            override_reason=override_reason,
            performed_by="dr_supervisor",
            check_duplicate=True
        )
        self.assertIsNotNone(pid2)

        # Verify audit log captures the override
        conn = get_connection()
        try:
            audit = conn.execute(
                "SELECT * FROM audit_log WHERE table_name = 'patients' AND record_id = ? AND details LIKE '%OVERRIDE%'",
                (pid2,)
            ).fetchone()
            self.assertIsNotNone(audit)
            self.assertIn(override_reason, audit["details"])
        finally:
            conn.close()

    def test_05_patient_identifiers_aadhaar_masking(self):
        """Patient identifiers table stores ID; raw Aadhaar must never be stored in plain text."""
        pid = patient_model.add(
            full_name="Identifier Test Patient",
            gender="Female",
            dob="1991-09-09",
            blood_group="O-",
            phone="+91-98765-66333"
        )
        # Store Aadhaar -> must be masked
        ident_id = patient_model.add_identifier(pid, "Aadhaar", "1234-5678-9012")
        self.assertIsNotNone(ident_id)

        idents = patient_model.get_identifiers(pid)
        self.assertEqual(len(idents), 1)
        self.assertEqual(idents[0]["id_type"], "Aadhaar")
        # Masked to XXXX-XXXX-9012
        self.assertEqual(idents[0]["id_value"], "XXXX-XXXX-9012")
        self.assertNotIn("1234", idents[0]["id_value"])

    def test_06_input_masking_widgets(self):
        """Input masking for ABHA (14 digits), Pincode (6 digits), Date (YYYY-MM-DD)."""
        # 1. ABHA Mask Entry
        abha_entry = AbhaMaskEntry(self.root)
        for d in "12345678901234":
            abha_entry._on_key_press(DummyKeyEvent(char=d, keysym=d))
        self.assertEqual(abha_entry.get(), "12-3456-7890-1234")
        self.assertEqual(abha_entry.get_digits(), "12345678901234")

        # Reject non-digits
        abha_entry._on_key_press(DummyKeyEvent(char="X", keysym="X"))
        self.assertEqual(abha_entry.get(), "12-3456-7890-1234")

        # 2. Pincode Mask Entry
        pin_entry = PincodeMaskEntry(self.root)
        for d in "24800199":  # Extra digits rejected
            pin_entry._on_key_press(DummyKeyEvent(char=d, keysym=d))
        self.assertEqual(pin_entry.get(), "248001")
        self.assertEqual(pin_entry.get_digits(), "248001")

        # 3. Date Mask Entry
        date_entry = DateMaskEntry(self.root)
        for d in "19950412":
            date_entry._on_key_press(DummyKeyEvent(char=d, keysym=d))
        self.assertEqual(date_entry.get(), "1995-04-12")
        self.assertEqual(date_entry.get_digits(), "19950412")


if __name__ == "__main__":
    unittest.main()
