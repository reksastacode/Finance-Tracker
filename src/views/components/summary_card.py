import os
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QLabel, QSizePolicy
)
from PySide6.QtCore import Qt
from src.core.constants import AppColors
from src.core.assets import get_svg_pixmap
from src.views.components.elided_label import ElidedLabel

class SummaryCardWidget(QFrame):
    def __init__(self, title: str, value: str, icon_symbol: str = "", icon_bg: str = AppColors.PEMASUKAN, icon_fg: str = "#FFFFFF", svg_icon: str = None, title_color: str = None, parent=None):
        super().__init__(parent)
        self._title = title
        self._value = value
        self._icon_symbol = icon_symbol
        self._icon_bg = icon_bg
        self._icon_fg = icon_fg
        self._title_color = title_color or self._get_default_title_color(title)
        self._svg_icon = svg_icon or (icon_symbol if icon_symbol and icon_symbol.endswith(".svg") else None)
        self._setup_ui()

    def _get_default_title_color(self, title: str) -> str:
        t_upper = title.upper()
        if "PEMASUKAN" in t_upper or "SALDO" in t_upper and "BERSIH" not in t_upper:
            return "#5D8A61"
        elif "PENGELUARAN" in t_upper:
            return "#C98787"
        elif "TARGET" in t_upper:
            return "#8B7AA3"
        elif "BERSIH" in t_upper:
            return "#D97706"
        return AppColors.TEXT_SECONDARY

    def _get_icon_container_bg(self, title: str) -> str:
        t_upper = title.upper()
        if "SALDO SAAT INI" in t_upper or ("SALDO" in t_upper and "BERSIH" not in t_upper):
            return "#EBF3EA"
        elif "PEMASUKAN" in t_upper:
            return "#E8F5E9"
        elif "PENGELUARAN" in t_upper:
            return "#FFEBEE"
        elif "TARGET" in t_upper:
            return "#F3E5F5"
        elif "BERSIH" in t_upper:
            return "#FEF3C7"
        return "#F1F5F9"

    def _setup_ui(self):
        self.setProperty("class", "card")
        self.setFixedHeight(102)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setStyleSheet(f"""
            SummaryCardWidget {{
                background-color: {AppColors.CARD_BG};
                border: 1px solid {AppColors.BORDER_CARD};
                border-radius: 14px;
            }}
            SummaryCardWidget:hover {{
                border: 1px solid #B5C9B0;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # Icon with tinted squircle background
        box_bg = self._get_icon_container_bg(self._title)
        icon_frame = QFrame()
        icon_frame.setFixedSize(46, 46)
        icon_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {box_bg};
                border-radius: 12px;
                border: none;
            }}
        """)
        icon_layout = QVBoxLayout(icon_frame)
        icon_layout.setContentsMargins(8, 8, 8, 8)

        if self._svg_icon and os.path.exists(self._svg_icon):
            icon_lbl = QLabel()
            icon_lbl.setAlignment(Qt.AlignCenter)
            icon_lbl.setStyleSheet("background: transparent; border: none;")
            icon_lbl.setPixmap(get_svg_pixmap(self._svg_icon, 28, 28))
            icon_lbl.setScaledContents(True)
            icon_layout.addWidget(icon_lbl)
        else:
            icon_lbl = QLabel(self._icon_symbol or "•")
            icon_lbl.setAlignment(Qt.AlignCenter)
            icon_lbl.setStyleSheet(f"font-size: 16px; color: {self._title_color}; font-weight: bold; background: transparent; border: none;")
            icon_layout.addWidget(icon_lbl)

        layout.addWidget(icon_frame)

        # Texts
        text_layout = QVBoxLayout()
        text_layout.setSpacing(3)
        text_layout.setAlignment(Qt.AlignVCenter)

        self.title_label = ElidedLabel(self._title.upper())
        self.title_label.setStyleSheet(f"font-size: 11px; font-weight: 800; color: {self._title_color}; letter-spacing: 0.4px; background: transparent; border: none;")

        self.value_label = ElidedLabel(self._value)
        self.value_label.setStyleSheet(f"font-size: 19px; font-weight: 800; color: {AppColors.TEXT_PRIMARY}; background: transparent; border: none;")

        text_layout.addWidget(self.title_label)
        text_layout.addWidget(self.value_label)

        layout.addLayout(text_layout, 1)

    def update_value(self, new_value: str):
        self.value_label.setText(new_value)
