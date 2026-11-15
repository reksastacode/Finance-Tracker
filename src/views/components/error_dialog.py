"""
Global Graceful Error Dialog.
Displays user-friendly crash and exception details with expandable technical traceback.
"""
import traceback
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextEdit,
    QApplication, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QClipboard
from src.core.constants import AppColors, AppFonts

class GlobalErrorDialog(QDialog):
    def __init__(self, exc_type, exc_value, exc_tb, parent=None):
        super().__init__(parent)
        self.exc_type = exc_type
        self.exc_value = exc_value
        self.exc_tb = exc_tb
        self.setWindowTitle("Terjadi Kesalahan Sistem")
        self.setWindowFlags(Qt.Dialog | Qt.WindowTitleHint | Qt.WindowCloseButtonHint)
        self.setMinimumWidth(520)
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet(f"""
            QDialog {{
                background-color: #FFFFFF;
                font-family: {AppFonts.FAMILY_STACK};
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header with error icon
        hdr_layout = QHBoxLayout()
        hdr_layout.setSpacing(12)

        icon_frame = QFrame()
        icon_frame.setFixedSize(42, 42)
        icon_frame.setStyleSheet("""
            QFrame {
                background-color: #FFEBEE;
                border-radius: 21px;
                border: none;
            }
        """)
        icon_layout = QVBoxLayout(icon_frame)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        lbl_icon = QLabel("!")
        lbl_icon.setAlignment(Qt.AlignCenter)
        lbl_icon.setStyleSheet("color: #E53935; font-size: 22px; font-weight: 900; background: transparent;")
        icon_layout.addWidget(lbl_icon)
        hdr_layout.addWidget(icon_frame)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(4)
        title_lbl = QLabel("Terjadi Kendala Teknis")
        title_lbl.setStyleSheet(f"font-size: 16px; font-weight: 800; color: {AppColors.TEXT_PRIMARY};")
        sub_lbl = QLabel("Aplikasi mengalami error tak terduga. Data Anda tetap tersimpan aman di database.")
        sub_lbl.setWordWrap(True)
        sub_lbl.setStyleSheet(f"font-size: 12px; color: {AppColors.TEXT_SECONDARY};")
        text_layout.addWidget(title_lbl)
        text_layout.addWidget(sub_lbl)
        hdr_layout.addLayout(text_layout)
        layout.addLayout(hdr_layout)

        # Summary box
        summary_box = QFrame()
        summary_box.setStyleSheet("""
            QFrame {
                background-color: #F8FAFC;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                padding: 8px;
            }
        """)
        sb_layout = QVBoxLayout(summary_box)
        sb_layout.setContentsMargins(10, 8, 10, 8)
        err_msg = f"{self.exc_type.__name__ if hasattr(self.exc_type, '__name__') else 'Error'}: {self.exc_value}"
        err_summary = QLabel(err_msg)
        err_summary.setWordWrap(True)
        err_summary.setStyleSheet("font-size: 12px; font-weight: 700; color: #C53030; background: transparent;")
        sb_layout.addWidget(err_summary)
        layout.addWidget(summary_box)

        # Technical details (collapsible)
        self.toggle_btn = QPushButton("▸ Tampilkan Detail Teknis (Traceback)")
        self.toggle_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                text-align: left;
                color: #4A5568;
                font-size: 11px;
                font-weight: 600;
                padding: 4px 0;
            }
            QPushButton:hover {
                color: #2D3748;
                text-decoration: underline;
            }
        """)
        self.toggle_btn.clicked.connect(self._toggle_details)
        layout.addWidget(self.toggle_btn)

        self.details_edit = QTextEdit()
        self.details_edit.setReadOnly(True)
        self.details_edit.setFixedHeight(140)
        formatted_tb = "".join(traceback.format_exception(self.exc_type, self.exc_value, self.exc_tb))
        self.details_edit.setText(formatted_tb)
        self.details_edit.setStyleSheet("""
            QTextEdit {
                background-color: #1A202C;
                color: #A0AEC0;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 11px;
                border-radius: 6px;
                border: 1px solid #CBD5E0;
                padding: 8px;
            }
        """)
        self.details_edit.hide()
        layout.addWidget(self.details_edit)

        # Action Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        copy_btn = QPushButton("Salin Log Error")
        copy_btn.setCursor(Qt.PointingHandCursor)
        copy_btn.setStyleSheet("""
            QPushButton {
                background-color: #EDF2F7;
                color: #4A5568;
                border-radius: 8px;
                padding: 8px 14px;
                font-size: 12px;
                font-weight: 600;
                border: none;
            }
            QPushButton:hover {
                background-color: #E2E8F0;
            }
        """)
        copy_btn.clicked.connect(self._copy_to_clipboard)
        btn_layout.addWidget(copy_btn)

        btn_layout.addStretch()

        quit_btn = QPushButton("Tutup Aplikasi")
        quit_btn.setCursor(Qt.PointingHandCursor)
        quit_btn.setStyleSheet("""
            QPushButton {
                background-color: #FED7D7;
                color: #9B2C2C;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 12px;
                font-weight: 700;
                border: none;
            }
            QPushButton:hover {
                background-color: #FEB2B2;
            }
        """)
        quit_btn.clicked.connect(QApplication.instance().quit)
        btn_layout.addWidget(quit_btn)

        continue_btn = QPushButton("Lanjutkan")
        continue_btn.setCursor(Qt.PointingHandCursor)
        continue_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppColors.PRIMARY_BUTTON};
                color: #FFFFFF;
                border-radius: 8px;
                padding: 8px 18px;
                font-size: 12px;
                font-weight: 700;
                border: none;
            }}
            QPushButton:hover {{
                background-color: {AppColors.PRIMARY_BUTTON_HOVER};
            }}
        """)
        continue_btn.clicked.connect(self.accept)
        btn_layout.addWidget(continue_btn)

        layout.addLayout(btn_layout)

    def _toggle_details(self):
        if self.details_edit.isVisible():
            self.details_edit.hide()
            self.toggle_btn.setText("▸ Tampilkan Detail Teknis (Traceback)")
            self.adjustSize()
        else:
            self.details_edit.show()
            self.toggle_btn.setText("▾ Sembunyikan Detail Teknis")

    def _copy_to_clipboard(self):
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(self.details_edit.toPlainText(), QClipboard.Clipboard)
            self.toggle_btn.setText("✓ Log error berhasil disalin!")
