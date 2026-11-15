"""
Transaction Input View.
Provides the form for adding income or expense records.
Demonstrates input listeners, live character counter, dynamic dropdown population,
and form lifecycle events.
"""
import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QFrame, QDateEdit, QScrollArea,
    QFileDialog)
from PySide6.QtCore import Qt, QDate, Slot, QSize, QRegularExpression
from PySide6.QtGui import QRegularExpressionValidator
from src.core.constants import AppColors, TransactionType
from src.core.assets import AppIcons, get_svg_icon, create_svg_label
from src.viewmodels.transaction_viewmodel import TransactionViewModel
from src.views.components.header import HeaderWidget
from src.views.components.elided_label import ElidedLabel

class TransactionInputView(QWidget):
    def __init__(self, viewmodel: TransactionViewModel, parent=None):
        super().__init__(parent)
        self.vm = viewmodel
        self._attachment_path = ""
        self._setup_ui()
        self._bind_viewmodel()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(16)

        # 1. Header
        self.header = HeaderWidget("INPUT TRANSAKSI", "Catat pemasukan dan pengeluaran di sini")
        main_layout.addWidget(self.header)

        # 2. Form Card Container (Centered)
        center_container = QWidget()
        center_layout = QHBoxLayout(center_container)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.addStretch()

        form_card = QFrame()
        form_card.setObjectName("transactionFormCard")
        form_card.setProperty("class", "card")
        form_card.setFixedWidth(520)
        form_card.setStyleSheet(f"""
            QFrame#transactionFormCard {{
                background-color: {AppColors.CARD_BG};
                border: 1px solid {AppColors.BORDER_CARD};
                border-radius: 16px;
            }}
            QFrame#transactionFormCard QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        card_layout = QVBoxLayout(form_card)
        card_layout.setContentsMargins(32, 28, 32, 28)
        card_layout.setSpacing(16)

        # Form Title
        form_title = QLabel("FORM TRANSAKSI")
        form_title.setAlignment(Qt.AlignCenter)
        form_title.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {AppColors.TEXT_PRIMARY}; letter-spacing: 1px; background: transparent; border: none;")
        card_layout.addWidget(form_title)
        card_layout.addSpacing(4)

        # Field 1: Jenis Transaksi
        card_layout.addWidget(QLabel("Jenis transaksi", styleSheet="font-size: 12px; font-weight: 600; color: #4A5568; background: transparent; border: none;"))
        self.jenis_combo = QComboBox()
        self.jenis_combo.setIconSize(QSize(18, 18))
        self.jenis_combo.addItem(get_svg_icon(AppIcons.TX_PEMASUKAN, 18, 18), "  Pemasukan", TransactionType.PEMASUKAN)
        self.jenis_combo.addItem(get_svg_icon(AppIcons.TX_PENGELUARAN, 18, 18), "  Pengeluaran", TransactionType.PENGELUARAN)
        self.jenis_combo.setFixedHeight(38)
        card_layout.addWidget(self.jenis_combo)

        # Field 2: Nominal
        card_layout.addWidget(QLabel("Nominal", styleSheet="font-size: 12px; font-weight: 600; color: #4A5568; background: transparent; border: none;"))
        self.nominal_input = QLineEdit()
        self.nominal_input.setPlaceholderText("Rp 0")
        self.nominal_input.setFixedHeight(38)
        # Regex Validator: allow digits and separators
        num_rx = QRegularExpression(r"^(\s*Rp\s*)?[\d\.,\s]*$")
        self.nominal_input.setValidator(QRegularExpressionValidator(num_rx, self))
        card_layout.addWidget(self.nominal_input)

        # Field 3: Pilih Kategori
        card_layout.addWidget(QLabel("Pilih Kategori", styleSheet="font-size: 12px; font-weight: 600; color: #4A5568; background: transparent; border: none;"))
        self.kategori_combo = QComboBox()
        self.kategori_combo.setFixedHeight(38)
        card_layout.addWidget(self.kategori_combo)

        # Field 4: Tanggal
        tgl_hdr = QHBoxLayout()
        tgl_hdr.setSpacing(6)
        tgl_hdr.addWidget(create_svg_label(AppIcons.TX_TANGGAL, 16, 16))
        tgl_hdr.addWidget(QLabel("Tanggal", styleSheet="font-size: 12px; font-weight: 600; color: #4A5568; background: transparent; border: none;"))
        tgl_hdr.addStretch()
        card_layout.addLayout(tgl_hdr)

        self.tanggal_edit = QDateEdit()
        self.tanggal_edit.setCalendarPopup(True)
        self.tanggal_edit.setDate(QDate.currentDate())
        self.tanggal_edit.setDisplayFormat("dd/MM/yyyy")
        self.tanggal_edit.setFixedHeight(38)
        card_layout.addWidget(self.tanggal_edit)

        # Field 5: Keterangan (Opsional) + Counter Label
        keterangan_hdr = QHBoxLayout()
        keterangan_hdr.addWidget(QLabel("Keterangan (opsional)", styleSheet="font-size: 12px; font-weight: 600; color: #4A5568; background: transparent; border: none;"))
        keterangan_hdr.addStretch()
        card_layout.addLayout(keterangan_hdr)

        self.keterangan_input = QLineEdit()
        self.keterangan_input.setPlaceholderText("Tulis keterangan transaksi (opsional)")
        self.keterangan_input.setFixedHeight(38)
        self.keterangan_input.setMaxLength(100)
        card_layout.addWidget(self.keterangan_input)

        counter_layout = QHBoxLayout()
        counter_layout.addStretch()
        self.char_count_lbl = QLabel("0/100")
        self.char_count_lbl.setStyleSheet(f"font-size: 11px; color: {AppColors.TEXT_MUTED}; background: transparent; border: none;")
        counter_layout.addWidget(self.char_count_lbl)
        card_layout.addLayout(counter_layout)

        # Field 6: Lampiran struk (stored encrypted outside the database)
        attach_hdr = QHBoxLayout()
        attach_hdr.setSpacing(6)
        attach_hdr.addWidget(create_svg_label(AppIcons.UTIL_PAPERCLIP, 14, 14))
        attach_hdr.addWidget(QLabel("Lampiran struk (opsional)", styleSheet="font-size: 12px; font-weight: 600; color: #4A5568; background: transparent; border: none;"))
        attach_hdr.addStretch()
        card_layout.addLayout(attach_hdr)

        attach_row = QHBoxLayout()
        attach_row.setSpacing(8)
        self.attach_btn = QPushButton("  Pilih File")
        self.attach_btn.setIcon(get_svg_icon(AppIcons.UTIL_PAPERCLIP, 14, 14, "#4A5568"))
        self.attach_btn.setIconSize(QSize(14, 14))
        self.attach_btn.setCursor(Qt.PointingHandCursor)
        self.attach_btn.setFixedHeight(32)
        self.attach_btn.setStyleSheet("""
            QPushButton {
                background-color: #FAF8F5;
                color: #4A5568;
                border: 1px solid #CBD5E0;
                border-radius: 7px;
                font-size: 11px;
                font-weight: 700;
                padding: 0 12px;
            }
            QPushButton:hover {
                background-color: #EDF2F7;
                border-color: #A0AEC0;
            }
        """)
        self.attach_btn.clicked.connect(self._on_pick_attachment)

        self.attach_lbl = ElidedLabel("Gambar/PDF/TXT, maks. 10 MB")
        self.attach_lbl.setStyleSheet(f"font-size: 10px; color: {AppColors.TEXT_MUTED};")

        self.attach_clear_btn = QPushButton("Hapus")
        self.attach_clear_btn.setCursor(Qt.PointingHandCursor)
        self.attach_clear_btn.setFixedHeight(32)
        self.attach_clear_btn.setVisible(False)
        self.attach_clear_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #C98787;
                border: none;
                font-size: 11px;
                font-weight: 700;
                padding: 0 6px;
            }
            QPushButton:hover {
                color: #A85F5F;
            }
        """)
        self.attach_clear_btn.clicked.connect(self._clear_attachment)

        attach_row.addWidget(self.attach_btn)
        attach_row.addWidget(self.attach_lbl, 1)
        attach_row.addWidget(self.attach_clear_btn)
        card_layout.addLayout(attach_row)

        card_layout.addSpacing(6)

        # Buttons (Batal & Simpan Transaksi)
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(14)

        self.batal_btn = QPushButton("batal")
        self.batal_btn.setCursor(Qt.PointingHandCursor)
        self.batal_btn.setFixedHeight(40)
        self.batal_btn.setStyleSheet("""
            QPushButton {
                background-color: #E2E8F0;
                color: #4A5568;
                border-radius: 8px;
                font-weight: 700;
                border: none;
            }
            QPushButton:hover {
                background-color: #CBD5E0;
            }
        """)
        self.batal_btn.clicked.connect(self.vm.cancel_transaction)

        self.simpan_btn = QPushButton("simpan transaksi")
        self.simpan_btn.setCursor(Qt.PointingHandCursor)
        self.simpan_btn.setFixedHeight(40)
        self.simpan_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppColors.PRIMARY_BUTTON};
                color: #FFFFFF;
                border-radius: 8px;
                font-weight: 700;
                border: none;
            }}
            QPushButton:hover {{
                background-color: {AppColors.PRIMARY_BUTTON_HOVER};
            }}
        """)
        self.simpan_btn.clicked.connect(self._on_simpan_clicked)

        btn_layout.addWidget(self.batal_btn, 1)
        btn_layout.addWidget(self.simpan_btn, 2)
        card_layout.addLayout(btn_layout)

        center_layout.addWidget(form_card)
        center_layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(center_container)
        main_layout.addWidget(scroll, 1)

    def _bind_viewmodel(self):
        # ViewModel Signals -> View Slots
        self.vm.categories_loaded.connect(self._on_categories_loaded)
        self.vm.character_count_changed.connect(self._on_char_count_changed)
        self.vm.formatted_amount_changed.connect(self._on_formatted_amount_changed)
        self.vm.transaction_saved.connect(self._on_transaction_saved)
        self.vm.transaction_cancelled.connect(self._reset_form)

        # UI Events -> ViewModel Slots
        self.jenis_combo.currentIndexChanged.connect(self._on_jenis_changed)
        self.nominal_input.textChanged.connect(self.vm.on_amount_text_changed)
        self.keterangan_input.textChanged.connect(self.vm.on_notes_text_changed)

    def showEvent(self, event):
        super().showEvent(event)
        self._on_jenis_changed()

    def _on_jenis_changed(self):
        curr_data = self.jenis_combo.currentData() or TransactionType.PEMASUKAN
        self.vm.load_categories_for_type(curr_data)

    @Slot(list)
    def _on_categories_loaded(self, categories: list):
        self.kategori_combo.clear()
        for cat in categories:
            self.kategori_combo.addItem(cat)

    @Slot(int, int)
    def _on_char_count_changed(self, current_len: int, max_len: int):
        self.char_count_lbl.setText(f"{current_len}/{max_len}")

    @Slot(str)
    def _on_formatted_amount_changed(self, formatted: str):
        if self.nominal_input.text() != formatted:
            self.nominal_input.blockSignals(True)
            self.nominal_input.setText(formatted)
            self.nominal_input.blockSignals(False)

    def _on_pick_attachment(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Pilih Lampiran Struk",
            "",
            "Lampiran (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.pdf *.txt);;Semua File (*)",
        )
        if not path:
            return
        try:
            from src.storage.attachments import get_attachment_service
            from src.storage.file_store import human_size

            source, size, _mime = get_attachment_service().validate(path)
        except Exception as exc:
            self.vm.notify_toast(str(exc), "warning")
            return

        self._attachment_path = str(source)
        self.attach_lbl.setText(f"{os.path.basename(str(source))} ({human_size(size)})")
        self.attach_lbl.setToolTip(str(source))
        self.attach_lbl.setStyleSheet(f"font-size: 10px; color: {AppColors.TEXT_PRIMARY}; font-weight: 600;")
        self.attach_clear_btn.setVisible(True)

    def _clear_attachment(self):
        self._attachment_path = ""
        self.attach_lbl.setText("Gambar/PDF/TXT, maks. 10 MB")
        self.attach_lbl.setToolTip("")
        self.attach_lbl.setStyleSheet(f"font-size: 10px; color: {AppColors.TEXT_MUTED};")
        self.attach_clear_btn.setVisible(False)

    def _on_simpan_clicked(self):
        tx_type = self.jenis_combo.currentData() or TransactionType.PEMASUKAN
        raw_amt = self.nominal_input.text()
        category = self.kategori_combo.currentText()
        dt_str = self.tanggal_edit.date().toString("dd/MM/yyyy")
        notes = self.keterangan_input.text()

        self.vm.save_transaction(
            tx_type, raw_amt, category, dt_str, notes,
            attachment_path=self._attachment_path,
        )

    @Slot(bool, str)
    def _on_transaction_saved(self, success: bool, message: str):
        if success:
            self._reset_form()

    def _reset_form(self):
        self.nominal_input.blockSignals(True)
        self.nominal_input.setText("")
        self.nominal_input.blockSignals(False)
        self.keterangan_input.setText("")
        self.char_count_lbl.setText("0/100")
        self._clear_attachment()
