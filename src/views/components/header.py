"""
Header Component.
Displays page titles, subtitles, and real-time formatted date badge based on user system clock.
"""
from datetime import date
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QFrame, QLabel, QSizePolicy
from PySide6.QtCore import Qt
from src.core.constants import AppColors, UserRole
from src.core.auth import auth_manager
from src.core.utils import format_indonesian_date
from src.core.assets import AppIcons, create_svg_label
from src.views.components.elided_label import ElidedLabel


class HeaderWidget(QWidget):
    def __init__(self, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        self.setFixedHeight(60)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self._setup_ui(title, subtitle)

    def _setup_ui(self, title: str, subtitle: str):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # Left: Title and Subtitle
        left_layout = QVBoxLayout()
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(2)

        self.title_label = ElidedLabel(title)
        self.title_label.setStyleSheet("font-size: 24px; font-weight: 800; color: #587352; letter-spacing: 0.5px; background: transparent; border: none;")

        self.subtitle_label = ElidedLabel(subtitle)
        self.subtitle_label.setStyleSheet(f"font-size: 13px; color: {AppColors.TEXT_SECONDARY}; background: transparent; border: none;")

        left_layout.addWidget(self.title_label)
        left_layout.addWidget(self.subtitle_label)
        layout.addLayout(left_layout, 1)

        # Right: Fixed-size Date Badge with Calendar Icon showing real computer date
        date_badge = QFrame()
        date_badge.setObjectName("headerDateBadge")
        date_badge.setFixedHeight(42)
        date_badge.setMinimumWidth(0)
        date_badge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        date_badge.setStyleSheet(f"""
            QFrame#headerDateBadge {{
                background-color: #FFFFFF;
                border: 1px solid {AppColors.BORDER_CARD};
                border-radius: 10px;
            }}
            QFrame#headerDateBadge QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        date_layout = QHBoxLayout(date_badge)
        date_layout.setContentsMargins(14, 6, 14, 6)
        date_layout.setSpacing(10)

        cal_icon = create_svg_label(AppIcons.DASHBOARD_KALENDER, 18, 18)

        # Use current system date
        self.date_text = ElidedLabel(format_indonesian_date(date.today()))
        self.date_text.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {AppColors.TEXT_PRIMARY}; background: transparent; border: none;")

        date_layout.addWidget(cal_icon)
        date_layout.addWidget(self.date_text)

        layout.addWidget(date_badge, 0, Qt.AlignVCenter)

        # Right 2: User Identity & RBAC Role Badge
        self.user_badge = QFrame()
        self.user_badge.setObjectName("headerUserBadge")
        self.user_badge.setFixedHeight(42)
        self.user_badge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.user_badge.setStyleSheet(f"""
            QFrame#headerUserBadge {{
                background-color: #FFFFFF;
                border: 1px solid {AppColors.BORDER_CARD};
                border-radius: 10px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        u_layout = QHBoxLayout(self.user_badge)
        u_layout.setContentsMargins(12, 6, 12, 6)
        u_layout.setSpacing(8)

        self.user_name_lbl = QLabel("")
        self.user_name_lbl.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {AppColors.TEXT_PRIMARY}; background: transparent; border: none;")

        self.role_pill = QLabel("")
        u_layout.addWidget(self.user_name_lbl)
        u_layout.addWidget(self.role_pill)
        layout.addWidget(self.user_badge, 0, Qt.AlignVCenter)

        self._update_user_info(auth_manager.current_user)
        auth_manager.auth_changed.connect(self._update_user_info)

    def _update_user_info(self, user=None):
        if not user:
            self.user_name_lbl.setText("Tamu")
            self.role_pill.setText("GUEST")
            self.role_pill.setStyleSheet("""
                background-color: #F1F5F9;
                color: #64748B;
                font-size: 10px;
                font-weight: 800;
                padding: 3px 8px;
                border-radius: 5px;
            """)
            return

        self.user_name_lbl.setText(user.full_name or user.username)
        if user.role == UserRole.ADMIN:
            self.role_pill.setText("ADMIN")
            self.role_pill.setStyleSheet("""
                background-color: #E8F5E9;
                color: #2E7D32;
                font-size: 10px;
                font-weight: 800;
                padding: 3px 8px;
                border-radius: 5px;
            """)
        else:
            self.role_pill.setText("OPERATOR")
            self.role_pill.setStyleSheet("""
                background-color: #E3F2FD;
                color: #1565C0;
                font-size: 10px;
                font-weight: 800;
                padding: 3px 8px;
                border-radius: 5px;
            """)

    def set_title(self, title: str, subtitle: str):
        self.title_label.setText(title)
        self.subtitle_label.setText(subtitle)

    def refresh_date(self):
        """Update date badge with current computer date."""
        self.date_text.setText(format_indonesian_date(date.today()))
