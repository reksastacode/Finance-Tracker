from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame, QSpacerItem, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, Slot, QSize, QPropertyAnimation, QEasingCurve, Property
from src.core.constants import AppColors
from src.core.assets import AppIcons, get_svg_icon, create_svg_label

class SidebarButton(QPushButton):
    """Custom sidebar button with clean styling and active state."""
    def __init__(self, svg_icon_path: str, text: str, page_idx: int, parent=None):
        super().__init__(parent)
        self.page_idx = page_idx
        self.svg_icon_path = svg_icon_path
        self.label_text = text
        self._collapsed = False
        self.setText(f"   {text}")
        if svg_icon_path:
            self.setIconSize(QSize(22, 22))
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(52)
        self._update_style(False)

    def _update_style(self, is_active: bool):
        if self.svg_icon_path:
            # Green icon when selected, white when not
            icon_color = "#587352" if is_active else "#FFFFFF"
            self.setIcon(get_svg_icon(self.svg_icon_path, 22, 22, color=icon_color))
        if self._collapsed:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: {'#FFFFFF' if is_active else 'transparent'};
                    color: {'#587352' if is_active else '#FFFFFF'};
                    border: none;
                    border-radius: 12px;
                    text-align: center;
                    padding: 0;
                    font-size: 14px;
                    font-weight: 800;
                }}
                QPushButton:hover {{
                    background-color: {'#FFFFFF' if is_active else 'rgba(255, 255, 255, 0.18)'};
                }}
            """)
        elif is_active:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #FFFFFF;
                    color: #587352;
                    border: none;
                    border-radius: 12px;
                    text-align: left;
                    padding-left: 18px;
                    font-size: 14px;
                    font-weight: 800;
                }
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: #FFFFFF;
                    border: none;
                    border-radius: 12px;
                    text-align: left;
                    padding-left: 18px;
                    font-size: 14px;
                    font-weight: 700;
                }}
                QPushButton:hover {{
                    background-color: rgba(255, 255, 255, 0.18);
                    color: #FFFFFF;
                }}
            """)

    def setChecked(self, checked: bool):
        super().setChecked(checked)
        self._update_style(checked)

    def set_collapsed(self, collapsed: bool):
        self._collapsed = collapsed
        self.setText("" if collapsed else f"   {self.label_text}")
        self.setToolTip(self.label_text if collapsed else "")
        self._update_style(self.isChecked())


