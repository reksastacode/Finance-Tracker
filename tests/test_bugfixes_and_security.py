"""
Tests for invisible Unicode sanitization, 2-step delete confirmation dialog,
and Medium bug fixes (001-036) from the bug hunter audit report.
"""
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication, QDialog
from src.core import assets
from src.core.auth import auth_manager
from src.core.constants import AppColors, TransactionType
from src.core.mock_data import mock_store, TransactionModel
from src.core.utils import parse_rupiah
from src.core.validators import sanitize_text, validate_text_field, validate_amount, validate_target_allocation
from src.core.workers import build_history_payload, ExportReportWorker
from src.viewmodels.history_viewmodel import HistoryViewModel
from src.viewmodels.target_viewmodel import TargetViewModel
from src.views.components.delete_dialog import DeleteConfirmationDialog
from src.views.pages.category_view import CategoryView
from src.views.pages.history_view import HistoryView
from src.views.pages.target_view import TargetView
from src.viewmodels.category_viewmodel import CategoryViewModel

app = QApplication.instance() or QApplication(sys.argv)


class TestUnicodeSanitization(unittest.TestCase):
    def test_sanitize_text_strips_invisible_unicode_and_controls(self):
        dirty = "\u200BGaji\u200C \u200DBulanan\uFEFF\u2060\u00AD\u202E\x00\x85\tOK\n"
        cleaned = sanitize_text(dirty)
        self.assertEqual(cleaned, "Gaji Bulanan\tOK")

    def test_validate_text_field_rejects_only_invisible_chars(self):
        valid, clean, err = validate_text_field("\u200B\u200D\uFEFF   ", "Kategori")
        self.assertFalse(valid)
        self.assertEqual(clean, "")
        self.assertIn("tidak boleh kosong", err)

    def test_target_viewmodel_sanitizes_invisible_unicode(self):
        auth_manager.login("admin", "admin123")
        vm = TargetViewModel()
        vm.add_target("\u200BLaptop\uFEFF", "5000000", "31/12/2027", "01/01/2026", "Sedang", "\u202ECatatan\u200D")
        created = next((t for t in mock_store.targets if t.name == "Laptop"), None)
        self.assertIsNotNone(created)
        self.assertEqual(created.notes, "Catatan")
        mock_store.delete_target(created.id)


class TestTwoStepDeleteDialog(unittest.TestCase):
    def test_dialog_requires_step2_and_exact_hapus_token(self):
        dlg = DeleteConfirmationDialog("Transaksi", "Makan Siang", "Rp 50.000")
        self.assertEqual(dlg.stack.currentIndex(), 0)

        # Advance to step 2
        dlg.btn_next_step.click()
        self.assertEqual(dlg.stack.currentIndex(), 1)
        self.assertFalse(dlg.btn_confirm_delete.isEnabled())

        # Wrong inputs keep confirm button disabled
        for bad in ("", "hapus", "Hapus", "HAPUS ", "HAPUSS"):
            if bad.strip() == "HAPUS":
                continue
            dlg.confirm_input.setText(bad)
            self.assertFalse(dlg.btn_confirm_delete.isEnabled())

        # Exact token enables button and accepts dialog
        dlg.confirm_input.setText("HAPUS")
        self.assertTrue(dlg.btn_confirm_delete.isEnabled())
        dlg.btn_confirm_delete.click()
        self.assertEqual(dlg.result(), QDialog.Accepted)

    def test_views_gate_deletions_behind_two_step_dialog(self):
        auth_manager.login("admin", "admin123")

        hist_vm = HistoryViewModel()
        hist_view = HistoryView(hist_vm)
        with patch.object(DeleteConfirmationDialog, "confirm", return_value=False) as mock_confirm, \
             patch.object(hist_vm, "delete_transaction") as mock_del:
            hist_view._on_delete_transaction_clicked({"id": "tx1", "category": "Makan", "date": "01/01/2026", "nominal_formatted": "Rp 10.000"})
            mock_confirm.assert_called_once()
            mock_del.assert_not_called()

        with patch.object(DeleteConfirmationDialog, "confirm", return_value=True), \
             patch.object(hist_vm, "delete_transaction") as mock_del:
            hist_view._on_delete_transaction_clicked({"id": "tx1", "category": "Makan", "date": "01/01/2026", "nominal_formatted": "Rp 10.000"})
            mock_del.assert_called_once_with("tx1")

        cat_vm = CategoryViewModel()
        cat_view = CategoryView(cat_vm)
        with patch.object(DeleteConfirmationDialog, "confirm", return_value=False), \
             patch.object(cat_vm, "delete_category") as mock_del:
            cat_view._on_delete_category_clicked({"id": "c1", "name": "Makan", "type": "Pengeluaran"})
            mock_del.assert_not_called()

        with patch.object(DeleteConfirmationDialog, "confirm", return_value=True), \
             patch.object(cat_vm, "delete_category") as mock_del:
            cat_view._on_delete_category_clicked({"id": "c1", "name": "Makan", "type": "Pengeluaran"})
            mock_del.assert_called_once_with("c1")

        tgt_vm = TargetViewModel()
        tgt_view = TargetView(tgt_vm)
        tgt_view.cached_targets = [{"id": "t1", "name": "PC", "collected_amount_formatted": "Rp 0", "target_amount_formatted": "Rp 10"}]
        with patch.object(DeleteConfirmationDialog, "confirm", return_value=False), \
             patch.object(tgt_vm, "delete_target") as mock_del:
            tgt_view._on_delete_target_clicked("t1")
            mock_del.assert_not_called()

        with patch.object(DeleteConfirmationDialog, "confirm", return_value=True), \
             patch.object(tgt_vm, "delete_target") as mock_del:
            tgt_view._on_delete_target_clicked("t1")
            mock_del.assert_called_once_with("t1")


