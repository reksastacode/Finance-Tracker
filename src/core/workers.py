"""
Concurrency & Multi-Threading Engine for Keuangan Mandiri.
Implements the Background Worker Pattern using PySide6 QThread & QRunnable
to offload heavy data processing, bulk generation, and file exporting
away from the Main GUI Thread, completely eliminating UI freeze / 'Not Responding'.
"""
import os
import csv
import math
import time
from datetime import datetime, date
from PySide6.QtCore import QThread, QObject, Signal, Slot, QRunnable, QThreadPool

from src.core.constants import TransactionType
from src.core.logger import get_logger
from src.core.utils import format_rupiah

logger = get_logger("workers")


class WorkerSignals(QObject):
    """Signals for generic runnable workers."""
    started = Signal()
    progress = Signal(int, str)  # (percentage 0-100, status_message)
    finished = Signal(object)    # result payload
    error = Signal(str)          # error message


def format_history_item(tx, running_balance: int, attachments: dict | None = None) -> dict:
    """Formats a single (TransactionModel, running_balance) pair into a UI/export dict."""
    if tx.type == TransactionType.PEMASUKAN:
        nominal_str = format_rupiah(tx.amount)
        color = "#7FAE8A"
    elif tx.type == TransactionType.PENGELUARAN:
        nominal_str = f"-{format_rupiah(tx.amount)}"
        color = "#C98787"
    else:
        nominal_str = format_rupiah(tx.amount)
        color = "#A99ABF"

    attachment = (attachments or {}).get(tx.id)
    attachment_payload = None
    if attachment is not None:
        attachment_payload = {
            "id": attachment.id,
            "stored_name": attachment.stored_name,
            "original_name": attachment.original_name,
            "mime_type": attachment.mime_type,
            "size_bytes": attachment.size_bytes,
        }

    return {
        "id": tx.id,
        "date": tx.date,
        "type": tx.type,
        "category": tx.category,
        "notes": tx.notes,
        "nominal": tx.amount,
        "nominal_formatted": nominal_str,
        "saldo_setelah": format_rupiah(running_balance),
        "color": color,
        "attachment": attachment_payload,
        "created_at": getattr(tx, "created_at", "") or "",
        "updated_at": getattr(tx, "updated_at", "") or "",
    }


def _parse_filter_date(date_str: str, label: str) -> date | None:
    if not date_str or not str(date_str).strip():
        return None
    cleaned = str(date_str).strip()
    try:
        return datetime.strptime(cleaned, "%d/%m/%Y").date()
    except ValueError as exc:
        raise ValueError(f"Format {label} tidak valid: '{cleaned}'. Gunakan DD/MM/YYYY.") from exc


