"""Unit tests for GlobalErrorDialog and the global uncaught exception hook."""
from __future__ import annotations

import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton

from src.views.components.error_dialog import GlobalErrorDialog


app = QApplication.instance() or QApplication(sys.argv)


class TestGlobalErrorDialog(unittest.TestCase):
    def _dialog(self, exc: Exception | None = None) -> GlobalErrorDialog:
        exc = exc or ValueError("nilai tidak valid")
        try:
            raise exc
        except Exception:
            return GlobalErrorDialog(*sys.exc_info())

    def test_summary_shows_exception_type_and_message(self):
        dialog = self._dialog()
        texts = [label.text() for label in dialog.findChildren(QLabel)]
        self.assertTrue(any("ValueError: nilai tidak valid" in text for text in texts))
        self.assertTrue(any("Terjadi Kendala Teknis" in text for text in texts))

    def test_details_hidden_by_default_and_toggle_shows_traceback(self):
        dialog = self._dialog()
        dialog.show()
        app.processEvents()
        try:
            self.assertFalse(dialog.details_edit.isVisible())
            self.assertIn("ValueError", dialog.details_edit.toPlainText())

            dialog._toggle_details()
            app.processEvents()
            self.assertTrue(dialog.details_edit.isVisible())
            self.assertIn("Sembunyikan Detail", dialog.toggle_btn.text())

            dialog._toggle_details()
            app.processEvents()
            self.assertFalse(dialog.details_edit.isVisible())
            self.assertIn("Tampilkan Detail", dialog.toggle_btn.text())
        finally:
            dialog.close()

    def test_copy_to_clipboard_copies_traceback(self):
        dialog = self._dialog()
        dialog._copy_to_clipboard()
        self.assertIn("ValueError: nilai tidak valid", QApplication.clipboard().text())
        self.assertIn("disalin", dialog.toggle_btn.text())

    def test_continue_button_accepts_dialog(self):
        dialog = self._dialog()
        button = next(
            btn for btn in dialog.findChildren(QPushButton) if btn.text() == "Lanjutkan"
        )
        button.click()
        self.assertEqual(dialog.result(), QDialog.Accepted)


class TestGlobalExceptionHook(unittest.TestCase):
    def test_hook_logs_critical_and_shows_dialog(self):
        import main

        captured = {}

        class FakeDialog:
            def __init__(self, exc_type, exc_value, exc_tb):
                captured["error"] = (exc_type, str(exc_value))

            def exec(self):
                captured["exec"] = True

        with patch.object(main, "GlobalErrorDialog", FakeDialog):
            with self.assertLogs("keuangan_mandiri", level="CRITICAL") as logs:
                try:
                    raise RuntimeError("uji hook")
                except RuntimeError:
                    main.handle_global_exception(*sys.exc_info())

        self.assertTrue(captured.get("exec"))
        self.assertEqual(captured["error"], (RuntimeError, "uji hook"))
        self.assertTrue(
            any("Uncaught Exception captured" in line for line in logs.output)
        )

    def test_keyboard_interrupt_delegates_without_dialog(self):
        import main

        delegated = []

        def fake_hook(*args):
            delegated.append(args)

        with patch.object(sys, "__excepthook__", fake_hook):
            with patch.object(main, "GlobalErrorDialog") as dialog_cls:
                main.handle_global_exception(KeyboardInterrupt, KeyboardInterrupt(), None)

        self.assertEqual(len(delegated), 1)
        dialog_cls.assert_not_called()


if __name__ == "__main__":
    unittest.main()
