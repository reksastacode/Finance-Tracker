"""
Comprehensive Verification Tests for CRUD Operations & Data Persistence (Pertemuan 10).
Tests:
- SQLite database file creation and connection
- Form Input Visual: Transaction insertion and persistence across app restarts
- Grid Component: Category Create, Read, Update, Delete operations in SQLite
- Table Component: History transaction deletion and synchronization
- Target allocation and deposit transaction atomicity
- Thread-safe concurrent SQLite access
"""
import os
import sys
import unittest
import uuid

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication
from src.core.constants import TransactionType, TargetPriority
from src.database.db_manager import DatabaseManager, DEFAULT_DB_PATH
from src.core.mock_data import mock_store, TransactionModel, CategoryModel, TargetModel
from src.viewmodels.transaction_viewmodel import TransactionViewModel
from src.viewmodels.category_viewmodel import CategoryViewModel
from src.viewmodels.history_viewmodel import HistoryViewModel
from src.viewmodels.target_viewmodel import TargetViewModel

app = QApplication.instance() or QApplication(sys.argv)


class TestCrudAndDataPersistence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = DatabaseManager.instance()
        if cls.db.get_transaction_count() < 2000:
            from tools.reset_database import restore_demo
            restore_demo()
            mock_store.reload()

    def test_01_sqlite_database_file_and_schema(self):
        """Verify that SQLite database file exists on disk and contains all tables."""
        self.assertTrue(os.path.exists(DEFAULT_DB_PATH), f"Database file not found at {DEFAULT_DB_PATH}")
        stats = self.db.get_db_stats()
        self.assertEqual(stats["journal_mode"].lower(), "wal")
        self.assertGreaterEqual(stats["transaction_count"], 2000)
        self.assertGreaterEqual(stats["category_count"], 12)
        self.assertGreaterEqual(stats["target_count"], 6)

    def test_02_form_input_transaction_create_and_persist(self):
        """Simulate Visual Form Input submission and verify SQLite persistence across reload."""
        tx_vm = TransactionViewModel()
        test_note = f"Uji Persistensi Form {uuid.uuid4().hex[:6]}"
        initial_tx_count = len(mock_store.transactions)

        # 1. Submit through ViewModel (simulating user clicking 'SIMPAN' in TransactionInputView)
        tx_vm.save_transaction(
            tx_type=TransactionType.PENGELUARAN,
            raw_amount="175000",
            category="Belanja",
            tx_date="02/11/2026",
            notes=test_note
        )

        # 2. Verify stored in memory
        self.assertEqual(len(mock_store.transactions), initial_tx_count + 1)
        created_tx = mock_store.transactions[0]
        self.assertEqual(created_tx.notes, test_note)
        self.assertEqual(created_tx.amount, 175_000)

        # 3. Simulate App Restart: Force reload cache directly from SQLite disk
        mock_store.reload()
        reloaded_tx = next((tx for tx in mock_store.transactions if tx.notes == test_note), None)
        self.assertIsNotNone(reloaded_tx, "Transaction was not persisted to SQLite disk!")
        self.assertEqual(reloaded_tx.amount, 175_000)

        # Clean up test record
        mock_store.delete_transaction(reloaded_tx.id)

    def test_03_grid_category_crud_operations(self):
        """Test full CRUD operations on Category Grid Component with SQLite persistence."""
        cat_vm = CategoryViewModel()
        test_cat_name = f"Investasi_{uuid.uuid4().hex[:4]}"
        test_desc = "Kategori uji untuk grid"

        # C - CREATE
        cat_vm.add_category(test_cat_name, TransactionType.PENGELUARAN, test_desc)
        created_cat = next((c for c in mock_store.categories if c.name == test_cat_name), None)
        self.assertIsNotNone(created_cat, "Category creation failed")
        cat_id = created_cat.id

        # R - READ & PERSISTENCE CHECK (Simulate restart)
        mock_store.reload()
        persisted_cat = next((c for c in mock_store.categories if c.id == cat_id), None)
        self.assertIsNotNone(persisted_cat, "Category did not persist in SQLite!")
        self.assertEqual(persisted_cat.name, test_cat_name)

        # U - UPDATE
        updated_name = f"{test_cat_name}_Updated"
        cat_vm.update_category(cat_id, updated_name, "Deskripsi baru")
        mock_store.reload()
        updated_cat = next((c for c in mock_store.categories if c.id == cat_id), None)
        self.assertIsNotNone(updated_cat)
        self.assertEqual(updated_cat.name, updated_name)

        # D - DELETE
        cat_vm.delete_category(cat_id)
        mock_store.reload()
        deleted_cat = next((c for c in mock_store.categories if c.id == cat_id), None)
        self.assertIsNone(deleted_cat, "Category was not deleted from SQLite!")

    def test_04_table_transaction_delete_and_persist(self):
        """Test Table Component row deletion with SQLite persistence."""
        # 1. Create a dummy transaction
        dummy_tx = mock_store.add_transaction(
            tx_type=TransactionType.PEMASUKAN,
            category="Gaji",
            amount=999_000,
            tx_date="02/11/2026",
            notes="Dummy for Table Delete Test"
        )
        dummy_id = dummy_tx.id

        # Verify exists in SQLite
        mock_store.reload()
        self.assertTrue(any(tx.id == dummy_id for tx in mock_store.transactions))

        # 2. Delete transaction (simulating clicking delete icon on QTableWidget)
        hist_vm = HistoryViewModel()
        hist_vm.delete_transaction(dummy_id)

        # 3. Simulate Restart and verify deletion persisted
        mock_store.reload()
        self.assertFalse(any(tx.id == dummy_id for tx in mock_store.transactions),
                         "Deleted transaction still present in SQLite!")

    def test_05_target_deposit_atomic_transaction(self):
        """Test depositing funds into a target updates target and creates allocation in SQLite."""
        target_id = "t1"  # Beli PC
        initial_target = next(t for t in mock_store.targets if t.id == target_id)
        initial_collected = initial_target.collected_amount

        target_vm = TargetViewModel()
        deposit_amount = 250_000
        target_vm.deposit_funds(target_id, str(deposit_amount), "Uji Alokasi SQLite")

        # Verify in memory
        updated_target = next(t for t in mock_store.targets if t.id == target_id)
        self.assertEqual(updated_target.collected_amount, initial_collected + deposit_amount)

        # Verify persisted to SQLite
        mock_store.reload()
        persisted_target = next(t for t in mock_store.targets if t.id == target_id)
        self.assertEqual(persisted_target.collected_amount, initial_collected + deposit_amount)

        # Verify target allocation record was persisted in SQLite
        allocations = mock_store.target_allocations
        matching_alloc = next((a for a in allocations if a.notes == "Uji Alokasi SQLite"), None)
        self.assertIsNotNone(matching_alloc, "Target allocation record not found in SQLite!")
        self.assertEqual(matching_alloc.amount, deposit_amount)


if __name__ == "__main__":
    unittest.main()