class SidebarWidget(QWidget):
    page_changed = Signal(int)
    settings_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(240)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self._expanded = True
        self._width_animation = QPropertyAnimation(self, b"sidebarWidth", self)
        self._width_animation.setDuration(180)
        self._width_animation.setEasingCurve(QEasingCurve.OutCubic)
        self.buttons = []
        self._setup_ui()

    def _get_sidebar_width(self):
        return self.width()

    def _set_sidebar_width(self, width):
        self.setFixedWidth(width)

    sidebarWidth = Property(int, _get_sidebar_width, _set_sidebar_width)

    def enterEvent(self, event):
        super().enterEvent(event)
        self._set_expanded(True)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._set_expanded(False)

    def _set_expanded(self, expanded: bool, animate: bool = True):
        if self._expanded == expanded and not self._width_animation.state():
            return
        self._expanded = expanded
        if expanded:
            self.brand_layout.setContentsMargins(12, 12, 12, 12)
            self.coin_logo.setFixedSize(40, 40)
            for button in self.buttons:
                button.set_collapsed(False)
            self.settings_btn.setText("   Pengaturan")
            self.settings_btn.setToolTip("")
            self.title_app.show()
        else:
            self.brand_layout.setContentsMargins(6, 6, 6, 6)
            self.coin_logo.setFixedSize(32, 32)
            for button in self.buttons:
                button.set_collapsed(True)
            self.settings_btn.setText("")
            self.settings_btn.setToolTip("Pengaturan")
            self.settings_btn.setStyleSheet(self._settings_style(collapsed=True))
            self.title_app.hide()

        self._width_animation.stop()
        if not animate:
            self.setFixedWidth(240 if expanded else 76)
            return

        self._width_animation.setStartValue(self.width())
        self._width_animation.setEndValue(240 if expanded else 76)
        self._width_animation.start()

    @staticmethod
    def _settings_style(collapsed=False):
        if collapsed:
            return """
                QPushButton {
                    background-color: transparent;
                    color: #FFFFFF;
                    border: none;
                    border-radius: 12px;
                    text-align: center;
                    padding: 0;
                    font-size: 14px;
                    font-weight: 700;
                }
                QPushButton:hover { background-color: rgba(255, 255, 255, 0.18); }
            """
        return """
            QPushButton {
                background-color: transparent;
                color: #FFFFFF;
                border: none;
                border-radius: 12px;
                text-align: left;
                padding-left: 18px;
                font-size: 14px;
                font-weight: 700;
            }
            QPushButton:hover { background-color: rgba(255, 255, 255, 0.18); }
        """

    def _setup_ui(self):
        # Sidebar container styling with rounded right corners
        self.setStyleSheet(f"""
            SidebarWidget {{
                background-color: {AppColors.SIDEBAR_BG};
                border-top-right-radius: 28px;
                border-bottom-right-radius: 28px;
                border: none;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 20, 14, 20)
        layout.setSpacing(10)

        # 1. Top Branding Box (Dark Green Rounded Rectangle with Logo)
        brand_box = QFrame()
        brand_box.setObjectName("sidebarBrandBox")
        brand_box.setStyleSheet("""
            QFrame#sidebarBrandBox {
                background-color: #728D6E;
                border-radius: 14px;
                border: none;
            }
            QFrame#sidebarBrandBox QLabel {
                background: transparent;
                border: none;
            }
        """)
        brand_layout = QHBoxLayout(brand_box)
        brand_layout.setContentsMargins(12, 12, 12, 12)
        brand_layout.setSpacing(10)
        brand_layout.setAlignment(Qt.AlignCenter)

        coin_logo = create_svg_label(AppIcons.APP_LOGO, 40, 40)

        title_app = QLabel("FinTrack")
        title_app.setObjectName("sidebarBrandTitle")
        title_app.setStyleSheet("color: #FFFFFF; font-size: 18px; font-weight: 800; letter-spacing: 0.6px; background: transparent; border: none;")

        brand_layout.addWidget(coin_logo)
        brand_layout.addWidget(title_app)
        self.brand_box = brand_box
        self.brand_layout = brand_layout
        self.coin_logo = coin_logo
        self.title_app = title_app
        layout.addWidget(brand_box)

        layout.addSpacing(10)

        # 2. Nav Items
        nav_items = [
            (AppIcons.DASHBOARD_MENU, "Dashboard", 0),
            (AppIcons.INPUT_TRANSAKSI_MENU, "Input Transaksi", 1),
            (AppIcons.KATEGORI_MENU, "Kategori", 2),
            (AppIcons.RIWAYAT_MENU, "Riwayat", 3),
            (AppIcons.TARGET_MENU, "Target Keuangan", 4),
        ]

        for svg_path, text, idx in nav_items:
            btn = SidebarButton(svg_path, text, idx, self)
            btn.clicked.connect(lambda checked, i=idx: self.select_page(i))
            layout.addWidget(btn)
            self.buttons.append(btn)

        layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))

        # 3. Settings (opens the local-storage / encryption dialog)
        self.settings_btn = QPushButton("   Pengaturan")
        self.settings_btn.setIcon(get_svg_icon(AppIcons.UTIL_SETTINGS, 21, 21, "#FFFFFF"))
        self.settings_btn.setIconSize(QSize(21, 21))
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.setFixedHeight(48)
        self.settings_btn.setStyleSheet(self._settings_style())
        self.settings_btn.clicked.connect(self.settings_requested.emit)
        layout.addWidget(self.settings_btn)

        # Initial selection
        self.select_page(0)
        self._set_expanded(False, animate=False)

    @Slot(int)
    def select_page(self, page_index: int):
        """Activates the button for page_index and emits navigation signal."""
        for btn in self.buttons:
            btn.setChecked(btn.page_idx == page_index)
        self.page_changed.emit(page_index)
