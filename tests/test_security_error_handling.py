"""
Unit and Integration Tests for Security, Validation, RBAC, and Error Handling.
Verifies topic requirements:
- Input Validation & Sanitization
- Access Control (RBAC) & Password Hashing
- Global Exception Logging
"""
import unittest
import os
import shutil
from pathlib import Path

from src.core.constants import UserRole
from src.core.validators import (
    validate_amount,
    validate_date,
    validate_text_field,
    validate_target_allocation,
    sanitize_text,
)
from src.core.auth import auth_manager
from src.database.db_manager import DatabaseManager
from src.core.logger import get_logger, setup_logger


class TestInputValidation(unittest.TestCase):
    """Verifies input validation functions reject invalid data and sanitize strings."""

    def test_validate_amount_valid(self):
        valid, val, err = validate_amount("150.000")
        self.assertTrue(valid)
        self.assertEqual(val, 150000)
        self.assertEqual(err, "")

        valid, val, err = validate_amount(500000)
        self.assertTrue(valid)
        self.assertEqual(val, 500000)

    def test_validate_amount_invalid(self):
        # 0 or negative
        valid, _, err = validate_amount("0")
        self.assertFalse(valid)
        self.assertIn("harus lebih dari", err)

        # non numeric
        valid, _, err = validate_amount("abc")
        self.assertFalse(valid)

        # None
        valid, _, err = validate_amount(None)
        self.assertFalse(valid)

        # Exceeds max limit
        valid, _, err = validate_amount(2_000_000_000_000)
        self.assertFalse(valid)
        self.assertIn("melebihi batas", err)

    def test_validate_date(self):
        # Valid format
        valid, clean_date, _ = validate_date("25/12/2026")
        self.assertTrue(valid)
        self.assertEqual(clean_date, "25/12/2026")

        # Invalid format (ISO format should be rejected by DD/MM/YYYY rule)
        valid, _, err = validate_date("2026-12-25")
        self.assertFalse(valid)
        self.assertIn("DD/MM/YYYY", err)

        # Impossible calendar date
        valid, _, err = validate_date("31/02/2026")
        self.assertFalse(valid)

        # Empty
        valid, _, err = validate_date("")
        self.assertFalse(valid)

    def test_validate_text_field(self):
        # Normal
        valid, clean, _ = validate_text_field("   Makanan Pokok   ", "Kategori", min_length=2)
        self.assertTrue(valid)
        self.assertEqual(clean, "Makanan Pokok")

        # Too short
        valid, _, err = validate_text_field("A", "Kategori", min_length=2)
        self.assertFalse(valid)
        self.assertIn("minimal", err)

        # Whitespace only
        valid, _, err = validate_text_field("     ", "Kategori")
        self.assertFalse(valid)

        # Control characters stripped
        dirty = "Gaji\x00\x08Bulanan"
        cleaned = sanitize_text(dirty)
        self.assertEqual(cleaned, "GajiBulanan")

    def test_validate_target_allocation(self):
        # Valid allocation
        valid, _ = validate_target_allocation(amount=100000, current_balance=500000, collected_amount=200000, target_amount=1000000)
        self.assertTrue(valid)

        # Amount exceeds balance
        valid, err = validate_target_allocation(amount=600000, current_balance=500000, collected_amount=200000, target_amount=1000000)
        self.assertFalse(valid)
        self.assertIn("Saldo tidak mencukupi", err)

        # Amount exceeds remaining target deficit
        valid, err = validate_target_allocation(amount=900000, current_balance=2000000, collected_amount=200000, target_amount=1000000)
        self.assertFalse(valid)
        self.assertIn("melebihi sisa target", err)


class TestSecurityAndRBAC(unittest.TestCase):
    """Verifies authentication, PBKDF2 hashing, and Role-Based Access Control."""

    @classmethod
    def setUpClass(cls):
        cls.db = DatabaseManager(":memory:")

    def test_password_hashing_and_verification(self):
        pwd = "SecretPassword123!"
        pwd_hash, salt = self.db.hash_password(pwd)
        self.assertNotEqual(pwd, pwd_hash)
        self.assertTrue(len(pwd_hash) >= 64)
        self.assertTrue(len(salt) >= 16)

        # Verify correct
        self.assertTrue(self.db.verify_password(pwd, pwd_hash, salt))
        # Verify incorrect
        self.assertFalse(self.db.verify_password("WrongPassword", pwd_hash, salt))

    def test_seeded_users_exist(self):
        admin = self.db.get_user_by_username("admin")
        self.assertIsNotNone(admin)
        self.assertEqual(admin.role, UserRole.ADMIN)

        user = self.db.get_user_by_username("user")
        self.assertIsNotNone(user)
        self.assertEqual(user.role, UserRole.USER)

    def test_auth_manager_session_and_rbac(self):
        # 1. Login as standard user
        success, _, usr = auth_manager.login("user", "user123")
        self.assertTrue(success)
        self.assertEqual(auth_manager.role, UserRole.USER)
        self.assertFalse(auth_manager.is_admin)

        # Check permissions for standard user
        self.assertFalse(auth_manager.can_manage_categories())
        self.assertFalse(auth_manager.can_delete_transactions())
        self.assertFalse(auth_manager.can_reset_database())
        self.assertTrue(auth_manager.can_export_backup())

        # 2. Login as admin
        success, _, adm = auth_manager.login("admin", "admin123")
        self.assertTrue(success)
        self.assertEqual(auth_manager.role, UserRole.ADMIN)
        self.assertTrue(auth_manager.is_admin)

        # Check permissions for admin
        self.assertTrue(auth_manager.can_manage_categories())
        self.assertTrue(auth_manager.can_delete_transactions())
        self.assertTrue(auth_manager.can_reset_database())

        # 3. Invalid credentials
        success, err, _ = auth_manager.login("admin", "wrongpassword")
        self.assertFalse(success)
        self.assertIn("salah", err.lower())

        # 4. Logout
        auth_manager.logout()
        self.assertFalse(auth_manager.is_authenticated)
        self.assertEqual(auth_manager.role, "guest")


class TestLoggingSystem(unittest.TestCase):
    """Verifies file and stream logging setup."""

    def test_logger_writes_to_file(self):
        logger = setup_logger("test_logger")
        self.assertIsNotNone(logger)
        logger.info("Test log line for validation.")

        log_path = Path("data/logs/app.log")
        self.assertTrue(log_path.exists())


class TestPinSecurity(unittest.TestCase):
    """Verifies optional PIN security hashing and verification logic."""

    def test_pin_hash_and_verify(self):
        from src.views.components.pin_dialog import hash_pin, verify_pin
        pin = "1234"
        p_hash, salt = hash_pin(pin)
        self.assertTrue(verify_pin("1234", p_hash, salt))
        self.assertFalse(verify_pin("9999", p_hash, salt))
        self.assertFalse(verify_pin("123", p_hash, salt))

    def test_pin_config_schema(self):
        from src.storage.config import DEFAULT_CONFIG
        self.assertIn("security", DEFAULT_CONFIG)
        self.assertFalse(DEFAULT_CONFIG["security"]["pin_enabled"])


if __name__ == "__main__":
    unittest.main()
