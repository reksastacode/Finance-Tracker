"""Small offscreen layout checks for critical responsive widgets."""
from __future__ import annotations

import os
import sys
import unittest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication, QLabel, QScrollArea

from src.storage.config import get_config
from src.views.components.calendar_widget import CalendarWidget
from src.views.components.delete_dialog import DeleteConfirmationDialog
from src.views.components.isi_target_dialog import IsiTargetDialog
from src.views.components.login_dialog import LoginDialog
from src.views.components.pin_dialog import PinDialog
from src.views.components.settings_dialog import SettingsDialog
from src.views.components.target_card import TargetCardWidget
from src.views.components.toast import ToastWidget
from src.views.main_window import MainWindow
from src.views.pages.category_view import CategoryDialog
from src.views.pages.target_view import TargetFormDialog


app = QApplication.instance() or QApplication(sys.argv)


class TestUiSmoke(unittest.TestCase):
    def test_pages_have_no_horizontal_scrollbars_at_reference_width(self):
        window = MainWindow()
        window.resize(1280, 720)
        window.show()
        app.processEvents()
        try:
            for index in range(window.pages_stack.count()):
                window.pages_stack.setCurrentIndex(index)
                app.processEvents()
                page = window.pages_stack.currentWidget()
                for scroll in page.findChildren(QScrollArea):
                    self.assertFalse(
                        scroll.horizontalScrollBar().isVisible(),
                        f"page {index} has horizontal overflow",
                    )
        finally:
            window.close()
            app.processEvents()

    def test_settings_dialog_body_fits_width(self):
        dialog = SettingsDialog()
        dialog.show()
        app.processEvents()
        try:
            scroll = dialog.findChild(QScrollArea)
            self.assertIsNotNone(scroll)
            self.assertFalse(scroll.horizontalScrollBar().isVisible())
            self.assertLessEqual(
                scroll.widget().minimumSizeHint().width(),
                scroll.viewport().width(),
            )
        finally:
            dialog.close()

    def test_dialogs_do_not_overflow_minimum_layout_size(self):
        dialogs = [
            SettingsDialog(),
            IsiTargetDialog({
                "id": "t1",
                "name": "Liburan Keluarga Akhir Tahun 2026",
                "target_amount": 10_000_000,
                "collected_amount": 2_000_000,
                "target_amount_formatted": "Rp 10.000.000",
                "collected_amount_formatted": "Rp 2.000.000",
                "sisa_formatted": "Rp 8.000.000",
            }),
            DeleteConfirmationDialog(
                "Transaksi", "Belanja Bulanan", "13/12/2026 • Rp 1.500.000"
            ),
            LoginDialog(),
            PinDialog("a" * 64, "b" * 32),
            CategoryDialog("Pengeluaran"),
            TargetFormDialog(),
        ]
        for dlg in dialogs:
            dlg.show()
            app.processEvents()
            try:
                min_sz = dlg.layout().minimumSize()
                self.assertLessEqual(
                    min_sz.width(),
                    dlg.width(),
                    f"{type(dlg).__name__} width overflow: {min_sz.width()} > {dlg.width()}",
                )
                self.assertLessEqual(
                    min_sz.height(),
                    dlg.height(),
                    f"{type(dlg).__name__} height overflow: {min_sz.height()} > {dlg.height()}",
                )
            finally:
                dlg.close()

    def test_toast_grows_for_wrapped_message(self):
        toast = ToastWidget(
            "Transaksi sangat panjang sekali berhasil disimpan ke database lokal!",
            "success",
        )
        toast.show_toast()
        app.processEvents()
        try:
            msg_lbl = toast.findChildren(QLabel)[1]
            self.assertGreater(toast.height(), 48)
            self.assertGreaterEqual(toast.height(), msg_lbl.height())
        finally:
            toast.timer.stop()
            toast.close()

    def test_target_card_and_calendar_fit_content(self):
        card = TargetCardWidget({
            "id": "t1",
            "name": "Dana Darurat Keluarga Jangka Panjang",
            "priority": "Tinggi",
            "target_amount_formatted": "Rp 100.000.000",
            "collected_amount_formatted": "Rp 25.000.000",
            "sisa_formatted": "Rp 75.000.000",
            "deadline_date": "31/12/2026",
            "progress_pct": 25,
        })
        card.resize(card.minimumWidth(), card.minimumHeight())
        card.show()
        app.processEvents()
        try:
            self.assertLessEqual(card.layout().minimumSize().width(), card.width())
        finally:
            card.close()

        cal = CalendarWidget()
        cal.update_calendar_data({
            "year": 2026,
            "month": 8,
            "events": {
                1: [
                    {"label": "+100rb", "color": "#4CAF50"},
                    {"label": "-50rb", "color": "#E53935"},
                    {"label": "Tgt", "color": "#8B5CF6"},
                ]
            },
        })
        cal.show()
        cal.adjustSize()
        app.processEvents()
        try:
            tag_labels = [
                lbl for lbl in cal.grid_widget.findChildren(QLabel)
                if getattr(lbl, "full_text", lambda: "")() == "+100rb"
            ]
            self.assertTrue(tag_labels)
            for lbl in tag_labels:
                self.assertGreaterEqual(lbl.height(), lbl.fontMetrics().height())
        finally:
            cal.close()

    def test_dashboard_chart_period_stays_synced_on_startup_and_change(self):
        cfg = get_config()
        prev_period = cfg.get("ui.chart_period", "Minggu ini")
        cfg.set("ui.chart_period", "Bulan ini")
        window = MainWindow()
        window.show()
        app.processEvents()
        try:
            chart = window.dashboard_view.chart_widget
            self.assertEqual(chart.period_combo.currentText(), "Bulan ini")
            self.assertGreater(len(chart.canvas.labels), 27)

            chart.period_combo.setCurrentText("Minggu ini")
            app.processEvents()
            self.assertEqual(window.dashboard_vm.current_chart_period, "Minggu ini")
            self.assertEqual(len(chart.canvas.labels), 7)

            window.dashboard_vm.set_chart_period("Tahun ini")
            app.processEvents()
            self.assertEqual(chart.period_combo.currentText(), "Tahun ini")
            self.assertEqual(len(chart.canvas.labels), 12)
        finally:
            window.close()
            cfg.set("ui.chart_period", prev_period)
            app.processEvents()

    def test_chart_content_stays_compact(self):
        from src.views.components.chart_widget import ChartWidget

        chart = ChartWidget()
        chart.resize(620, 340)
        chart.show()
        app.processEvents()
        try:
            legend = chart.layout().itemAt(1).layout()
            self.assertLessEqual(legend.geometry().height(), 24)
            self.assertLessEqual(chart.canvas.geometry().top(), 100)
            self.assertGreaterEqual(chart.canvas.height(), 200)
        finally:
            chart.close()
            app.processEvents()

    def test_month_chart_axis_keeps_date_labels_separated(self):
        from src.views.components.chart_widget import ChartWidget

        chart = ChartWidget()
        chart.resize(730, 340)
        chart.canvas.set_data(
            [f"{day} Des" for day in range(1, 32)],
            [0] * 31,
            [0] * 31,
            [0] * 31,
        )
        chart.show()
        app.processEvents()
        try:
            self.assertEqual(len(chart.canvas.labels), 31)
            self.assertGreater(chart.canvas.width(), 0)
        finally:
            chart.close()
            app.processEvents()

    def test_collapsed_sidebar_logo_fits_icon_rail(self):
        window = MainWindow()
        window.show()
        app.processEvents()
        try:
            sidebar = window.sidebar
            sidebar._set_expanded(False, animate=False)
            app.processEvents()
            self.assertLessEqual(sidebar.coin_logo.width(), sidebar.width() - 28)
            self.assertLessEqual(sidebar.coin_logo.geometry().right(), sidebar.brand_box.width())
        finally:
            window.close()
            app.processEvents()

    def test_transaction_type_icons_render_as_circles(self):
        from src.core.assets import AppIcons, get_svg_pixmap

        for path, color in (
            (AppIcons.TX_PEMASUKAN, (127, 174, 130)),
            (AppIcons.TX_PENGELUARAN, (241, 75, 75)),
        ):
            pix = get_svg_pixmap(path, 32, 32)
            self.assertFalse(pix.isNull())
            background = pix.toImage().pixelColor(4, 16)
            self.assertEqual((background.red(), background.green(), background.blue()), color)
            corner = pix.toImage().pixelColor(0, 0)
            self.assertEqual(corner.alpha(), 0)

    def test_dashboard_summary_icons_have_transparent_background(self):
        from src.core.assets import AppIcons, get_svg_pixmap

        for path in (
            AppIcons.DASHBOARD_SALDO,
            AppIcons.DASHBOARD_PEMASUKAN,
            AppIcons.DASHBOARD_PENGELUARAN,
            AppIcons.DASHBOARD_TOTAL_TARGET,
        ):
            pix = get_svg_pixmap(path, 40, 40)
            self.assertEqual(pix.toImage().pixelColor(0, 0).alpha(), 0)

    def test_history_and_target_icons_render_transparently(self):
        from src.core.assets import AppIcons, get_svg_pixmap

        for path in (
            AppIcons.DASHBOARD_TOTAL_TARGET,
            AppIcons.TARGET_TOTAL,
            AppIcons.TARGET_TOTAL_KEUANGAN,
            AppIcons.HIST_PEMASUKAN,
            AppIcons.HIST_PENGELUARAN,
        ):
            pix = get_svg_pixmap(path, 40, 40)
            self.assertFalse(pix.isNull())
            self.assertEqual(pix.toImage().pixelColor(0, 0).alpha(), 0)

    def test_fintrack_branding_and_logo_render(self):
        from src.core.assets import AppIcons, get_svg_pixmap

        pix = get_svg_pixmap(AppIcons.APP_LOGO, 40, 40)
        self.assertFalse(pix.isNull())

        window = MainWindow()
        try:
            self.assertEqual(window.windowTitle(), "FinTrack")
            self.assertFalse(window.windowIcon().isNull())
            brand_lbl = window.sidebar.findChild(QLabel, "sidebarBrandTitle")
            self.assertIsNotNone(brand_lbl)
            self.assertEqual(brand_lbl.text(), "FinTrack")
        finally:
            window.close()
            app.processEvents()

        login_dlg = LoginDialog()
        try:
            self.assertIn("FinTrack", login_dlg.windowTitle())
        finally:
            login_dlg.close()
            app.processEvents()

    def test_sidebar_collapses_to_icon_rail(self):
        window = MainWindow()
        window.show()
        app.processEvents()
        try:
            sidebar = window.sidebar
            app.processEvents()
            sidebar._set_expanded(False, animate=False)
            app.processEvents()
            self.assertEqual(sidebar.width(), 76)
            self.assertTrue(all(not button.text() for button in sidebar.buttons))
            self.assertEqual(sidebar.settings_btn.text(), "")
            self.assertFalse(sidebar.title_app.isVisible())

            sidebar._set_expanded(True, animate=False)
            app.processEvents()
            self.assertEqual(sidebar.width(), 240)
            self.assertTrue(all(button.text() for button in sidebar.buttons))
            self.assertEqual(sidebar.settings_btn.text(), "   Pengaturan")
            self.assertTrue(sidebar.title_app.isVisible())
        finally:
            window.close()
            app.processEvents()


if __name__ == "__main__":
    unittest.main()
