"""
PIN Verification Dialog for Keuangan Mandiri.
Used when user enables optional PIN security protection in Settings.
"""
import hashlib
import secrets
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QFrame, QApplication
)
from PySide6.QtCore import Qt, QRegularExpression
from PySide6.QtGui import QRegularExpressionValidator
from src.core.constants import AppColors, AppFonts


def hash_pin(pin: str, salt: str = None) -> tuple[str, str]:
    """Hashes PIN with PBKDF2-HMAC-SHA256."""
    if not salt:
        salt = secrets.token_hex(16)
    pin_hash = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 100_000).hex()
    return pin_hash, salt


def verify_pin(candidate_pin: str, stored_hash: str, salt: str) -> bool:
    """Verifies candidate PIN against stored hash in constant time."""
    calc_hash = hashlib.pbkdf2_hmac("sha256", candidate_pin.encode(), salt.encode(), 100_000).hex()
    return secrets.compare_digest(calc_hash, stored_hash)


class PinDialog(QDialog):
    """Minimal, modern 4-6 digit numeric PIN verification dialog."""

    def __init__(self, stored_hash: str, salt: str, parent=None):
        super().__init__(parent)
        self.stored_hash = stored_hash
        self.salt = salt
        self.setWindowTitle("Keamanan PIN")
        self.setFixedWidth(400)
        self.setMinimumHeight(260)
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

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background-color: #FFFFFF;
                border-radius: 14px;
                border: 1px solid {AppColors.BORDER_CARD};
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(20, 20, 20, 20)
        c_layout.setSpacing(10)

        title = QLabel("Masukkan PIN Keamanan")
        title.setWordWrap(True)
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {AppColors.TEXT_PRIMARY};")
        c_layout.addWidget(title)

        sub = QLabel("Aplikasi dikunci dengan proteksi PIN pribadi.")
        sub.setWordWrap(True)
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet(f"font-size: 11px; color: {AppColors.TEXT_SECONDARY};")
        c_layout.addWidget(sub)

        self.err_lbl = QLabel("")
        self.err_lbl.setWordWrap(True)
        self.err_lbl.setAlignment(Qt.AlignCenter)
        self.err_lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #DC2626;")
        self.err_lbl.hide()
        c_layout.addWidget(self.err_lbl)

        self.pin_input = QLineEdit()
        self.pin_input.setEchoMode(QLineEdit.Password)
        self.pin_input.setAlignment(Qt.AlignCenter)
        self.pin_input.setMaxLength(6)
        self.pin_input.setPlaceholderText("• • • •")
        self.pin_input.setFixedHeight(38)
        self.pin_input.setValidator(QRegularExpressionValidator(QRegularExpression(r"^\d{4,6}$"), self))
        self.pin_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: #F8FAFC;
                border: 1px solid {AppColors.BORDER_LIGHT};
                border-radius: 8px;
                font-size: 18px;
                letter-spacing: 4px;
                font-weight: bold;
                color: {AppColors.TEXT_PRIMARY};
            }}
            QLineEdit:focus {{
                border: 1px solid {AppColors.PRIMARY_BUTTON};
                background-color: #FFFFFF;
            }}
        """)
        self.pin_input.returnPressed.connect(self._verify_and_unlock)
        c_layout.addWidget(self.pin_input)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        cancel_btn = QPushButton("Keluar")
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #F1F5F9;
                color: #64748B;
                border-radius: 8px;
                padding: 8px 16px;
                font-weight: 700;
                border: none;
            }
            QPushButton:hover {
                background-color: #E2E8F0;
            }
        """)
        cancel_btn.clicked.connect(self.reject)

        unlock_btn = QPushButton("Buka Aplikasi")
        unlock_btn.setCursor(Qt.PointingHandCursor)
        unlock_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppColors.PRIMARY_BUTTON};
                color: #FFFFFF;
                border-radius: 8px;
                padding: 8px 18px;
                font-weight: 700;
                border: none;
            }}
            QPushButton:hover {{
                background-color: {AppColors.PRIMARY_BUTTON_HOVER};
            }}
        """)
        unlock_btn.clicked.connect(self._verify_and_unlock)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(unlock_btn)
        c_layout.addLayout(btn_row)

        layout.addWidget(card)

    def _verify_and_unlock(self):
        candidate = self.pin_input.text().strip()
        if not candidate:
            self.err_lbl.setText("PIN tidak boleh kosong.")
            self.err_lbl.show()
            return

        if verify_pin(candidate, self.stored_hash, self.salt):
            self.accept()
        else:
            self.err_lbl.setText("PIN salah! Silakan coba lagi.")
            self.err_lbl.show()
            self.pin_input.clear()
            self.pin_input.setFocus()
