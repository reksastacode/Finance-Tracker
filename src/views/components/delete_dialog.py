"""
Two-Step Delete Confirmation Dialog for Keuangan Mandiri.
Requires explicit step-1 acknowledgement and step-2 typing 'HAPUS' before deleting records.
"""
import html
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QStackedWidget, QWidget
)
from PySide6.QtCore import Qt
from src.core.constants import AppColors, AppFonts


class DeleteConfirmationDialog(QDialog):
    """Two-step confirmation modal requiring the user to type 'HAPUS'."""

    CONFIRM_TOKEN = "HAPUS"

    def __init__(self, entity_label: str, item_name: str, detail: str = "", parent=None):
        super().__init__(parent)
        self.entity_label = entity_label
        self.item_name = item_name
        self.detail = detail
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(440)
        self.setMinimumHeight(290)
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet(f"font-family: {AppFonts.FAMILY_STACK};")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)

        box = QFrame()
        box.setObjectName("deleteDialogBox")
        box.setStyleSheet(f"""
            QFrame#deleteDialogBox {{
                background-color: #FFFFFF;
                border: 1px solid #FECACA;
                border-radius: 16px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(24, 20, 24, 20)
        box_layout.setSpacing(12)

        self.stack = QStackedWidget()

        # --- Step 1: Initial warning & summary ---
        step1 = QWidget()
        s1_layout = QVBoxLayout(step1)
        s1_layout.setContentsMargins(0, 0, 0, 0)
        s1_layout.setSpacing(10)

        title1 = QLabel(f"KONFIRMASI HAPUS {self.entity_label.upper()}")
        title1.setWordWrap(True)
        title1.setStyleSheet("font-size: 15px; font-weight: 800; color: #B91C1C;")
        s1_layout.addWidget(title1)

        safe_entity = html.escape(self.entity_label.lower())
        safe_name = html.escape(self.item_name)
        safe_detail = html.escape(self.detail) if self.detail else ""

        desc1 = QLabel(
            f"Anda akan menghapus {safe_entity} <b>{safe_name}</b>."
            + (f"<br><span style='color:{AppColors.TEXT_SECONDARY};'>{safe_detail}</span>" if safe_detail else "")
        )
        desc1.setWordWrap(True)
        desc1.setStyleSheet(f"font-size: 12px; color: {AppColors.TEXT_PRIMARY};")
        s1_layout.addWidget(desc1)

        warn1 = QLabel("Langkah 1 dari 2: Data yang dihapus tidak dapat dikembalikan.")
        warn1.setWordWrap(True)
        warn1.setStyleSheet(
            "font-size: 11px; font-weight: 600; color: #991B1B; "
            "background-color: #FEF2F2; border: 1px solid #FECACA; "
            "border-radius: 8px; padding: 8px 10px;"
        )
        s1_layout.addWidget(warn1)
        s1_layout.addStretch()

        btn_row1 = QHBoxLayout()
        btn_row1.setSpacing(10)
        self.btn_cancel_step1 = QPushButton("Batal")
        self.btn_cancel_step1.setFixedHeight(36)
        self.btn_cancel_step1.setCursor(Qt.PointingHandCursor)
        self.btn_cancel_step1.setStyleSheet(f"""
            QPushButton {{
                background-color: #F1F5F9;
                color: {AppColors.TEXT_PRIMARY};
                font-weight: 600;
                border-radius: 8px;
                border: none;
            }}
            QPushButton:hover {{ background-color: #E2E8F0; }}
        """)
        self.btn_cancel_step1.clicked.connect(self.reject)

        self.btn_next_step = QPushButton("Lanjutkan →")
        self.btn_next_step.setFixedHeight(36)
        self.btn_next_step.setCursor(Qt.PointingHandCursor)
        self.btn_next_step.setStyleSheet("""
            QPushButton {
                background-color: #DC2626;
                color: #FFFFFF;
                font-weight: 700;
                border-radius: 8px;
                border: none;
            }
            QPushButton:hover { background-color: #B91C1C; }
        """)
        self.btn_next_step.clicked.connect(self._go_to_step2)

        btn_row1.addWidget(self.btn_cancel_step1, 1)
        btn_row1.addWidget(self.btn_next_step, 1)
        s1_layout.addLayout(btn_row1)

        # --- Step 2: Type HAPUS verification ---
        step2 = QWidget()
        s2_layout = QVBoxLayout(step2)
        s2_layout.setContentsMargins(0, 0, 0, 0)
        s2_layout.setSpacing(10)

        title2 = QLabel("VERIFIKASI AKHIR PENGHAPUSAN")
        title2.setWordWrap(True)
        title2.setStyleSheet("font-size: 15px; font-weight: 800; color: #B91C1C;")
        s2_layout.addWidget(title2)

        desc2 = QLabel(
            f"Langkah 2 dari 2: Ketik <b>{self.CONFIRM_TOKEN}</b> di bawah ini untuk menghapus "
            f"{safe_entity} <b>{safe_name}</b> secara permanen."
        )
        desc2.setWordWrap(True)
        desc2.setStyleSheet(f"font-size: 12px; color: {AppColors.TEXT_PRIMARY};")
        s2_layout.addWidget(desc2)

        self.confirm_input = QLineEdit()
        self.confirm_input.setPlaceholderText(f"Ketik {self.CONFIRM_TOKEN} di sini")
        self.confirm_input.setFixedHeight(38)
        self.confirm_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: #F8FAFC;
                border: 1px solid #FECACA;
                border-radius: 8px;
                padding: 0 12px;
                font-size: 13px;
                font-weight: 700;
                color: {AppColors.TEXT_PRIMARY};
            }}
            QLineEdit:focus {{
                border: 1.5px solid #DC2626;
                background-color: #FFFFFF;
            }}
        """)
        self.confirm_input.textChanged.connect(self._on_confirm_text_changed)
        s2_layout.addWidget(self.confirm_input)
        s2_layout.addStretch()

        btn_row2 = QHBoxLayout()
        btn_row2.setSpacing(10)
        self.btn_back = QPushButton("← Kembali")
        self.btn_back.setFixedHeight(36)
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.setStyleSheet(f"""
            QPushButton {{
                background-color: #F1F5F9;
                color: {AppColors.TEXT_PRIMARY};
                font-weight: 600;
                border-radius: 8px;
                border: none;
            }}
            QPushButton:hover {{ background-color: #E2E8F0; }}
        """)
        self.btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))

        self.btn_confirm_delete = QPushButton("Hapus Permanen")
        self.btn_confirm_delete.setFixedHeight(36)
        self.btn_confirm_delete.setEnabled(False)
        self.btn_confirm_delete.setCursor(Qt.PointingHandCursor)
        self.btn_confirm_delete.setStyleSheet("""
            QPushButton {
                background-color: #DC2626;
                color: #FFFFFF;
                font-weight: 700;
                border-radius: 8px;
                border: none;
            }
            QPushButton:hover:enabled { background-color: #B91C1C; }
            QPushButton:disabled {
                background-color: #FCA5A5;
                color: #FEF2F2;
            }
        """)
        self.btn_confirm_delete.clicked.connect(self._on_confirm_clicked)

        btn_row2.addWidget(self.btn_back, 1)
        btn_row2.addWidget(self.btn_confirm_delete, 1)
        s2_layout.addLayout(btn_row2)

        self.stack.addWidget(step1)
        self.stack.addWidget(step2)
        box_layout.addWidget(self.stack)
        outer.addWidget(box)

    def _go_to_step2(self):
        self.confirm_input.clear()
        self.btn_confirm_delete.setEnabled(False)
        self.stack.setCurrentIndex(1)
        self.confirm_input.setFocus()

    def _on_confirm_text_changed(self, text: str):
        self.btn_confirm_delete.setEnabled(text.strip() == self.CONFIRM_TOKEN)

    def _on_confirm_clicked(self):
        if self.confirm_input.text().strip() == self.CONFIRM_TOKEN:
            self.accept()

    @classmethod
    def confirm(cls, parent, entity_label: str, item_name: str, detail: str = "") -> bool:
        dlg = cls(entity_label=entity_label, item_name=item_name, detail=detail, parent=parent)
        return dlg.exec() == QDialog.Accepted
