"""
Dashboard View.
Implements the main dashboard page, connecting UI components to DashboardViewModel
via PySide6 Signals & Slots.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QScrollArea,
    QProgressBar, QSizePolicy
)
from PySide6.QtCore import Qt, Slot
from src.core.constants import AppColors
from src.core.assets import AppIcons, create_svg_label
from src.core.event_bus import event_bus
from src.viewmodels.dashboard_viewmodel import DashboardViewModel
from src.views.components.header import HeaderWidget
from src.views.components.summary_card import SummaryCardWidget
from src.views.components.chart_widget import ChartWidget
from src.views.components.calendar_widget import CalendarWidget
from src.views.components.elided_label import ElidedLabel

class DashboardView(QWidget):
    def __init__(self, viewmodel: DashboardViewModel, parent=None):
        super().__init__(parent)
        self.vm = viewmodel
        self._setup_ui()
        self._bind_viewmodel()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(16)

        # Scroll Area for responsive scrolling on smaller screens
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(16)

        # 1. Header
        self.header = HeaderWidget("DASHBOARD", "Selamat datang kembali")
        layout.addWidget(self.header)

        # 2. Top Summary KPI Cards Row
        summary_row = QHBoxLayout()
        summary_row.setSpacing(14)

        self.card_saldo = SummaryCardWidget("Saldo Saat Ini", "Rp 0", svg_icon=AppIcons.DASHBOARD_SALDO)
        self.card_pemasukan = SummaryCardWidget("Total Pemasukan", "Rp 0", svg_icon=AppIcons.DASHBOARD_PEMASUKAN)
        self.card_pengeluaran = SummaryCardWidget("Total Pengeluaran", "Rp 0", svg_icon=AppIcons.DASHBOARD_PENGELUARAN)
        self.card_target = SummaryCardWidget("Total Target", "Rp 0", svg_icon=AppIcons.DASHBOARD_TOTAL_TARGET)

        summary_row.addWidget(self.card_saldo)
        summary_row.addWidget(self.card_pemasukan)
        summary_row.addWidget(self.card_pengeluaran)
        summary_row.addWidget(self.card_target)
        layout.addLayout(summary_row)

        # 3. Middle Row: Target Keuangan (Left) + Transaksi Terbaru (Right)
        mid_row = QHBoxLayout()
        mid_row.setSpacing(14)

        # Middle Left: Target Keuangan Card
        self.target_box = QFrame()
        self.target_box.setObjectName("dashboardTargetCard")
        self.target_box.setProperty("class", "card")
        self.target_box.setMinimumWidth(0)
        self.target_box.setFixedHeight(320)
        self.target_box.setStyleSheet(f"""
            QFrame#dashboardTargetCard {{
                background-color: {AppColors.CARD_BG};
                border: 1px solid {AppColors.BORDER_CARD};
                border-radius: 12px;
            }}
            QFrame#dashboardTargetCard QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        tb_layout = QVBoxLayout(self.target_box)
        tb_layout.setContentsMargins(16, 14, 16, 14)
        tb_layout.setSpacing(10)

        tb_hdr = QHBoxLayout()
        tb_icon = create_svg_label(AppIcons.DASHBOARD_TARGET_CARD, 22, 22)
        tb_title = ElidedLabel("Target Keuangan")
        tb_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {AppColors.TEXT_PRIMARY}; background: transparent; border: none;")
        tb_hdr.addWidget(tb_icon)
        tb_hdr.addWidget(tb_title, 1)

        see_all_target_btn = QPushButton("Lihat Semua")
        see_all_target_btn.setCursor(Qt.PointingHandCursor)
        see_all_target_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppColors.PRIMARY_BUTTON};
                color: #FFFFFF;
                font-size: 12px;
                font-weight: 700;
                border-radius: 6px;
                padding: 5px 14px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: {AppColors.PRIMARY_BUTTON_HOVER};
            }}
        """)
        see_all_target_btn.clicked.connect(lambda: event_bus.navigation_requested.emit(4))
        tb_hdr.addWidget(see_all_target_btn)
        tb_layout.addLayout(tb_hdr)

        # Scroll area for target items
        t_scroll = QScrollArea()
        t_scroll.setWidgetResizable(True)
        t_scroll.setFrameShape(QFrame.NoFrame)
        t_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        t_scroll.setStyleSheet("background: transparent; border: none;")
        t_container = QWidget()
        t_container.setStyleSheet("background: transparent;")
        self.target_items_layout = QVBoxLayout(t_container)
        self.target_items_layout.setContentsMargins(0, 0, 4, 0)
        self.target_items_layout.setSpacing(10)
        t_scroll.setWidget(t_container)
        tb_layout.addWidget(t_scroll)

        mid_row.addWidget(self.target_box, 1)

        # Middle Right: Transaksi Terbaru Card
        self.recent_box = QFrame()
        self.recent_box.setObjectName("dashboardRecentCard")
        self.recent_box.setProperty("class", "card")
        self.recent_box.setMinimumWidth(0)
        self.recent_box.setFixedHeight(320)
        self.recent_box.setStyleSheet(f"""
            QFrame#dashboardRecentCard {{
                background-color: {AppColors.CARD_BG};
                border: 1px solid {AppColors.BORDER_CARD};
                border-radius: 12px;
            }}
            QFrame#dashboardRecentCard QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        rb_layout = QVBoxLayout(self.recent_box)
        rb_layout.setContentsMargins(16, 14, 16, 14)
        rb_layout.setSpacing(10)

        rb_hdr = QHBoxLayout()
        rb_icon = create_svg_label(AppIcons.DASHBOARD_RECENT_TX, 22, 22)
        rb_title = ElidedLabel("Transaksi Terbaru")
        rb_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {AppColors.TEXT_PRIMARY}; background: transparent; border: none;")
        rb_hdr.addWidget(rb_icon)
        rb_hdr.addWidget(rb_title, 1)

        see_all_hist_btn = QPushButton("Lihat Semua")
        see_all_hist_btn.setCursor(Qt.PointingHandCursor)
        see_all_hist_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppColors.PRIMARY_BUTTON};
                color: #FFFFFF;
                font-size: 12px;
                font-weight: 700;
                border-radius: 6px;
                padding: 5px 14px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: {AppColors.PRIMARY_BUTTON_HOVER};
            }}
        """)
        see_all_hist_btn.clicked.connect(lambda: event_bus.navigation_requested.emit(3))
        rb_hdr.addWidget(see_all_hist_btn)
        rb_layout.addLayout(rb_hdr)

        # Scroll area for recent transaction items
        r_scroll = QScrollArea()
        r_scroll.setWidgetResizable(True)
        r_scroll.setFrameShape(QFrame.NoFrame)
        r_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        r_scroll.setStyleSheet("background: transparent; border: none;")
        r_container = QWidget()
        r_container.setStyleSheet("background: transparent;")
        self.recent_items_layout = QVBoxLayout(r_container)
        self.recent_items_layout.setContentsMargins(0, 0, 4, 0)
        self.recent_items_layout.setSpacing(8)
        r_scroll.setWidget(r_container)
        rb_layout.addWidget(r_scroll)

        mid_row.addWidget(self.recent_box, 1)

        layout.addLayout(mid_row)

        # 4. Bottom Row: Chart (Left) + Calendar (Right)
        btm_row = QHBoxLayout()
        btm_row.setSpacing(14)

        self.chart_widget = ChartWidget()
        self.calendar_widget = CalendarWidget()

        btm_row.addWidget(self.chart_widget, 3)
        btm_row.addWidget(self.calendar_widget, 2)
        layout.addLayout(btm_row)

        scroll.setWidget(container)
        main_layout.addWidget(scroll)

    def _bind_viewmodel(self):
        """Connects ViewModel signals to UI update slots."""
        self.vm.summary_updated.connect(self._on_summary_updated)
        self.vm.chart_data_updated.connect(self.chart_widget.update_chart_data)
        self.vm.calendar_data_updated.connect(self.calendar_widget.update_calendar_data)
        self.vm.recent_transactions_updated.connect(self._on_recent_tx_updated)
        self.vm.targets_preview_updated.connect(self._on_targets_preview_updated)

        # View events -> ViewModel slots
        self.chart_widget.period_changed.connect(self.vm.set_chart_period)
        self.calendar_widget.month_changed.connect(self.vm.set_calendar_month)

        self.chart_widget.set_period(self.vm.current_chart_period)
        self.vm.refresh()

    def showEvent(self, event):
        """Component lifecycle hook: refresh data whenever this view is shown."""
        super().showEvent(event)
        self.vm.refresh()

    @Slot(dict)
    def _on_summary_updated(self, data: dict):
        self.card_saldo.update_value(data.get("saldo_saat_ini", "Rp 0"))
        self.card_pemasukan.update_value(data.get("total_pemasukan", "Rp 0"))
        self.card_pengeluaran.update_value(data.get("total_pengeluaran", "Rp 0"))
        self.card_target.update_value(data.get("total_target", "Rp 0"))

    @Slot(list)
    def _on_targets_preview_updated(self, targets: list):
        # Clear items
        while self.target_items_layout.count():
            child = self.target_items_layout.takeAt(0)
            w = child.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        if not targets:
            empty_lbl = QLabel("Belum ada target keuangan aktif.")
            empty_lbl.setAlignment(Qt.AlignCenter)
            empty_lbl.setStyleSheet(f"font-size: 12px; color: {AppColors.TEXT_SECONDARY}; padding: 30px;")
            self.target_items_layout.addWidget(empty_lbl)
            self.target_items_layout.addStretch()
            return

        for t in targets:
            item = QFrame()
            item.setObjectName("dashboardTargetRow")
            item.setMinimumWidth(0)
            item.setStyleSheet("""
                QFrame#dashboardTargetRow {
                    background: #FAF8F5;
                    border-radius: 10px;
                    border: 1px solid #F0EDE6;
                }
                QFrame#dashboardTargetRow QLabel {
                    background: transparent;
                    border: none;
                }
            """)
            il = QHBoxLayout(item)
            il.setContentsMargins(12, 10, 12, 10)
            il.setSpacing(12)

            # Left Col
            left_c = QVBoxLayout()
            left_c.setContentsMargins(0, 1, 0, 1)
            left_c.setSpacing(3)
            name_l = ElidedLabel(t["name"])
            name_l.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {AppColors.TEXT_PRIMARY}; background: transparent; border: none; padding-top: 1px;")
            amount_text = f"{t['collected_formatted']} / {t['target_formatted']}"
            amt_l = ElidedLabel(amount_text)
            amt_l.setStyleSheet(f"font-size: 11px; color: {AppColors.TEXT_SECONDARY}; background: transparent; border: none;")
            left_c.addWidget(name_l)
            left_c.addWidget(amt_l)

            # Middle Col: Progress
            mid_c = QVBoxLayout()
            mid_c.setSpacing(3)
            pbar = QProgressBar()
            pbar.setRange(0, 100)
            pbar.setValue(t["progress_percent"])
            pbar.setTextVisible(False)
            pbar.setMinimumWidth(20)
            pbar.setFixedHeight(8)
            pbar.setStyleSheet(f"""
                QProgressBar {{
                    background-color: #EDF2F7;
                    border: none;
                    border-radius: 4px;
                }}
                QProgressBar::chunk {{
                    background-color: {AppColors.TARGET};
                    border-radius: 4px;
                }}
            """)
            pct_l = QLabel(f"{t['progress_percent']}%")
            pct_l.setAlignment(Qt.AlignCenter)
            pct_l.setStyleSheet(f"font-size: 11px; color: {AppColors.TEXT_SECONDARY}; font-weight: 700; background: transparent; border: none;")
            mid_c.addWidget(pbar)
            mid_c.addWidget(pct_l)

            # Right: Isi Target Button
            isi_btn = QPushButton("Isi Target")
            isi_btn.setCursor(Qt.PointingHandCursor)
            isi_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {AppColors.TARGET};
                    color: #FFFFFF;
                    font-size: 12px;
                    font-weight: 700;
                    border-radius: 6px;
                    padding: 6px 14px;
                    border: none;
                }}
                QPushButton:hover {{
                    background-color: #9787AD;
                }}
            """)
            t_id = t["id"]
            isi_btn.clicked.connect(lambda checked, tid=t_id: event_bus.open_isi_target_requested.emit(tid))

            il.addLayout(left_c, 2)
            il.addLayout(mid_c, 2)
            il.addWidget(isi_btn)
            self.target_items_layout.addWidget(item)

        self.target_items_layout.addStretch()

    @Slot(list)
    def _on_recent_tx_updated(self, transactions: list):
        while self.recent_items_layout.count():
            child = self.recent_items_layout.takeAt(0)
            w = child.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        if not transactions:
            empty_lbl = QLabel("Belum ada catatan transaksi.")
            empty_lbl.setAlignment(Qt.AlignCenter)
            empty_lbl.setStyleSheet(f"font-size: 12px; color: {AppColors.TEXT_SECONDARY}; padding: 30px;")
            self.recent_items_layout.addWidget(empty_lbl)
            self.recent_items_layout.addStretch()
            return

        for tx in transactions:
            row = QFrame()
            row.setObjectName("dashboardRecentRow")
            row.setMinimumWidth(0)
            row.setStyleSheet("""
                QFrame#dashboardRecentRow {
                    background: transparent;
                    border: none;
                    border-bottom: 1px solid #F0EDE6;
                }
                QFrame#dashboardRecentRow QLabel {
                    background: transparent;
                    border: none;
                }
            """)
            rl = QHBoxLayout(row)
            rl.setContentsMargins(6, 8, 6, 8)
            rl.setSpacing(12)

            # Icon
            icon_str = "⬆" if tx["type"] == "Pemasukan" else ("⬇" if tx["type"] == "Pengeluaran" else "🎯")
            icon_lbl = QLabel(icon_str)
            icon_lbl.setStyleSheet(f"color: {tx['color']}; font-size: 14px; font-weight: bold; background: transparent; border: none;")

            # Title & Subtitle
            t_col = QVBoxLayout()
            t_col.setSpacing(2)
            title = ElidedLabel(tx["title"])
            title.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {AppColors.TEXT_PRIMARY}; background: transparent; border: none;")
            cat_text = f"{tx['category']} • {tx['type']}"
            cat_type = ElidedLabel(cat_text)
            cat_type.setStyleSheet(f"font-size: 11px; color: {AppColors.TEXT_SECONDARY}; background: transparent; border: none;")
            t_col.addWidget(title)
            t_col.addWidget(cat_type)

            # Amount & Date
            r_col = QVBoxLayout()
            r_col.setSpacing(2)
            amt = ElidedLabel(tx["amount_formatted"])
            amt.setAlignment(Qt.AlignRight)
            amt.setStyleSheet(f"font-size: 13px; font-weight: 800; color: {tx['color']}; background: transparent; border: none;")
            dt = ElidedLabel(tx["date"])
            dt.setAlignment(Qt.AlignRight)
            dt.setStyleSheet(f"font-size: 11px; color: {AppColors.TEXT_SECONDARY}; background: transparent; border: none;")
            r_col.addWidget(amt)
            r_col.addWidget(dt)

            rl.addWidget(icon_lbl)
            rl.addLayout(t_col)
            rl.addStretch()
            rl.addLayout(r_col)

            self.recent_items_layout.addWidget(row)

        self.recent_items_layout.addStretch()