def build_history_payload(
    transactions_snapshot: list,
    filter_type: str,
    filter_category: str,
    start_date: str,
    end_date: str,
    page_size: int = 50,
    current_page: int = 1,
    base_balance: int = 0,
    search_text: str = "",
    attachments_snapshot: dict | None = None,
    progress_callback=None,
    cancelled=None,
    simulate_workload: bool = False,
    cached_chrono_entries: list | None = None,
) -> dict:
    """
    Single source of truth for history filtering, running balances, summaries,
    and pagination.  Both the QThread worker and the synchronous test path call
    this function so their numbers can never diverge.
    """
    # Validate filter dates upfront so malformed bounds are never silently ignored
    start_dt = _parse_filter_date(start_date, "tanggal awal")
    end_dt = _parse_filter_date(end_date, "tanggal akhir")

    attachments = attachments_snapshot or {}
    page_size = max(10, int(page_size))
    current_page = max(1, int(current_page))
    search_lower = (search_text or "").strip().lower()

    date_cache: dict[str, date | None] = {}

    def _get_tx_date(d_str: str) -> date | None:
        if d_str not in date_cache:
            try:
                date_cache[d_str] = datetime.strptime(d_str, "%d/%m/%Y").date() if d_str else None
            except ValueError:
                date_cache[d_str] = None
        return date_cache[d_str]

    if cached_chrono_entries is not None:
        chrono_entries = cached_chrono_entries
        total_raw = len(chrono_entries)
        if progress_callback:
            progress_callback(40, f"Menggunakan cache saldo {total_raw:,} transaksi...")
    else:
        transactions = list(transactions_snapshot)
        total_raw = len(transactions)

        if progress_callback:
            progress_callback(10, f"Memuat {total_raw:,} data transaksi di background thread...")
        if simulate_workload and total_raw < 500:
            time.sleep(0.06)
        if cancelled and cancelled():
            return {}

        # Sort chronologically (oldest to newest) with stable tie-breakers
        indexed = []
        for idx, tx in enumerate(transactions):
            if cancelled and cancelled():
                return {}
            parsed = _get_tx_date(tx.date) or date.min
            indexed.append((parsed, getattr(tx, "created_at", "") or "", -idx, tx))
        indexed.sort(key=lambda entry: (entry[0], entry[1], entry[2]))

        # 1. Running balance chronologically (oldest to newest), storing lightweight (tx, balance)
        running_balance = int(base_balance or 0)
        chrono_entries = []
        step_interval = max(1, total_raw // 5)
        for idx, (_, _, _, tx) in enumerate(indexed):
            if cancelled and cancelled():
                return {}
            if tx.type == TransactionType.PEMASUKAN:
                running_balance += tx.amount
            else:
                running_balance -= tx.amount
            chrono_entries.append((tx, running_balance))

            if progress_callback and (idx + 1) % step_interval == 0:
                pct = 15 + int((idx / max(1, total_raw)) * 25)
                progress_callback(pct, f"Menghitung saldo berjalan ({idx + 1}/{total_raw})...")

    if progress_callback:
        progress_callback(45, "Menerapkan kriteria filter...")
    if simulate_workload and total_raw < 500:
        time.sleep(0.06)

    # 2. Filter in newest-first order without allocating per-transaction dicts
    matched_refs = []
    total_pemasukan = 0
    total_pengeluaran = 0

    for tx, bal in reversed(chrono_entries):
        if cancelled and cancelled():
            return {}
        if filter_type != "Semua" and tx.type != filter_type:
            continue
        if filter_category != "Semua" and tx.category != filter_category:
            continue
        if search_lower:
            haystack = f"{tx.notes} {tx.category}".lower()
            if search_lower not in haystack:
                continue
        if start_dt or end_dt:
            tx_dt = _get_tx_date(tx.date)
            if tx_dt is None:
                continue
            if start_dt and tx_dt < start_dt:
                continue
            if end_dt and tx_dt > end_dt:
                continue

        matched_refs.append((tx, bal))
        if tx.type == TransactionType.PEMASUKAN:
            total_pemasukan += tx.amount
        elif tx.type == TransactionType.PENGELUARAN:
            total_pengeluaran += tx.amount

    if progress_callback:
        progress_callback(70, "Mengagregasi metrik ringkasan...")

    # 3. Summary metrics (accurate even for an empty result set)
    saldo_bersih = total_pemasukan - total_pengeluaran
    total_items = len(matched_refs)

    summary = {
        "total_pemasukan": format_rupiah(total_pemasukan),
        "total_pengeluaran": format_rupiah(total_pengeluaran),
        "saldo_bersih": format_rupiah(saldo_bersih),
        "jumlah_transaksi": str(total_items),
    }

    # 4. Virtual window pagination: format ONLY the active page's records
    total_pages = max(1, math.ceil(total_items / page_size))
    target_page = max(1, min(current_page, total_pages))
    start_idx = (target_page - 1) * page_size
    end_idx = min(start_idx + page_size, total_items)
    page_items = [
        format_history_item(tx, bal, attachments)
        for tx, bal in matched_refs[start_idx:end_idx]
    ]

    pagination_info = {
        "current_page": target_page,
        "total_pages": total_pages,
        "total_records": total_items,
        "start_index": start_idx + 1 if total_items > 0 else 0,
        "end_index": end_idx,
        "has_prev": target_page > 1,
        "has_next": target_page < total_pages,
    }

    if progress_callback:
        progress_callback(100, "Pemrosesan selesai.")

    return {
        "filtered_refs": matched_refs,
        "chrono_entries": chrono_entries,
        "page_items": page_items,
        "summary": summary,
        "pagination_info": pagination_info,
        "total_count": total_items,
    }


class GenericWorker(QRunnable):
    """
    Reusable worker runnable to execute any callable function in a QThreadPool background thread.
    """
    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        self.signals.started.emit()
        try:
            # Inject progress callback if requested
            if "progress_callback" in self.kwargs:
                self.kwargs["progress_callback"] = self.signals.progress.emit
            result = self.fn(*self.args, **self.kwargs)
            self.signals.finished.emit(result)
        except Exception as e:
            self.signals.error.emit(str(e))


class FilterTransactionsWorker(QThread):
    """
    Dedicated Background Worker Thread for heavy transaction filtering,
    chronological running balance calculations, summary aggregations,
    and virtual window pagination.
    
    CRITICAL ARCHITECTURAL RULE:
    This worker operates strictly on plain Python data structures.
    It never touches or allocates QWidget or QPixmap objects, ensuring
    100% thread safety and preserving icon symmetry on the GUI Main Thread.
    """
    progress = Signal(int, str)
    result_ready = Signal(dict)
    error = Signal(str)

    def __init__(
        self,
        transactions_snapshot: list,
        filter_type: str,
        filter_category: str,
        start_date: str,
        end_date: str,
        page_size: int = 50,
        current_page: int = 1,
        simulate_workload: bool = False,
        base_balance: int = 0,
        search_text: str = "",
        attachments_snapshot: dict | None = None,
        cached_chrono_entries: list | None = None,
        parent=None
    ):
        super().__init__(parent)
        self.transactions = list(transactions_snapshot)
        self.filter_type = filter_type
        self.filter_category = filter_category
        self.start_date = start_date
        self.end_date = end_date
        self.page_size = max(10, page_size)
        self.current_page = current_page
        self.simulate_workload = simulate_workload
        self.base_balance = base_balance
        self.search_text = search_text
        self.attachments = dict(attachments_snapshot or {})
        self.cached_chrono_entries = cached_chrono_entries
        self._is_cancelled = False

    def cancel(self):
        """Signals the worker to abort early if a new filter request arrives."""
        self._is_cancelled = True

    def run(self):
        try:
            payload = build_history_payload(
                transactions_snapshot=self.transactions,
                filter_type=self.filter_type,
                filter_category=self.filter_category,
                start_date=self.start_date,
                end_date=self.end_date,
                page_size=self.page_size,
                current_page=self.current_page,
                base_balance=self.base_balance,
                search_text=self.search_text,
                attachments_snapshot=self.attachments,
                progress_callback=self.progress.emit,
                cancelled=lambda: self._is_cancelled,
                simulate_workload=self.simulate_workload,
                cached_chrono_entries=self.cached_chrono_entries,
            )
            if payload:
                self.result_ready.emit(payload)
        except Exception as e:
            logger.warning(f"FilterTransactionsWorker error: {e}")
            self.error.emit(str(e))


class BulkDataGeneratorWorker(QThread):
    """
    Background Worker Thread that generates thousands of mock transactions
    without blocking the Main Thread's event loop.
    Demonstrates active UI responsiveness during heavy workload injection.
    """
    progress = Signal(int, str)
    finished = Signal(list)
    error = Signal(str)

    def __init__(self, count: int = 5000, parent=None):
        super().__init__(parent)
        self.count = count

    def run(self):
        try:
            from src.core.mock_data import TransactionModel, TransactionType
            
            self.progress.emit(5, f"Memulai pembuatan {self.count:,} data transaksi...")
            generated = []
            chunk_size = max(50, self.count // 20)

            for i in range(self.count):
                t_type = TransactionType.PEMASUKAN if i % 2 == 0 else TransactionType.PENGELUARAN
                cat = "Gaji" if t_type == TransactionType.PEMASUKAN else ("Makan" if i % 3 == 0 else "Transport")
                amount = 25000 + ((i % 100) * 1500)
                
                day = (i % 28) + 1
                month = ((i // 28) % 12) + 1
                date_str = f"{day:02d}/{month:02d}/2026"

                generated.append(TransactionModel(
                    id=f"bulk_tx_{i+1}",
                    type=t_type,
                    category=cat,
                    amount=amount,
                    date=date_str,
                    notes=f"Transaksi simulasi #{i+1} via Background Worker"
                ))

                if (i + 1) % chunk_size == 0 or (i + 1) == self.count:
                    pct = int(((i + 1) / self.count) * 95)
                    self.progress.emit(pct, f"Menghasilkan data transaksi: {i + 1:,} / {self.count:,}...")
                    # Brief sleep to allow visible GUI updates and event loop breathing
                    time.sleep(0.02)

            self.progress.emit(100, f"Selesai menghasilkan {self.count:,} data!")
            self.finished.emit(generated)

        except Exception as e:
            self.error.emit(str(e))


class ExportReportWorker(QThread):
    """
    Background Worker Thread that exports transaction records into a CSV file.
    Prevents file I/O lockup on the Main Thread.
    """
    progress = Signal(int, str)
    finished = Signal(str)  # output file path
    error = Signal(str)

    def __init__(self, file_path: str, items: list, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.items = items

    def run(self):
        try:
            total = len(self.items)
            self.progress.emit(5, f"Mempersiapkan ekspor {total:,} baris...")

            with open(self.file_path, mode="w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                # Header
                writer.writerow(["ID", "Tanggal", "Jenis", "Kategori", "Keterangan", "Nominal", "Saldo Setelah"])

                step = max(1, total // 20)
                for idx, entry in enumerate(self.items):
                    if isinstance(entry, dict):
                        item = entry
                    else:
                        tx, bal = entry
                        item = format_history_item(tx, bal)
                    writer.writerow([
                        item.get("id", ""),
                        item.get("date", ""),
                        item.get("type", ""),
                        item.get("category", ""),
                        item.get("notes", ""),
                        item.get("nominal_formatted", ""),
                        item.get("saldo_setelah", "")
                    ])

                    if (idx + 1) % step == 0 or (idx + 1) == total:
                        pct = int(((idx + 1) / total) * 95)
                        self.progress.emit(pct, f"Menulis baris {idx + 1:,} dari {total:,} ke file...")
                        time.sleep(0.01)

            self.progress.emit(100, "Ekspor CSV berhasil!")
            self.finished.emit(self.file_path)

        except Exception as e:
            self.error.emit(str(e))


class AutoBackupWorker(QThread):
    """
    Background worker that checks and creates automatic backup if due,
    without stalling or freezing the UI.
    """
    backup_completed = Signal(str)
    error = Signal(str)

    def run(self):
        try:
            from src.storage.backup import get_backup_manager

            path = get_backup_manager().run_auto_backup_if_due()
            if path:
                self.backup_completed.emit(path.name)
        except Exception as exc:
            self.error.emit(str(exc))
