"""Isolated tests for local storage services."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from cryptography.fernet import Fernet

from src.storage.attachments import AttachmentService
from src.storage.backup import BackupManager
from src.storage.cache import CacheManager
from src.storage.config import ConfigManager
from src.storage.crypto import CryptoService
from src.storage.paths import StoragePaths


class TestLocalStorage(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.paths = StoragePaths(self.root)
        self.paths.ensure()
        self.crypto = CryptoService(
            key_path=self.paths.secrets_dir / "test.key",
            use_dpapi=False,
            fernet_key=Fernet.generate_key(),
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_config_round_trip_and_validation(self):
        config = ConfigManager(paths=self.paths)
        config.update({"ui.page_size": 9999, "storage.max_attachment_mb": 0})

        loaded = ConfigManager(paths=self.paths)
        self.assertEqual(loaded.get("ui.page_size"), 500)
        self.assertEqual(loaded.get("storage.max_attachment_mb"), 1)

    def test_crypto_is_idempotent_and_round_trips_bytes(self):
        encrypted = self.crypto.encrypt_text("catatan rahasia")
        self.assertTrue(encrypted.startswith("enc:v1:"))
        self.assertEqual(self.crypto.encrypt_text(encrypted), encrypted)
        self.assertEqual(self.crypto.decrypt_text(encrypted), "catatan rahasia")

        payload = b"receipt bytes"
        self.assertEqual(self.crypto.decrypt_bytes(self.crypto.encrypt_bytes(payload)), payload)

    def test_cache_encrypts_payload_and_invalidates_version(self):
        version = [1]
        cache = CacheManager(
            paths=self.paths,
            crypto=self.crypto,
            version_provider=lambda: version[0],
        )
        self.assertTrue(cache.set("summary", {"amount": 1200}))
        cache_file = next(self.paths.cache_dir.glob("*.json"))
        raw = json.loads(cache_file.read_text(encoding="utf-8"))
        self.assertTrue(raw["encrypted"])
        self.assertNotIn('"amount":1200', raw["payload"])
        self.assertEqual(cache.get("summary"), {"amount": 1200})

        version[0] = 2
        self.assertIsNone(cache.get("summary"))

    def test_attachment_is_encrypted_and_materializes(self):
        source = self.root / "receipt.txt"
        source.write_text("receipt secret", encoding="utf-8")
        service = AttachmentService(self.paths, crypto=self.crypto)

        metadata = service.store(source)
        stored = service.stored_path(metadata["stored_name"])
        self.assertNotEqual(stored.read_bytes(), source.read_bytes())
        self.assertEqual(service.materialize(metadata).read_text(encoding="utf-8"), "receipt secret")
        self.assertTrue(service.delete_file(metadata["stored_name"]))

    def test_backup_round_trip(self):
        connection = sqlite3.connect(self.paths.db_path)
        try:
            connection.executescript(
                """
                CREATE TABLE transactions (id TEXT PRIMARY KEY);
                CREATE TABLE categories (id TEXT PRIMARY KEY);
                CREATE TABLE targets (id TEXT PRIMARY KEY);
                CREATE TABLE target_allocations (id TEXT PRIMARY KEY);
                INSERT INTO transactions VALUES ('tx-1');
                """
            )
            connection.commit()
        finally:
            connection.close()

        manager = BackupManager(self.paths, crypto=self.crypto)
        backup = manager.create_backup("test")
        self.assertTrue(backup.is_file())
        self.assertEqual(manager.read_manifest(backup)["format"], 1)

        connection = sqlite3.connect(self.paths.db_path)
        connection.execute("DELETE FROM transactions")
        connection.commit()
        connection.close()

        result = manager.restore_backup(backup, create_safety_backup=False)
        self.assertEqual(result["restored_attachments"], 0)
        connection = sqlite3.connect(self.paths.db_path)
        try:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM transactions").fetchone()[0], 1)
        finally:
            connection.close()

    def test_auto_backup_scheduling_and_execution(self):
        from datetime import datetime, timedelta

        conn = sqlite3.connect(self.paths.db_path)
        conn.execute("CREATE TABLE transactions (id TEXT);")
        conn.commit()
        conn.close()

        config = ConfigManager(paths=self.paths)
        manager = BackupManager(self.paths, crypto=self.crypto, config=config)

        # 1. When interval is 'off', should not run
        config.update({"backup.auto_interval": "off"})
        due, _ = manager.should_run_auto_backup()
        self.assertFalse(due)

        # 2. When interval is 'daily' and no previous backup, should run
        config.update({"backup.auto_interval": "daily", "backup.last_auto_backup": ""})
        due, label = manager.should_run_auto_backup()
        self.assertTrue(due)
        self.assertEqual(label, "auto_daily")

        # 3. When last backup was 2 hours ago, should not run
        now = datetime.now()
        recent = (now - timedelta(hours=2)).isoformat(timespec="seconds")
        config.update({"backup.last_auto_backup": recent})
        due, _ = manager.should_run_auto_backup(now=now)
        self.assertFalse(due)

        # 4. When last backup was 25 hours ago, should run
        past_day = (now - timedelta(hours=25)).isoformat(timespec="seconds")
        config.update({"backup.last_auto_backup": past_day})
        due, label = manager.should_run_auto_backup(now=now)
        self.assertTrue(due)
        self.assertEqual(label, "auto_daily")

        # 5. When interval is weekly and last was 5 days ago -> False, 8 days ago -> True
        config.update({"backup.auto_interval": "weekly"})
        five_days = (now - timedelta(days=5)).isoformat(timespec="seconds")
        config.update({"backup.last_auto_backup": five_days})
        due, _ = manager.should_run_auto_backup(now=now)
        self.assertFalse(due)

        eight_days = (now - timedelta(days=8)).isoformat(timespec="seconds")
        config.update({"backup.last_auto_backup": eight_days})
        due, label = manager.should_run_auto_backup(now=now)
        self.assertTrue(due)
        self.assertEqual(label, "auto_weekly")

        # 6. Execute run_auto_backup_if_due and check config timestamp update
        backup_path = manager.run_auto_backup_if_due(now=now)
        self.assertIsNotNone(backup_path)
        self.assertTrue(backup_path.is_file())
        self.assertIn("auto_weekly", backup_path.name)
        self.assertEqual(config.get("backup.last_auto_backup"), now.isoformat(timespec="seconds"))


if __name__ == "__main__":
    unittest.main()
