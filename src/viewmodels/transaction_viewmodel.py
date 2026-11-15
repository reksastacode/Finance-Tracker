"""
Transaction Input ViewModel.
Manages input events, dynamic category population, live currency formatting,
character counter updates, validation, and submission signals.
"""
from PySide6.QtCore import Signal, Slot
from src.viewmodels.base_viewmodel import BaseViewModel
from src.core.mock_data import mock_store, TransactionType
from src.core.utils import parse_rupiah, format_rupiah, format_short_date
from src.core.validators import validate_amount, validate_date, validate_text_field

class TransactionViewModel(BaseViewModel):
    # Signals for View Binding
    categories_loaded = Signal(list)
    formatted_amount_changed = Signal(str)
    character_count_changed = Signal(int, int)  # (current_count, max_count)
    validation_status_changed = Signal(bool, str)
    transaction_saved = Signal(bool, str)
    transaction_cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_type = TransactionType.PEMASUKAN
        self._current_amount = 0
        self._max_notes_len = 100

    def refresh(self):
        """Reload categories when view is shown or refreshed."""
        self.load_categories_for_type(self._current_type)

    @Slot(str)
    def load_categories_for_type(self, tx_type: str):
        """Loads categories matching selected transaction type."""
        self._current_type = tx_type
        filtered_cats = [
            cat.name for cat in mock_store.categories
            if cat.type == tx_type
        ]
        self.categories_loaded.emit(filtered_cats)

    @Slot(str)
    def on_amount_text_changed(self, raw_text: str):
        """Processes live amount input and formats it to currency."""
        amount = parse_rupiah(raw_text)
        self._current_amount = amount
        if amount > 0:
            formatted = format_rupiah(amount, with_prefix=True)
        else:
            formatted = "Rp 0"
        self.formatted_amount_changed.emit(formatted)
        self._validate_form()

    @Slot(str)
    def on_notes_text_changed(self, text: str):
        """Tracks character count in notes field."""
        curr_len = len(text)
        self.character_count_changed.emit(curr_len, self._max_notes_len)

    def _validate_form(self) -> bool:
        if self._current_amount <= 0:
            self.validation_status_changed.emit(False, "Nominal harus lebih dari 0")
            return False
        self.validation_status_changed.emit(True, "")
        return True

    @Slot(str, str, str, str, str)
    def save_transaction(
        self,
        tx_type: str,
        raw_amount: str,
        category: str,
        tx_date: str,
        notes: str,
        attachment_path: str = "",
    ):
        """Handles submission event of a new transaction with robust input validation."""
        is_valid_amt, amount, amt_err = validate_amount(raw_amount, min_amount=1, max_amount=1_000_000_000_000, field_name="Nominal")
        if not is_valid_amt:
            self.transaction_saved.emit(False, amt_err)
            self.notify_toast(amt_err, "error")
            return

        is_valid_cat, clean_cat, cat_err = validate_text_field(category, "Kategori", min_length=1, max_length=50)
        if not is_valid_cat:
            self.transaction_saved.emit(False, cat_err)
            self.notify_toast(cat_err, "warning")
            return

        date_val = tx_date or format_short_date()
        is_valid_date, clean_date, date_err = validate_date(date_val, "Tanggal Transaksi")
        if not is_valid_date:
            self.transaction_saved.emit(False, date_err)
            self.notify_toast(date_err, "error")
            return

        _, clean_notes, _ = validate_text_field(notes, "Keterangan", max_length=self._max_notes_len, allow_empty=True)

        # Add to mock store (attachment copy + encryption is transactional
        # from the user's point of view: a failed copy removes the new row).
        try:
            mock_store.add_transaction(
                tx_type=tx_type,
                category=clean_cat,
                amount=amount,
                tx_date=clean_date,
                notes=clean_notes,
                attachment_path=attachment_path,
            )
        except Exception as exc:
            self.transaction_saved.emit(False, str(exc))
            self.notify_toast(f"Gagal menyimpan lampiran: {exc}", "error")
            return

        # Notify global bus
        self.notify_data_changed()
        self.notify_toast("Transaksi berhasil disimpan!", "success")
        self.transaction_saved.emit(True, "Transaksi berhasil disimpan!")

    @Slot()
    def cancel_transaction(self):
        """Handles cancel event."""
        self.notify_toast("Transaksi dibatalkan", "error")
        self.transaction_cancelled.emit()