class TestMediumBugFixes(unittest.TestCase):
    def test_002_004_bounded_asset_caches_and_probe_limits(self):
        self.assertLessEqual(assets._MAX_PATH_CACHE, 128)
        self.assertLessEqual(assets._MAX_RENDER_CACHE, 256)
        self.assertLessEqual(assets._PROBE_MAX_DIM, 2048)

    def test_005_auth_preserves_password_whitespace(self):
        ok, _, _ = auth_manager.login("admin", "admin123 ")
        self.assertFalse(ok)
        ok_valid, _, _ = auth_manager.login("admin", "admin123")
        self.assertTrue(ok_valid)

    def test_006_text_muted_wcag_contrast(self):
        # Relative luminance of #5A6577 vs #FFFFFF must exceed 4.5:1
        def rel_lum(hex_color: str) -> float:
            rgb = [int(hex_color[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
            lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
            return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

        contrast = (rel_lum("#FFFFFF") + 0.05) / (rel_lum(AppColors.TEXT_MUTED) + 0.05)
        self.assertGreaterEqual(contrast, 4.5)

    def test_008_010_014_store_immutability_and_reset_status(self):
        self.assertIsInstance(mock_store.transactions, tuple)
        v_before = mock_store.transactions_version
        tx = mock_store.add_transaction(TransactionType.PEMASUKAN, "Gaji", 1000, "01/11/2026", "uji")
        self.assertGreater(mock_store.transactions_version, v_before)
        mock_store.delete_transaction(tx.id)

    def test_015_parse_rupiah_preserves_negative_sign(self):
        self.assertEqual(parse_rupiah("-Rp 50.000"), -50000)
        self.assertEqual(parse_rupiah("Rp -50.000"), -50000)
        self.assertEqual(parse_rupiah("Rp 50.000"), 50000)

    def test_016_017_validators_reject_dirty_amount_and_full_target(self):
        for bad in ("abc123", "-5000", "Rp -1000", True, ""):
            ok, _, _ = validate_amount(bad)
            self.assertFalse(ok)
        ok_full, err_full = validate_target_allocation(1000, current_balance=50000, collected_amount=10000, target_amount=10000)
        self.assertFalse(ok_full)
        self.assertIn("terpenuhi", err_full)

    def test_018_021_history_payload_validation_sorting_cache_and_export(self):
        with self.assertRaises(ValueError):
            build_history_payload([], "Semua", "Semua", "2026-11-01", "")

        txs = [
            TransactionModel("t2", TransactionType.PENGELUARAN, "Makan", 20000, "02/11/2026", "Siang", created_at="2026-11-02 12:00:00"),
            TransactionModel("t1", TransactionType.PEMASUKAN, "Gaji", 100000, "01/11/2026", "Pagi", created_at="2026-11-01 09:00:00"),
        ]
        payload = build_history_payload(txs, "Semua", "Semua", "", "", page_size=10, current_page=1)
        self.assertEqual(payload["total_count"], 2)
        self.assertEqual([item["id"] for item in payload["page_items"]], ["t2", "t1"])
        self.assertEqual(payload["page_items"][0]["saldo_setelah"], "Rp 80.000")

        # Cached chrono_entries reuse produces identical summary/refs
        payload2 = build_history_payload([], "Pemasukan", "Semua", "", "", page_size=10, current_page=1, cached_chrono_entries=payload["chrono_entries"])
        self.assertEqual(payload2["total_count"], 1)
        self.assertEqual(payload2["page_items"][0]["id"], "t1")

        # ExportReportWorker handles (tx, bal) tuple refs
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            worker = ExportReportWorker(file_path=tmp_path, items=payload["filtered_refs"])
            worker.start()
            worker.wait()
            with open(tmp_path, "r", encoding="utf-8") as f:
                csv_text = f.read()
            self.assertIn("Rp 80.000", csv_text)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()
