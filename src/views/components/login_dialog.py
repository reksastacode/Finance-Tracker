"""
Modern Login Dialog for FinTrack.
Supports secure authentication with quick-fill demo buttons for Admin and User roles.
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QFrame,
    QApplication
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QAction
from src.core.constants import AppColors, AppFonts
from src.core.auth import auth_manager

class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("FinTrack - Autentikasi Pengguna")
        self.setFixedWidth(420)
        self.setMinimumHeight(510)
        self.setWindowFlags(Qt.Dialog | Qt.WindowTitleHint | Qt.WindowCloseButtonHint)
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {AppColors.BACKGROUND};
                font-family: {AppFonts.FAMILY_STACK};
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)

        # Card container
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background-color: #FFFFFF;
                border-radius: 16px;
                border: 1px solid {AppColors.BORDER_CARD};
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(28, 28, 28, 28)
        card_layout.setSpacing(12)

        # App Brand Header
        title_lbl = QLabel("FinTrack")
        title_lbl.setWordWrap(True)
        title_lbl.setAlignment(Qt.AlignCenter)
        title_lbl.setStyleSheet("font-size: 22px; font-weight: 800; color: #587352; letter-spacing: 0.5px;")
        card_layout.addWidget(title_lbl)

        sub_lbl = QLabel("Masuk untuk Mengakses Sistem")
        sub_lbl.setWordWrap(True)
        sub_lbl.setAlignment(Qt.AlignCenter)
        sub_lbl.setStyleSheet(f"font-size: 12px; color: {AppColors.TEXT_SECONDARY}; margin-bottom: 8px;")
        card_layout.addWidget(sub_lbl)

        # Error notification banner (hidden by default)
        self.error_banner = QLabel("")
        self.error_banner.setWordWrap(True)
        self.error_banner.setAlignment(Qt.AlignCenter)
        self.error_banner.setStyleSheet("""
            QLabel {
                background-color: #FFEBEE;
                color: #C53030;
                font-size: 11px;
                font-weight: 600;
                border-radius: 6px;
                padding: 6px;
            }
        """)
        self.error_banner.hide()
        card_layout.addWidget(self.error_banner)

        # Username Input
        lbl_user = QLabel("Username")
        lbl_user.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {AppColors.TEXT_PRIMARY};")
        card_layout.addWidget(lbl_user)

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Masukkan username (contoh: admin)")
        self.username_input.setFixedHeight(38)
        self.username_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: #F8FAFC;
                border: 1px solid {AppColors.BORDER_LIGHT};
                border-radius: 8px;
                padding: 0 12px;
                font-size: 13px;
                color: {AppColors.TEXT_PRIMARY};
            }}
            QLineEdit:focus {{
                border: 1px solid {AppColors.PRIMARY_BUTTON};
                background-color: #FFFFFF;
            }}
        """)
        card_layout.addWidget(self.username_input)

        # Password Input
        lbl_pass = QLabel("Password")
        lbl_pass.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {AppColors.TEXT_PRIMARY};")
        card_layout.addWidget(lbl_pass)

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("Masukkan password")
        self.password_input.setFixedHeight(38)
        self.password_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: #F8FAFC;
                border: 1px solid {AppColors.BORDER_LIGHT};
                border-radius: 8px;
                padding: 0 12px;
                font-size: 13px;
                color: {AppColors.TEXT_PRIMARY};
            }}
            QLineEdit:focus {{
                border: 1px solid {AppColors.PRIMARY_BUTTON};
                background-color: #FFFFFF;
            }}
        """)
        self.password_input.returnPressed.connect(self._handle_login)
        card_layout.addWidget(self.password_input)

        # Login Action Button
        self.login_btn = QPushButton("Masuk ke Aplikasi")
        self.login_btn.setFixedHeight(40)
        self.login_btn.setCursor(Qt.PointingHandCursor)
        self.login_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppColors.PRIMARY_BUTTON};
                color: #FFFFFF;
                font-size: 13px;
                font-weight: 700;
                border-radius: 8px;
                border: none;
                margin-top: 6px;
            }}
            QPushButton:hover {{
                background-color: {AppColors.PRIMARY_BUTTON_HOVER};
            }}
        """)
        self.login_btn.clicked.connect(self._handle_login)
        card_layout.addWidget(self.login_btn)

        # Quick Demo Account Selectors
        demo_box = QFrame()
        demo_box.setStyleSheet("""
            QFrame {
                background-color: #F7F5F0;
                border: 1px dashed #CBD5E0;
                border-radius: 8px;
                padding: 6px;
            }
            QLabel {
                background: transparent;
                border: none;
            }
        """)
        demo_layout = QVBoxLayout(demo_box)
        demo_layout.setContentsMargins(8, 8, 8, 8)
        demo_layout.setSpacing(6)

        lbl_demo = QLabel("Opsi Cepat Akun Uji Coba:")
        lbl_demo.setWordWrap(True)
        lbl_demo.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {AppColors.TEXT_SECONDARY};")
        demo_layout.addWidget(lbl_demo)

        btn_row = QVBoxLayout()
        btn_row.setSpacing(6)

        btn_quick_admin = QPushButton("Admin (Full Akses)")
        btn_quick_admin.setCursor(Qt.PointingHandCursor)
        btn_quick_admin.setStyleSheet("""
            QPushButton {
                background-color: #E8F5E9;
                color: #2E7D32;
                border: 1px solid #C8E6C9;
                border-radius: 6px;
                font-size: 11px;
                font-weight: 700;
                padding: 6px 10px;
            }
            QPushButton:hover {
                background-color: #C8E6C9;
            }
        """)
        btn_quick_admin.clicked.connect(lambda: self._quick_fill("admin", "admin123"))
        btn_row.addWidget(btn_quick_admin)

        btn_quick_user = QPushButton("User (Akses Terbatas)")
        btn_quick_user.setCursor(Qt.PointingHandCursor)
        btn_quick_user.setStyleSheet("""
            QPushButton {
                background-color: #E3F2FD;
                color: #1565C0;
                border: 1px solid #BBDEFB;
                border-radius: 6px;
                font-size: 11px;
                font-weight: 700;
                padding: 6px 10px;
            }
            QPushButton:hover {
                background-color: #BBDEFB;
            }
        """)
        btn_quick_user.clicked.connect(lambda: self._quick_fill("user", "user123"))
        btn_row.addWidget(btn_quick_user)

        demo_layout.addLayout(btn_row)
        card_layout.addWidget(demo_box)

        main_layout.addWidget(card)

    def _quick_fill(self, u: str, p: str):
        self.username_input.setText(u)
        self.password_input.setText(p)
        self.error_banner.hide()
        self._handle_login()

    def _handle_login(self):
        u = self.username_input.text()
        p = self.password_input.text()
        success, msg, user = auth_manager.login(u, p)
        if success:
            self.accept()
        else:
            self.error_banner.setText(msg)
            self.error_banner.show()
