"""
test_backup_restore_task7.py -- Tests for Task 7 Reliability: Backup Verification and Disaster Recovery Restore.

Validates:
1. Valid backup restoration into temporary database.
2. PRAGMA integrity_check validation on source and restored databases.
3. Matching table records between backup snapshot and restored database.
4. Negative test: Non-existent backup file raises FileNotFoundError.
5. Negative test: Corrupted backup file raises ValueError during integrity check.
"""
import os
import sys
import tempfile
import unittest
import sqlite3

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from scripts.restore_backup import restore_backup, validate_backup_integrity


class TestBackupRestoreTask7(unittest.TestCase):
    def setUp(self):
        # Create a temporary directory for test databases
        self.temp_dir = tempfile.TemporaryDirectory()
        self.source_db_path = os.path.join(self.temp_dir.name, "source_backup.db")
        self.target_db_path = os.path.join(self.temp_dir.name, "restored_target.db")

        # Create and populate a healthy source database
        conn = sqlite3.connect(self.source_db_path)
        cur = conn.cursor()
        cur.execute("CREATE TABLE test_data (id INTEGER PRIMARY KEY, name TEXT, val REAL);")
        cur.execute("INSERT INTO test_data (name, val) VALUES ('Heart Rate', 72.5), ('Blood Pressure', 120.0);")
        conn.commit()
        conn.close()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_01_restore_into_temp_db_and_verify_integrity(self):
        """Test healthy backup restoration into a temp database and verify integrity."""
        # Check source integrity
        self.assertTrue(validate_backup_integrity(self.source_db_path))

        # Restore into target
        result = restore_backup(self.source_db_path, self.target_db_path)
        self.assertTrue(result["success"])
        self.assertEqual(result["integrity"], "ok")
        self.assertTrue(os.path.exists(self.target_db_path))

        # Verify data matches in restored target
        conn = sqlite3.connect(self.target_db_path)
        cur = conn.cursor()
        rows = cur.execute("SELECT id, name, val FROM test_data ORDER BY id").fetchall()
        conn.close()

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0], (1, "Heart Rate", 72.5))
        self.assertEqual(rows[1], (2, "Blood Pressure", 120.0))

    def test_02_negative_nonexistent_backup(self):
        """Negative test: Attempting to restore non-existent file must raise FileNotFoundError."""
        bogus_path = os.path.join(self.temp_dir.name, "does_not_exist.db")
        with self.assertRaises(FileNotFoundError):
            restore_backup(bogus_path, self.target_db_path)

    def test_03_negative_corrupted_backup(self):
        """Negative test: Attempting to restore corrupted file must raise ValueError."""
        corrupt_path = os.path.join(self.temp_dir.name, "corrupt.db")
        # Write corrupted header / garbage bytes
        with open(corrupt_path, "wb") as f:
            f.write(b"SQLite format 3\x00" + b"\xff" * 500)

        with self.assertRaises((ValueError, sqlite3.DatabaseError)):
            restore_backup(corrupt_path, self.target_db_path)


if __name__ == "__main__":
    unittest.main()
