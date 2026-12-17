"""
Unit and Integration Tests for Concurrency & Multi-Threading Architecture.
Verifies Background Workers (QThread), progress emissions, result delivery via signals,
and thread safety without blocking the Qt Main Thread.
"""
import os
import sys
import tempfile
import unittest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication
from src.core.mock_data import mock_store, TransactionModel, TransactionType
from src.core.workers import (
    FilterTransactionsWorker,
    BulkDataGeneratorWorker,
    ExportReportWorker
)
from src.viewmodels.history_viewmodel import HistoryViewModel

app = QApplication.instance() or QApplication(sys.argv)


class TestConcurrencyAndWorkers(unittest.TestCase):
    def setUp(self):
        self.vm = HistoryViewModel()

    def test_01_filter_transactions_worker(self):
        """Test FilterTransactionsWorker running in QThread and delivering results."""
        results = []
        progress_steps = []

        # Create sample dataset
        sample_txs = [
            TransactionModel(id=f"t_{i}", type=TransactionType.PEMASUKAN if i % 2 == 0 else TransactionType.PENGELUARAN,
                             category="Gaji", amount=100000 + i * 5000, date="18/10/2026", notes="Test")
            for i in range(100)
        ]

        worker = FilterTransactionsWorker(
            transactions_snapshot=sample_txs,
            filter_type="Semua",
            filter_category="Semua",
            start_date="",
            end_date="",
            page_size=20,
            current_page=1,
            simulate_workload=False
        )

        worker.progress.connect(lambda pct, msg: progress_steps.append((pct, msg)))
        worker.result_ready.connect(results.append)

        worker.start()
        worker.wait()
        app.processEvents()

        # Verify results
        self.assertTrue(len(results) == 1)
        payload = results[0]
        self.assertEqual(payload["total_count"], 100)
        self.assertEqual(len(payload["page_items"]), 20)
        self.assertIn("total_pemasukan", payload["summary"])
        self.assertTrue(len(progress_steps) > 0)
        self.assertEqual(progress_steps[-1][0], 100)

    def test_02_bulk_data_generator_worker(self):
        """Test BulkDataGeneratorWorker generates mock records in background."""
        finished_results = []
        progress_steps = []

        worker = BulkDataGeneratorWorker(count=300)
        worker.progress.connect(lambda p, m: progress_steps.append(p))
        worker.finished.connect(finished_results.append)

        worker.start()
        worker.wait()
        app.processEvents()

        self.assertEqual(len(finished_results), 1)
        generated_list = finished_results[0]
        self.assertEqual(len(generated_list), 300)
        self.assertIsInstance(generated_list[0], TransactionModel)
        self.assertTrue(len(progress_steps) > 0)

    def test_03_export_report_worker(self):
        """Test ExportReportWorker writes CSV file in background."""
        finished_paths = []

        sample_items = [
            {"id": "1", "date": "18/10/2026", "type": "Pemasukan", "category": "Gaji",
             "notes": "Bulanan", "nominal_formatted": "Rp 5.000.000", "saldo_setelah": "Rp 15.000.000"},
            {"id": "2", "date": "18/10/2026", "type": "Pengeluaran", "category": "Makan",
             "notes": "Siang", "nominal_formatted": "-Rp 50.000", "saldo_setelah": "Rp 14.950.000"},
        ]

        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            worker = ExportReportWorker(file_path=tmp_path, items=sample_items)
            worker.finished.connect(finished_paths.append)

            worker.start()
            worker.wait()
            app.processEvents()

            self.assertEqual(len(finished_paths), 1)
            self.assertEqual(finished_paths[0], tmp_path)
            self.assertTrue(os.path.exists(tmp_path))
            with open(tmp_path, "r", encoding="utf-8") as f:
                content = f.read()
                self.assertIn("Gaji", content)
                self.assertIn("Makan", content)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_04_viewmodel_async_filtering_flow(self):
        """Test HistoryViewModel async filtering triggers busy state and updates data."""
        busy_states = []
        summary_updates = []

        self.vm.busy_state_changed.connect(busy_states.append)
        self.vm.history_summary_updated.connect(summary_updates.append)

        # Trigger async filter explicitly
        self.vm._filter_and_emit_data_async()
        if self.vm._filter_worker:
            self.vm._filter_worker.wait()
        app.processEvents()

        self.assertIn(True, busy_states)
        self.assertIn(False, busy_states)
        self.assertTrue(len(summary_updates) > 0)


if __name__ == "__main__":
    unittest.main()
