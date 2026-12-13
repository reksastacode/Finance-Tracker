"""
Database Manager for Keuangan Mandiri.
Implements local persistent storage using SQLite 3 with WAL mode,
thread-safe connection pooling, full CRUD operations, automatic audit timestamps
(created_at, updated_at), database triggers, and automatic seeding.
"""
import os
import uuid
import random
import sqlite3
import hashlib
import secrets
import threading
from typing import List, Optional, Tuple, Dict, Any
from datetime import datetime

from src.core.constants import TransactionType, TargetPriority, UserRole
from src.core.logger import get_logger
from src.database.models import (
    AttachmentModel,
    CategoryModel,
    TargetModel,
    TransactionModel,
    TargetAllocationModel,
    UserModel,
    _current_timestamp_str
)
from src.storage.crypto import CryptoError, get_crypto
from src.storage.paths import StoragePaths

# Resolve default SQLite database path in project root / data
_STORAGE_PATHS = StoragePaths()
DEFAULT_DATA_DIR = str(_STORAGE_PATHS.base_dir)
DEFAULT_DB_PATH = str(_STORAGE_PATHS.db_path)
logger = get_logger("db_manager")


class DatabaseManager:
    """
    Central database manager handling SQLite connections, schema initialization,
    automatic column migrations, audit triggers, and transactional CRUD operations.
    """
    _instance = None
    _lock = threading.Lock()

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._thread_local = threading.local()
        self._crypto = get_crypto()
        self.encryption_enabled = self._read_encryption_enabled()

        # Ensure database directory exists
        if db_path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)

        # Initialize schema, migrations, and seed data
        self._init_schema()
        self._seed_initial_data_if_empty()
        self._migrate_encryption()

    @classmethod
    def instance(cls, db_path: str = DEFAULT_DB_PATH) -> "DatabaseManager":
        """Singleton accessor."""
        with cls._lock:
            if cls._instance is None:
                cls._instance = DatabaseManager(db_path)
            return cls._instance

    @classmethod
    def reset_instance(cls, db_path: str = DEFAULT_DB_PATH) -> "DatabaseManager":
        """Resets singleton instance (useful for test isolation)."""
        with cls._lock:
            cls._instance = DatabaseManager(db_path)
            return cls._instance

    def get_connection(self) -> sqlite3.Connection:
        """
        Retrieves a thread-safe connection instance for the calling thread.
        Enables WAL mode and foreign key constraints for reliable concurrency.
        """
        if not hasattr(self._thread_local, "conn") or self._thread_local.conn is None:
            conn = sqlite3.connect(
                self.db_path,
                timeout=30.0,
                check_same_thread=False
            )
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            if self.db_path != ":memory:":
                cursor.execute("PRAGMA journal_mode = WAL;")
            cursor.execute("PRAGMA synchronous = NORMAL;")
            cursor.execute("PRAGMA foreign_keys = ON;")
            cursor.execute("PRAGMA cache_size = -64000;")  # 64MB memory cache
            cursor.close()
            self._thread_local.conn = conn

        return self._thread_local.conn

    def _init_schema(self):
        """Creates tables, audit timestamps, triggers, and indexes."""
        conn = self.get_connection()
        cursor = conn.cursor()

        # 1. Categories Table (Grid Component)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 2. Targets Table (Grid & Modal Form Component)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS targets (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                target_amount INTEGER NOT NULL,
                collected_amount INTEGER NOT NULL DEFAULT 0,
                start_date TEXT,
                deadline_date TEXT,
                priority TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 3. Transactions Table (Table & Form Input Component)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                category TEXT NOT NULL,
                amount INTEGER NOT NULL,
                date TEXT NOT NULL,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 4. Target Allocations Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS target_allocations (
                id TEXT PRIMARY KEY,
                target_id TEXT NOT NULL,
                target_name TEXT NOT NULL,
                amount INTEGER NOT NULL,
                date TEXT NOT NULL,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 5. Application Settings Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );
        """)

        # 6. Transaction Attachments (local file storage metadata)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attachments (
                id TEXT PRIMARY KEY,
                transaction_id TEXT NOT NULL,
                stored_name TEXT NOT NULL,
                original_name_enc TEXT NOT NULL,
                mime_type TEXT,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                sha256 TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (transaction_id)
                    REFERENCES transactions(id) ON DELETE CASCADE
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_attach_tx ON attachments(transaction_id);")

        # 7. Users Table (Authentication & RBAC)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                full_name TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);")

        # Cache invalidation version.  The row must exist before data triggers
        # can increment it.
        cursor.execute("INSERT OR IGNORE INTO app_settings (key, value) VALUES ('data_version', '0');")

        # --- Automatic Schema Migrations (Ensure created_at and updated_at exist) ---
        self._ensure_column(cursor, "categories", "created_at", "TIMESTAMP")
        self._ensure_column(cursor, "categories", "updated_at", "TIMESTAMP")
        self._ensure_column(cursor, "targets", "created_at", "TIMESTAMP")
        self._ensure_column(cursor, "targets", "updated_at", "TIMESTAMP")
        self._ensure_column(cursor, "transactions", "created_at", "TIMESTAMP")
        self._ensure_column(cursor, "transactions", "updated_at", "TIMESTAMP")
        self._ensure_column(cursor, "target_allocations", "created_at", "TIMESTAMP")

        # --- Audit Triggers for automatic updated_at maintenance ---
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_categories_updated_at
            AFTER UPDATE ON categories
            FOR EACH ROW
            BEGIN
                UPDATE categories SET updated_at = CURRENT_TIMESTAMP WHERE id = OLD.id;
            END;
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_targets_updated_at
            AFTER UPDATE ON targets
            FOR EACH ROW
            BEGIN
                UPDATE targets SET updated_at = CURRENT_TIMESTAMP WHERE id = OLD.id;
            END;
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_transactions_updated_at
            AFTER UPDATE ON transactions
            FOR EACH ROW
            BEGIN
                UPDATE transactions SET updated_at = CURRENT_TIMESTAMP WHERE id = OLD.id;
            END;
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_users_updated_at
            AFTER UPDATE ON users
            FOR EACH ROW
            BEGIN
                UPDATE users SET updated_at = CURRENT_TIMESTAMP WHERE id = OLD.id;
            END;
        """)

        # --- Monotonic data version used by the persistent cache ---
        for table_name in ("categories", "targets", "transactions", "target_allocations", "attachments"):
            for event_name in ("INSERT", "UPDATE", "DELETE"):
                cursor.execute(f"""
                    CREATE TRIGGER IF NOT EXISTS trg_{table_name}_{event_name.lower()}_version
                    AFTER {event_name} ON {table_name}
                    FOR EACH ROW
                    BEGIN
                        UPDATE app_settings
                        SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT)
                        WHERE key = 'data_version';
                    END;
                """)

        # --- Performance & Timestamp Indexes ---
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(date);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_type ON transactions(type);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_category ON transactions(category);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_created ON transactions(created_at);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cat_type ON categories(type);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cat_created ON categories(created_at);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_targets_created ON targets(created_at);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_alloc_target ON target_allocations(target_id);")

        conn.commit()
        cursor.close()

    def _ensure_column(self, cursor: sqlite3.Cursor, table_name: str, column_name: str, col_def: str):
        """Adds column to table if it doesn't already exist (safe migration)."""
        cursor.execute(f"PRAGMA table_info({table_name});")
        columns = [row["name"] for row in cursor.fetchall()]
        if column_name not in columns:
            cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {col_def};")
            cursor.execute(f"UPDATE {table_name} SET {column_name} = CURRENT_TIMESTAMP WHERE {column_name} IS NULL;")

    # =========================================================================
    # LOCAL STORAGE / ENCRYPTION
    # =========================================================================

    def _read_encryption_enabled(self) -> bool:
        """Reads the user's encryption preference from config.json."""
        try:
            from src.storage.config import get_config

            return bool(get_config().get("encryption.enabled", True))
        except (ImportError, OSError, KeyError, ValueError, TypeError) as exc:
            logger.warning(f"Failed to read encryption config; defaulting to enabled: {exc}")
            return True

    def _crypt(self, value: str | None) -> str:
        """Encrypts a value for storage, respecting the current toggle."""
        if value is None or value == "":
            return value or ""
        if self.encryption_enabled:
            return self._crypto.encrypt_text(value)
        # When encryption is turned off, make sure old encrypted values do not
        # remain in newly written rows.
        return self._crypto.decrypt_text(value)

    def _decrypt(self, value: str | None) -> str:
        """Transparently decrypts a database value; plaintext is untouched."""
        if value is None or value == "":
            return value or ""
        return self._crypto.decrypt_text(value)

    def _migrate_encryption(self):
        """
        Encrypts existing plaintext sensitive fields once.

        The operation is idempotent because encrypted values carry the
        ``enc:v1:`` marker.  A full encrypted backup is created before the
        first migration so users can roll back if a profile/key issue occurs.
        """
        if not self.encryption_enabled:
            return
        conn = self.get_connection()
        cursor = conn.cursor()

        sensitive_queries = [
            ("categories", "description", "id"),
            ("targets", "notes", "id"),
            ("transactions", "notes", "id"),
            ("attachments", "original_name_enc", "id"),
        ]
        pending = 0
        for table, column, pk in sensitive_queries:
            cursor.execute(
                f"SELECT COUNT(*) AS cnt FROM {table} "
                f"WHERE {column} IS NOT NULL AND {column} != '' AND {column} NOT LIKE 'enc:v1:%';"
            )
            pending += int(cursor.fetchone()["cnt"])

        if pending > 0:
            self._create_pre_migration_backup()
            update_cursor = conn.cursor()
            try:
                for table, column, pk in sensitive_queries:
                    cursor.execute(
                        f"SELECT {pk} AS row_id, {column} AS value FROM {table} "
                        f"WHERE {column} IS NOT NULL AND {column} != '' AND {column} NOT LIKE 'enc:v1:%';"
                    )
                    while rows := cursor.fetchmany(500):
                        for row in rows:
                            update_cursor.execute(
                                f"UPDATE {table} SET {column} = ? WHERE {pk} = ?;",
                                (self._crypto.encrypt_text(row["value"]), row["row_id"]),
                            )
                update_cursor.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('encryption_enabled', '1');")
                conn.commit()
            finally:
                update_cursor.close()

        cursor.close()

    def _create_pre_migration_backup(self):
        """Creates an encrypted safety backup before changing stored data."""
        if self.db_path == ":memory:":
            return
        try:
            from src.storage.backup import BackupManager
            from src.storage.paths import StoragePaths

            paths = StoragePaths(os.path.dirname(os.path.abspath(self.db_path)))
            BackupManager(paths).create_backup("pre_encryption")
        except (ImportError, OSError, sqlite3.Error, CryptoError, RuntimeError) as exc:
            # Migration must still proceed if a backup cannot be created; the
            # caller can retry after resolving disk permission issues.
            logger.warning(f"Pre-migration backup skipped: {exc}")

    def set_encryption_enabled(self, enabled: bool) -> bool:
        """Encrypts or decrypts every sensitive field and persists the toggle."""
        enabled = bool(enabled)
        conn = self.get_connection()
        cursor = conn.cursor()
        update_cursor = conn.cursor()
        try:
            for table, column, pk in (
                ("categories", "description", "id"),
                ("targets", "notes", "id"),
                ("transactions", "notes", "id"),
                ("attachments", "original_name_enc", "id"),
            ):
                cursor.execute(f"SELECT {pk} AS row_id, {column} AS value FROM {table};")
                while rows := cursor.fetchmany(500):
                    for row in rows:
                        value = row["value"]
                        if value is None or value == "":
                            continue
                        if enabled:
                            new_value = self._crypto.encrypt_text(value)
                        else:
                            new_value = self._crypto.decrypt_text(value)
                        update_cursor.execute(
                            f"UPDATE {table} SET {column} = ? WHERE {pk} = ?;",
                            (new_value, row["row_id"]),
                        )
            update_cursor.execute(
                "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('encryption_enabled', ?);",
                ("1" if enabled else "0",),
            )
            conn.commit()
            self.encryption_enabled = enabled
            try:
                from src.storage.config import get_config

                get_config().set("encryption.enabled", enabled)
            except (ImportError, OSError, ValueError, TypeError) as exc:
                logger.warning(f"Failed to persist encryption toggle in config: {exc}")
            try:
                from src.storage.cache import get_cache

                get_cache().clear()
            except (ImportError, OSError, ValueError, RuntimeError) as exc:
                logger.warning(f"Failed to clear cache after encryption toggle: {exc}")
            return True
        except (sqlite3.Error, CryptoError):
            conn.rollback()
            return False
        finally:
            update_cursor.close()
            cursor.close()

    def get_data_version(self) -> int:
        try:
            return int(self.get_setting("data_version", "0") or "0")
        except (TypeError, ValueError):
            return 0

    def _bump_data_version(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE app_settings SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT) "
            "WHERE key = 'data_version';"
        )
        conn.commit()
        cursor.close()

    def _seed_initial_data_if_empty(self):
        """Seeds standard categories if DB is empty, keeping transactions at 0 for real user input."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) AS cnt FROM categories;")
        cat_count = cursor.fetchone()["cnt"]

        if cat_count == 0:
            now_ts = _current_timestamp_str()

            # 1. Seed Categories
            initial_categories = [
                CategoryModel(str(uuid.uuid4()), "Makan", TransactionType.PENGELUARAN, "Pengeluaran untuk makan dan minum", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Transportasi", TransactionType.PENGELUARAN, "Pengeluaran untuk perjalanan dan transportasi", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Hiburan", TransactionType.PENGELUARAN, "Pengeluaran untuk hiburan dan rekreasi", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Pendidikan", TransactionType.PENGELUARAN, "Pengeluaran untuk keperluan pendidikan dan kursus", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Belanja", TransactionType.PENGELUARAN, "Pengeluaran untuk kebutuhan belanja", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Kesehatan", TransactionType.PENGELUARAN, "Pengeluaran untuk kesehatan dan obat-obatan", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Liburan", TransactionType.PENGELUARAN, "Pengeluaran untuk liburan (foya-foya)", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Transfer", TransactionType.PENGELUARAN, "Pengeluaran untuk orang tua dll", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Gaji", TransactionType.PEMASUKAN, "Pemasukan dari gaji bulanan", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Uang saku", TransactionType.PEMASUKAN, "Pemasukan dari orang tua", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Transfer masuk", TransactionType.PEMASUKAN, "Pemasukan Transfer dari kakak dll", now_ts, now_ts),
                CategoryModel(str(uuid.uuid4()), "Bonus Gaji", TransactionType.PEMASUKAN, "Pemasukan dari bonus gaji bulanan", now_ts, now_ts),
            ]
            cursor.executemany(
                "INSERT INTO categories (id, name, type, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?);",
                [(c.id, c.name, c.type, c.description, c.created_at, c.updated_at) for c in initial_categories]
            )
            cursor.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('database_initialized', 'true');")
            cursor.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('base_balance', '0');")
            conn.commit()

        # 2. Seed Users if table is empty
        cursor.execute("SELECT COUNT(*) AS cnt FROM users;")
        user_count = cursor.fetchone()["cnt"]
        if user_count == 0:
            now_ts = _current_timestamp_str()
            admin_salt = secrets.token_hex(16)
            admin_hash = hashlib.pbkdf2_hmac("sha256", b"admin123", admin_salt.encode(), 100_000).hex()
            user_salt = secrets.token_hex(16)
            user_hash = hashlib.pbkdf2_hmac("sha256", b"user123", user_salt.encode(), 100_000).hex()

            cursor.execute(
                "INSERT INTO users (id, username, password_hash, salt, role, full_name, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
                (str(uuid.uuid4())[:8], "admin", admin_hash, admin_salt, UserRole.ADMIN, "Administrator Keuangan", now_ts, now_ts)
            )
            cursor.execute(
                "INSERT INTO users (id, username, password_hash, salt, role, full_name, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
                (str(uuid.uuid4())[:8], "user", user_hash, user_salt, UserRole.USER, "Operator Keuangan", now_ts, now_ts)
            )
            conn.commit()

        cursor.close()

    def seed_demo_dataset(self):
        """Seeds full demo dataset (2000 transactions, 6 targets, allocations) for presentations/benchmarks."""
        conn = self.get_connection()
        cursor = conn.cursor()
        now_ts = _current_timestamp_str()

        # 2. Seed Targets
        initial_targets = [
            TargetModel("t1", "Beli PC", 10_000_000, 5_000_000, "25/12/2025", "25 Des 2027", TargetPriority.SEDANG, "Rencananya beli untuk kebutuhan kuliah dan kerja nanti", now_ts, now_ts),
            TargetModel("t2", "Beli Lambo", 7_000_000_000, 1_000_000, "01/01/2026", "25 Des 2035", TargetPriority.TINGGI, "Mobil impian keluarga", now_ts, now_ts),
            TargetModel("t3", "Beli Emas", 15_000_000, 3_000_000, "10/02/2026", "25 Des 2027", TargetPriority.TINGGI, "Investasi masa depan", now_ts, now_ts),
            TargetModel("t4", "Liburan di Eropa", 25_000_000, 10_000_000, "01/03/2026", "12 Agt 2027", TargetPriority.RENDAH, "Liburan musim panas", now_ts, now_ts),
            TargetModel("t5", "Beli Ducati", 1_000_000_000, 50_000_000, "15/01/2026", "30 Apr 2028", TargetPriority.SEDANG, "Motor touring impian", now_ts, now_ts),
            TargetModel("t6", "Beli Penthouse", 15_000_000_000, 100_000_000, "01/01/2026", "01 Jan 2040", TargetPriority.TINGGI, "Tempat tinggal mewah masa depan", now_ts, now_ts),
        ]
        cursor.executemany(
            "INSERT INTO targets (id, name, target_amount, collected_amount, start_date, deadline_date, priority, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
            [(t.id, t.name, t.target_amount, t.collected_amount, t.start_date, t.deadline_date, t.priority, t.notes, t.created_at, t.updated_at) for t in initial_targets]
        )

        # 3. Seed Target Allocations
        initial_allocations = [
            TargetAllocationModel("ta1", "t1", "Beli PC", 3_000_000, "05/09/2026", "Target Beli PC", now_ts),
            TargetAllocationModel("ta2", "t2", "Beli Lambo", 500_000, "01/09/2026", "Target Beli Lambo", now_ts),
            TargetAllocationModel("ta3", "t3", "Beli Emas", 3_000_000, "28/08/2026", "Target Beli Emas", now_ts),
            TargetAllocationModel("ta4", "t4", "Liburan di Eropa", 10_000_000, "18/08/2026", "Target liburan di Eropa", now_ts),
            TargetAllocationModel("ta5", "t5", "Beli Ducati", 50_000_000, "26/07/2026", "Target Beli Ducati", now_ts),
            TargetAllocationModel("ta6", "t6", "Beli Penthouse", 100_000_000, "13/07/2026", "Target Beli Penthouse", now_ts),
            TargetAllocationModel("ta7", "t1", "Beli PC", 2_000_000, "01/07/2026", "Target Beli PC", now_ts),
            TargetAllocationModel("ta8", "t2", "Beli Lambo", 500_000, "14/06/2026", "Target Beli Lambo", now_ts),
        ]
        cursor.executemany(
            "INSERT INTO target_allocations (id, target_id, target_name, amount, date, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?);",
            [(a.id, a.target_id, a.target_name, a.amount, a.date, a.notes, a.created_at) for a in initial_allocations]
        )

        # 4. Seed Settings
        cursor.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('base_balance', '12000000');")

        # 5. Seed 2,000 Transactions (11 fixed + 1,989 generated)
        initial_11_txs = [
            TransactionModel("tx1", TransactionType.PEMASUKAN, "Gaji", 9_000_000, "01/08/2026", "Gaji bulan Agustus", created_at=now_ts, updated_at=now_ts),
            TransactionModel("tx2", TransactionType.PEMASUKAN, "Uang saku", 5_000_000, "04/08/2026", "Uang saku dari orang tua", created_at=now_ts, updated_at=now_ts),
            TransactionModel("tx3", TransactionType.PENGELUARAN, "Makan", 79_000, "06/08/2026", "Makan malam", created_at=now_ts, updated_at=now_ts),
            TransactionModel("tx4", TransactionType.TARGET, "Beli Lambo", 2_390_000, "14/08/2026", "GASS POLLL, ASSIAPP", created_at=now_ts, updated_at=now_ts),
            TransactionModel("tx5", TransactionType.PENGELUARAN, "Hiburan", 80_000, "26/08/2026", "Nonton bioskop", created_at=now_ts, updated_at=now_ts),
            TransactionModel("tx6", TransactionType.TARGET, "Beli PC", 300_000, "30/08/2026", "Beli PC impian", created_at=now_ts, updated_at=now_ts),
            TransactionModel("tx7", TransactionType.PEMASUKAN, "Gaji", 7_000_000, "01/09/2026", "Gaji bulan September", created_at=now_ts, updated_at=now_ts),
            TransactionModel("tx8", TransactionType.PENGELUARAN, "Belanja", 400_000, "02/09/2026", "Belanja bulanan", created_at=now_ts, updated_at=now_ts),
            TransactionModel("tx9", TransactionType.TARGET, "Liburan di Eropa", 2_000_000, "01/09/2026", "Tabungan liburan", created_at=now_ts, updated_at=now_ts),
            TransactionModel("tx10", TransactionType.PENGELUARAN, "Makan", 200_000, "09/09/2026", "Makan", created_at=now_ts, updated_at=now_ts),
            TransactionModel("tx11", TransactionType.PEMASUKAN, "Gaji", 5_000_000, "15/09/2026", "Gaji Bulanan", created_at=now_ts, updated_at=now_ts),
        ]

        all_txs: List[TransactionModel] = list(initial_11_txs)
        target_count = 2000
        rng = random.Random(2026)

        pengeluaran_catalog = [
            ("Makan", 20_000, 85_000, ["Makan siang di kantor", "Sarapan bubur ayam", "Makan malam penyet", "Kopi & snack sore", "Makan bersama di warung", "Makan malam soto mie"]),
            ("Transportasi", 15_000, 50_000, ["Bensin motor harian", "Ongkos ojek online", "Tarif parkir & tol", "Top up kartu transportasi", "Bensin mobil mingguan"]),
            ("Belanja", 60_000, 350_000, ["Belanja kebutuhan pokok", "Beli sabun & detergen", "Belanja sayur & buah di pasar", "Kebutuhan harian rumah tangga", "Belanja di supermarket"]),
            ("Hiburan", 40_000, 150_000, ["Tiket nonton bioskop", "Langganan streaming film", "Beli kopi di coffee shop", "Voucher game favorit", "Buku novel akhir pekan"]),
            ("Kesehatan", 30_000, 200_000, ["Beli vitamin & suplemen", "Obat flu di apotek", "Koyo & minyak angin", "Pemeriksaan kesehatan di klinik", "Pembersih luka & perban"]),
            ("Pendidikan", 80_000, 450_000, ["Beli buku kuliah", "Langganan platform belajar", "Alat tulis & fotokopi modul", "Kursus online bersertifikat"]),
            ("Liburan", 120_000, 500_000, ["Tiket rekreasi akhir pekan", "Jajan di tempat wisata", "Sewa perlengkapan liburan", "Tiket museum"]),
            ("Transfer", 100_000, 500_000, ["Transfer bantuan adik", "Transfer uang jajan keluarga", "Patungan acara kantor", "Iuran lingkungan bulanan"]),
        ]

        pemasukan_catalog = [
            ("Gaji", 5_000_000, 12_000_000, ["Gaji pokok bulanan", "Honor project freelance", "Pemasukan kerja sampingan", "Fee konsultasi visual"]),
            ("Bonus Gaji", 1_000_000, 4_000_000, ["Bonus performa bulanan", "Uang lembur proyek", "Insentif pencapaian target", "Bonus apresiasi tim"]),
            ("Uang saku", 500_000, 1_500_000, ["Uang saku dari orang tua", "Kiriman keluarga", "Bantuan operasional bulanan"]),
            ("Transfer masuk", 250_000, 1_200_000, ["Transfer pelunasan patungan", "Hasil penjualan preloved", "Uang ganti reimburse"]),
        ]

        target_catalog = [
            ("Beli PC", 200_000, 800_000, "Tabungan berkala untuk Beli PC"),
            ("Beli Lambo", 500_000, 1_500_000, "Alokasi target Beli Lambo"),
            ("Beli Emas", 300_000, 1_000_000, "Nabung beli emas batangan"),
            ("Liburan di Eropa", 250_000, 800_000, "Tabungan persiapan liburan di Eropa"),
            ("Beli Ducati", 400_000, 1_200_000, "Tabungan impian Beli Ducati"),
            ("Beli Penthouse", 500_000, 2_000_000, "Tabungan properti Penthouse masa depan"),
        ]

        months = ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]

        for idx in range(len(all_txs) + 1, target_count + 1):
            roll = rng.random()
            m = rng.choice(months)
            d = rng.randint(1, 28)
            date_str = f"{d:02d}/{m}/2026"

            if roll < 0.65:
                cat, min_a, max_a, notes_list = rng.choice(pengeluaran_catalog)
                amt = rng.randint(min_a // 1000, max_a // 1000) * 1000
                note = rng.choice(notes_list)
                all_txs.append(TransactionModel(f"tx{idx}", TransactionType.PENGELUARAN, cat, amt, date_str, note, created_at=now_ts, updated_at=now_ts))
            elif roll < 0.90:
                cat, min_a, max_a, notes_list = rng.choice(pemasukan_catalog)
                amt = rng.randint(min_a // 10000, max_a // 10000) * 10000
                note = rng.choice(notes_list)
                all_txs.append(TransactionModel(f"tx{idx}", TransactionType.PEMASUKAN, cat, amt, date_str, note, created_at=now_ts, updated_at=now_ts))
            else:
                cat, min_a, max_a, note = rng.choice(target_catalog)
                amt = rng.randint(min_a // 10000, max_a // 10000) * 10000
                all_txs.append(TransactionModel(f"tx{idx}", TransactionType.TARGET, cat, amt, date_str, note, created_at=now_ts, updated_at=now_ts))

        cursor.executemany(
            "INSERT INTO transactions (id, type, category, amount, date, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
            [(tx.id, tx.type, tx.category, tx.amount, tx.date, tx.notes, tx.created_at, tx.updated_at) for tx in all_txs]
        )

        cursor.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('database_initialized', 'true');")
        conn.commit()

        cursor.close()

    def reset_database(self, keep_categories: bool = True):
        """
        Resets and clears the SQLite database to a blank state for real user data entry.
        
        Args:
            keep_categories: If True, retains category templates so the user can
                             immediately start creating transactions from the form without
                             having to manually recreate standard categories first.
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM attachments;")
        cursor.execute("DELETE FROM transactions;")
        cursor.execute("DELETE FROM target_allocations;")
        cursor.execute("DELETE FROM targets;")
        if not keep_categories:
            cursor.execute("DELETE FROM categories;")
        cursor.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('database_initialized', 'true');")
        cursor.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('base_balance', '0');")
        cursor.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('encryption_enabled', ?);",
                       ("1" if self.encryption_enabled else "0",))
        conn.commit()
        cursor.close()

    # =========================================================================
    # CATEGORY CRUD OPERATIONS (Grid Component)
    # =========================================================================

    def get_transaction_count(self) -> int:
        """Returns total count of transactions in SQLite."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) AS cnt FROM transactions;")
        cnt = cursor.fetchone()["cnt"]
        cursor.close()
        return cnt

    def get_all_categories(self, cat_type: Optional[str] = None) -> List[CategoryModel]:
        """READ: Retrieves all categories with audit timestamps, ordered alphabetically."""
        conn = self.get_connection()
        cursor = conn.cursor()
        if cat_type:
            cursor.execute("SELECT id, name, type, description, created_at, updated_at FROM categories WHERE type = ? ORDER BY name ASC;", (cat_type,))
        else:
            cursor.execute("SELECT id, name, type, description, created_at, updated_at FROM categories ORDER BY name ASC;")
        rows = cursor.fetchall()
        cursor.close()
        return [
            CategoryModel(
                r["id"], r["name"], r["type"], self._decrypt(r["description"]),
                created_at=r["created_at"] or _current_timestamp_str(),
                updated_at=r["updated_at"] or _current_timestamp_str()
            )
            for r in rows
        ]

    def add_category(self, name: str, cat_type: str, description: str = "") -> CategoryModel:
        """CREATE: Inserts a new category with created_at and updated_at."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cat_id = str(uuid.uuid4())[:8]
        now_ts = _current_timestamp_str()
        cursor.execute(
            "INSERT INTO categories (id, name, type, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?);",
            (cat_id, name, cat_type, self._crypt(description), now_ts, now_ts)
        )
        conn.commit()
        cursor.close()
        return CategoryModel(cat_id, name, cat_type, description, created_at=now_ts, updated_at=now_ts)

    def update_category(self, cat_id: str, name: str, description: str = "") -> bool:
        """UPDATE: Updates category name and description, refreshing updated_at."""
        conn = self.get_connection()
        cursor = conn.cursor()
        now_ts = _current_timestamp_str()
        cursor.execute(
            "UPDATE categories SET name = ?, description = ?, updated_at = ? WHERE id = ?;",
            (name, self._crypt(description), now_ts, cat_id)
        )
        conn.commit()
        updated = cursor.rowcount > 0
        cursor.close()
        return updated

    def delete_category(self, cat_id: str) -> bool:
        """DELETE: Removes a category from SQLite."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM categories WHERE id = ?;", (cat_id,))
        conn.commit()
        deleted = cursor.rowcount > 0
        cursor.close()
        return deleted

    # =========================================================================
    # TARGET CRUD OPERATIONS (Grid & Form Dialog Component)
    # =========================================================================

    def get_all_targets(self) -> List[TargetModel]:
        """READ: Retrieves all targets ordered by creation timestamp."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, target_amount, collected_amount, start_date, deadline_date, priority, notes, created_at, updated_at FROM targets ORDER BY created_at ASC;")
        rows = cursor.fetchall()
        cursor.close()
        return [
            TargetModel(
                r["id"], r["name"], r["target_amount"], r["collected_amount"],
                r["start_date"] or "", r["deadline_date"] or "", r["priority"] or "Sedang", self._decrypt(r["notes"]),
                created_at=r["created_at"] or _current_timestamp_str(),
                updated_at=r["updated_at"] or _current_timestamp_str()
            )
            for r in rows
        ]

    def add_target(self, name: str, target_amount: int, deadline_date: str, start_date: str, priority: str, notes: str) -> TargetModel:
        """CREATE: Inserts a new financial target with audit timestamps."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) AS total FROM targets;")
        count = cursor.fetchone()["total"]
        t_id = f"t{count + 1}_{str(uuid.uuid4())[:4]}"
        now_ts = _current_timestamp_str()
        cursor.execute(
            "INSERT INTO targets (id, name, target_amount, collected_amount, start_date, deadline_date, priority, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
            (t_id, name, target_amount, 0, start_date, deadline_date, priority, self._crypt(notes), now_ts, now_ts)
        )
        conn.commit()
        cursor.close()
        return TargetModel(t_id, name, target_amount, 0, start_date, deadline_date, priority, notes, created_at=now_ts, updated_at=now_ts)

    def update_target(self, target_id: str, name: str, target_amount: int, deadline_date: str, start_date: str, priority: str, notes: str) -> bool:
        """UPDATE: Updates target details and refreshes updated_at."""
        conn = self.get_connection()
        cursor = conn.cursor()
        now_ts = _current_timestamp_str()
        cursor.execute(
            "UPDATE targets SET name = ?, target_amount = ?, deadline_date = ?, start_date = ?, priority = ?, notes = ?, updated_at = ? WHERE id = ?;",
            (name, target_amount, deadline_date, start_date, priority, self._crypt(notes), now_ts, target_id)
        )
        conn.commit()
        updated = cursor.rowcount > 0
        cursor.close()
        return updated

    def delete_target(self, target_id: str) -> bool:
        """DELETE: Removes a target and its allocations atomically."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM targets WHERE id = ?;", (target_id,))
        deleted = cursor.rowcount > 0
        cursor.execute("DELETE FROM target_allocations WHERE target_id = ?;", (target_id,))
        conn.commit()
        cursor.close()
        return deleted

    def deposit_to_target(self, target_id: str, amount: int, notes: str = "", date_str: str = "") -> bool:
        """
        Transactional deposit into target:
        1. Updates target collected_amount and updated_at
        2. Inserts allocation record with created_at
        3. Inserts transaction of type TARGET with created_at
        """
        success, _, _ = self.deposit_to_target_with_records(target_id, amount, notes, date_str)
        return success

    def deposit_to_target_with_records(
        self, target_id: str, amount: int, notes: str = "", date_str: str = ""
    ) -> Tuple[bool, Optional[TargetAllocationModel], Optional[TransactionModel]]:
        """Transactional deposit into target returning the created allocation and transaction."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name, collected_amount FROM targets WHERE id = ?;", (target_id,))
        row = cursor.fetchone()
        if not row:
            cursor.close()
            return False, None, None

        target_name = row["name"]
        new_collected = row["collected_amount"] + amount
        tx_date = date_str or datetime.now().strftime("%d/%m/%Y")
        now_ts = _current_timestamp_str()
        clean_notes = notes or f"Tabungan ke {target_name}"

        cursor.execute("UPDATE targets SET collected_amount = ?, updated_at = ? WHERE id = ?;", (new_collected, now_ts, target_id))

        # Insert Allocation
        alloc_id = str(uuid.uuid4())[:8]
        cursor.execute(
            "INSERT INTO target_allocations (id, target_id, target_name, amount, date, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?);",
            (alloc_id, target_id, target_name, amount, tx_date, clean_notes, now_ts)
        )
        new_alloc = TargetAllocationModel(alloc_id, target_id, target_name, amount, tx_date, clean_notes, created_at=now_ts)

        # Insert Transaction
        tx_id = f"tx_alloc_{str(uuid.uuid4())[:6]}"
        cursor.execute(
            "INSERT INTO transactions (id, type, category, amount, date, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
            (tx_id, TransactionType.TARGET, target_name, amount, tx_date, self._crypt(clean_notes), now_ts, now_ts)
        )
        new_tx = TransactionModel(tx_id, TransactionType.TARGET, target_name, amount, tx_date, clean_notes, created_at=now_ts, updated_at=now_ts)

        conn.commit()
        cursor.close()
        return True, new_alloc, new_tx

    def get_all_target_allocations(self) -> List[TargetAllocationModel]:
        """READ: Retrieves all target allocations sorted by newest created_at."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, target_id, target_name, amount, date, notes, created_at FROM target_allocations ORDER BY created_at DESC, rowid DESC;")
        rows = cursor.fetchall()
        cursor.close()
        return [
            TargetAllocationModel(
                r["id"], r["target_id"], r["target_name"], r["amount"], r["date"], r["notes"] or "",
                created_at=r["created_at"] or _current_timestamp_str()
            )
            for r in rows
        ]

    # =========================================================================
    # TRANSACTION CRUD OPERATIONS (Table & Form Input Component)
    # =========================================================================

    def get_all_transactions(self) -> List[TransactionModel]:
        """READ: Retrieves all transactions ordered chronologically (newest first)."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, type, category, amount, date, notes, created_at, updated_at
            FROM transactions
            ORDER BY rowid DESC;
        """)
        rows = cursor.fetchall()
        cursor.close()
        return [
            TransactionModel(
                r["id"], r["type"], r["category"], r["amount"], r["date"], self._decrypt(r["notes"]),
                created_at=r["created_at"] or _current_timestamp_str(),
                updated_at=r["updated_at"] or _current_timestamp_str()
            )
            for r in rows
        ]

    def get_recent_transactions(self, limit: int = 6) -> List[TransactionModel]:
        """READ: Retrieves the most recent N transactions without loading the full table."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, type, category, amount, date, notes, created_at, updated_at
            FROM transactions
            ORDER BY rowid DESC
            LIMIT ?;
        """, (max(1, int(limit)),))
        rows = cursor.fetchall()
        cursor.close()
        return [
            TransactionModel(
                r["id"], r["type"], r["category"], r["amount"], r["date"], self._decrypt(r["notes"]),
                created_at=r["created_at"] or _current_timestamp_str(),
                updated_at=r["updated_at"] or _current_timestamp_str()
            )
            for r in rows
        ]

    def get_transactions_by_date_pattern(self, pattern: str) -> List[TransactionModel]:
        """READ: Retrieves transactions matching a SQL LIKE date pattern (e.g. '%/10/2026')."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, type, category, amount, date, notes, created_at, updated_at
            FROM transactions
            WHERE date LIKE ?
            ORDER BY rowid DESC;
        """, (pattern,))
        rows = cursor.fetchall()
        cursor.close()
        return [
            TransactionModel(
                r["id"], r["type"], r["category"], r["amount"], r["date"], self._decrypt(r["notes"]),
                created_at=r["created_at"] or _current_timestamp_str(),
                updated_at=r["updated_at"] or _current_timestamp_str()
            )
            for r in rows
        ]

    def add_transaction(self, tx_type: str, category: str, amount: int, tx_date: str, notes: str) -> TransactionModel:
        """CREATE: Inserts a new transaction into SQLite with created_at and updated_at."""
        conn = self.get_connection()
        cursor = conn.cursor()
        tx_id = str(uuid.uuid4())[:8]
        now_ts = _current_timestamp_str()
        cursor.execute(
            "INSERT INTO transactions (id, type, category, amount, date, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
            (tx_id, tx_type, category, amount, tx_date, self._crypt(notes), now_ts, now_ts)
        )
        conn.commit()
        cursor.close()
        return TransactionModel(tx_id, tx_type, category, amount, tx_date, notes, created_at=now_ts, updated_at=now_ts)

    def delete_transaction(self, tx_id: str) -> bool:
        """DELETE: Removes a transaction from SQLite."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM transactions WHERE id = ?;", (tx_id,))
        conn.commit()
        deleted = cursor.rowcount > 0
        cursor.close()
        return deleted

    def bulk_replace_transactions(self, transactions: List[TransactionModel]):
        """Replaces all transactions with audit timestamps."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM transactions;")
        now_ts = _current_timestamp_str()
        cursor.executemany(
            "INSERT INTO transactions (id, type, category, amount, date, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
            [
                (
                    tx.id, tx.type, tx.category, tx.amount, tx.date, self._crypt(tx.notes),
                    getattr(tx, "created_at", now_ts), getattr(tx, "updated_at", now_ts)
                )
                for tx in transactions
            ]
        )
        conn.commit()
        cursor.close()

    # =========================================================================
    # AGGREGATION & METRICS QUERIES
    # =========================================================================

    def get_total_pemasukan(self) -> int:
        """SQL SUM aggregation for Income."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COALESCE(SUM(amount), 0) AS total FROM transactions WHERE type = ?;", (TransactionType.PEMASUKAN,))
        total = cursor.fetchone()["total"]
        cursor.close()
        return int(total)

    def get_total_pengeluaran(self) -> int:
        """SQL SUM aggregation for Expense."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COALESCE(SUM(amount), 0) AS total FROM transactions WHERE type = ?;", (TransactionType.PENGELUARAN,))
        total = cursor.fetchone()["total"]
        cursor.close()
        return int(total)

    def get_total_target_terkumpul(self) -> int:
        # Progress is derived from allocations ("by code"), not the fragile
        # targets.collected_amount column.
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COALESCE(SUM(amount), 0) AS total FROM target_allocations;")
        total = cursor.fetchone()["total"]
        cursor.close()
        return int(total)

    def get_total_target_goal(self) -> int:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COALESCE(SUM(target_amount), 0) AS total FROM targets;")
        total = cursor.fetchone()["total"]
        cursor.close()
        return int(total)

    def get_current_balance(self, base_balance: Optional[int] = None) -> int:
        """Calculates current financial balance via SQL aggregations."""
        if base_balance is None:
            try:
                base_balance = int(self.get_setting("base_balance", "0"))
            except (ValueError, TypeError):
                base_balance = 0
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                COALESCE(SUM(CASE WHEN type = 'Pemasukan' THEN amount ELSE 0 END), 0) AS inc,
                COALESCE(SUM(CASE WHEN type = 'Pengeluaran' THEN amount ELSE 0 END), 0) AS exp,
                COALESCE(SUM(CASE WHEN type = 'Target' THEN amount ELSE 0 END), 0) AS tgt
            FROM transactions;
        """)
        row = cursor.fetchone()
        cursor.close()
        inc = int(row["inc"])
        exp = int(row["exp"])
        tgt = int(row["tgt"])
        return base_balance + inc - exp - tgt

    # =========================================================================
    # ATTACHMENT CRUD (local file storage)
    # =========================================================================

    def add_attachment(
        self,
        transaction_id: str,
        stored_name: str,
        original_name: str,
        mime_type: str = "application/octet-stream",
        size_bytes: int = 0,
        sha256: str = "",
    ) -> AttachmentModel:
        conn = self.get_connection()
        cursor = conn.cursor()
        attachment_id = str(uuid.uuid4())[:8]
        now_ts = _current_timestamp_str()
        cursor.execute(
            """
            INSERT INTO attachments
                (id, transaction_id, stored_name, original_name_enc, mime_type, size_bytes, sha256, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                attachment_id, transaction_id, stored_name, self._crypt(original_name),
                mime_type, int(size_bytes), sha256, now_ts,
            ),
        )
        conn.commit()
        cursor.close()
        return AttachmentModel(
            attachment_id, transaction_id, stored_name, original_name,
            mime_type, int(size_bytes), sha256, now_ts,
        )

    def get_attachment(self, attachment_id: str) -> Optional[AttachmentModel]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, transaction_id, stored_name, original_name_enc, mime_type, size_bytes, sha256, created_at "
            "FROM attachments WHERE id = ?;",
            (attachment_id,),
        )
        row = cursor.fetchone()
        cursor.close()
        if not row:
            return None
        return AttachmentModel(
            row["id"], row["transaction_id"], row["stored_name"], self._decrypt(row["original_name_enc"]),
            row["mime_type"] or "application/octet-stream", int(row["size_bytes"] or 0),
            row["sha256"] or "", row["created_at"] or _current_timestamp_str(),
        )

    def get_attachment_for_transaction(self, transaction_id: str) -> Optional[AttachmentModel]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, transaction_id, stored_name, original_name_enc, mime_type, size_bytes, sha256, created_at "
            "FROM attachments WHERE transaction_id = ? ORDER BY created_at DESC LIMIT 1;",
            (transaction_id,),
        )
        row = cursor.fetchone()
        cursor.close()
        if not row:
            return None
        return AttachmentModel(
            row["id"], row["transaction_id"], row["stored_name"], self._decrypt(row["original_name_enc"]),
            row["mime_type"] or "application/octet-stream", int(row["size_bytes"] or 0),
            row["sha256"] or "", row["created_at"] or _current_timestamp_str(),
        )

    def get_attachments_map(self) -> Dict[str, AttachmentModel]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, transaction_id, stored_name, original_name_enc, mime_type, size_bytes, sha256, created_at "
            "FROM attachments ORDER BY created_at ASC;"
        )
        rows = cursor.fetchall()
        cursor.close()
        result: Dict[str, AttachmentModel] = {}
        for row in rows:
            result[row["transaction_id"]] = AttachmentModel(
                row["id"], row["transaction_id"], row["stored_name"], self._decrypt(row["original_name_enc"]),
                row["mime_type"] or "application/octet-stream", int(row["size_bytes"] or 0),
                row["sha256"] or "", row["created_at"] or _current_timestamp_str(),
            )
        return result

    def get_all_attachments(self) -> List[AttachmentModel]:
        return list(self.get_attachments_map().values())

    def delete_attachment(self, attachment_id: str) -> bool:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM attachments WHERE id = ?;", (attachment_id,))
        deleted = cursor.rowcount > 0
        conn.commit()
        cursor.close()
        return deleted

    def delete_attachments_for_transaction(self, transaction_id: str) -> List[AttachmentModel]:
        attachments = []
        existing = self.get_attachment_for_transaction(transaction_id)
        if existing:
            attachments.append(existing)
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM attachments WHERE transaction_id = ?;", (transaction_id,))
        conn.commit()
        cursor.close()
        return attachments

    def delete_all_attachments(self) -> List[AttachmentModel]:
        attachments = self.get_all_attachments()
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM attachments;")
        conn.commit()
        cursor.close()
        return attachments

    # =========================================================================
    # SETTINGS & DIAGNOSTICS
    # =========================================================================

    def get_setting(self, key: str, default: str = "") -> str:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM app_settings WHERE key = ?;", (key,))
        row = cursor.fetchone()
        cursor.close()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?);", (key, value))
        conn.commit()
        cursor.close()

    def close_connection(self):
        """Closes current thread's connection and checkpoints WAL."""
        if hasattr(self._thread_local, "conn") and self._thread_local.conn is not None:
            try:
                self._thread_local.conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
                self._thread_local.conn.close()
            except sqlite3.Error as exc:
                logger.warning(f"Failed to checkpoint/close SQLite connection: {exc}")
            self._thread_local.conn = None

    def get_db_stats(self) -> Dict[str, Any]:
        """Provides statistical telemetry of the SQLite database for presentation."""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) AS total FROM transactions;")
        tx_count = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM categories;")
        cat_count = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM targets;")
        tgt_count = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM target_allocations;")
        alloc_count = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM attachments;")
        attachment_count = cursor.fetchone()["total"]

        cursor.execute("PRAGMA journal_mode;")
        journal_mode = cursor.fetchone()[0]

        cursor.close()

        file_size_kb = 0.0
        if self.db_path != ":memory:" and os.path.exists(self.db_path):
            file_size_kb = os.path.getsize(self.db_path) / 1024.0

        return {
            "db_path": self.db_path,
            "journal_mode": journal_mode,
            "file_size_kb": file_size_kb,
            "transaction_count": tx_count,
            "category_count": cat_count,
            "target_count": tgt_count,
            "allocation_count": alloc_count,
            "attachment_count": attachment_count,
            "data_version": self.get_data_version(),
            "status": "Connected & Persistent"
        }


    # =========================================================================
    # USER & AUTH OPERATIONS (RBAC & Authentication)
    # =========================================================================

    @staticmethod
    def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
        """Hashes password using PBKDF2-HMAC-SHA256 with 100,000 iterations."""
        if not salt:
            salt = secrets.token_hex(16)
        pwd_hash = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
        return pwd_hash, salt

    @staticmethod
    def verify_password(password: str, password_hash: str, salt: str) -> bool:
        """Verifies candidate password against stored hash and salt using constant-time comparison."""
        calc_hash = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
        return secrets.compare_digest(calc_hash, password_hash)

    def create_user(self, username: str, password: str, role: str = UserRole.USER, full_name: str = "") -> UserModel:
        """Creates a new user with hashed password."""
        conn = self.get_connection()
        cursor = conn.cursor()
        user_id = str(uuid.uuid4())[:8]
        pwd_hash, salt = self.hash_password(password)
        now_ts = _current_timestamp_str()
        cursor.execute(
            "INSERT INTO users (id, username, password_hash, salt, role, full_name, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
            (user_id, username.strip().lower(), pwd_hash, salt, role, full_name.strip() or username, now_ts, now_ts)
        )
        conn.commit()
        cursor.close()
        return UserModel(user_id, username.strip().lower(), pwd_hash, salt, role, full_name.strip() or username, now_ts, now_ts)

    def authenticate_user(self, username: str, password: str) -> Optional[UserModel]:
        """Authenticates username and password. Returns UserModel if valid, else None."""
        user = self.get_user_by_username(username)
        if not user:
            return None
        if self.verify_password(password, user.password_hash, user.salt):
            return user
        return None

    def get_user_by_username(self, username: str) -> Optional[UserModel]:
        """Retrieves user by username (case-insensitive)."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, username, password_hash, salt, role, full_name, created_at, updated_at "
            "FROM users WHERE LOWER(username) = LOWER(?);",
            (username.strip(),)
        )
        row = cursor.fetchone()
        cursor.close()
        if not row:
            return None
        return UserModel(
            id=row["id"],
            username=row["username"],
            password_hash=row["password_hash"],
            salt=row["salt"],
            role=row["role"],
            full_name=row["full_name"],
            created_at=row["created_at"] or _current_timestamp_str(),
            updated_at=row["updated_at"] or _current_timestamp_str(),
        )

    def get_all_users(self) -> List[UserModel]:
        """Lists all registered users."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, password_hash, salt, role, full_name, created_at, updated_at FROM users ORDER BY username ASC;")
        rows = cursor.fetchall()
        cursor.close()
        return [
            UserModel(
                id=r["id"],
                username=r["username"],
                password_hash=r["password_hash"],
                salt=r["salt"],
                role=r["role"],
                full_name=r["full_name"],
                created_at=r["created_at"] or _current_timestamp_str(),
                updated_at=r["updated_at"] or _current_timestamp_str(),
            )
            for r in rows
        ]


def get_db() -> DatabaseManager:
    """Convenience getter for the singleton database manager."""
    return DatabaseManager.instance()
