"""
Input Validation and Sanitization Module.
Provides centralized validation rules for amounts, dates, text inputs, and business rules.
"""
import re
from datetime import datetime
from typing import Tuple, Optional, List

# Regex to strip unwanted control characters while preserving alphanumeric and punctuation
DANGEROUS_CHARS_REGEX = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]")

class ValidationError(Exception):
    """Custom exception raised when an input fails business or security validation."""
    pass


def sanitize_text(text: Optional[str]) -> str:
    """Removes leading/trailing whitespaces and strips non-printable control characters."""
    if not text:
        return ""
    cleaned = DANGEROUS_CHARS_REGEX.sub("", str(text))
    return cleaned.strip()


def validate_amount(
    raw_amount: any,
    min_amount: int = 1,
    max_amount: int = 1_000_000_000_000,
    field_name: str = "Nominal"
) -> Tuple[bool, int, str]:
    """
    Validates currency/amount input.
    Returns (is_valid, parsed_integer_amount, error_message).
    """
    if raw_amount is None:
        return False, 0, f"{field_name} tidak boleh kosong."

    if isinstance(raw_amount, (int, float)):
        amount = int(raw_amount)
    else:
        # Strip currency symbols like 'Rp', '.', ',', and spaces
        cleaned = re.sub(r"[^\d]", "", str(raw_amount))
        if not cleaned:
            return False, 0, f"{field_name} harus berupa angka valid."
        try:
            amount = int(cleaned)
        except ValueError:
            return False, 0, f"{field_name} tidak dapat dikonversi ke angka."

    if amount < min_amount:
        return False, amount, f"{field_name} harus lebih dari atau sama dengan Rp {min_amount:,}."

    if amount > max_amount:
        return False, amount, f"{field_name} melebihi batas maksimum (Rp {max_amount:,})."

    return True, amount, ""


def validate_date(date_str: str, field_name: str = "Tanggal") -> Tuple[bool, str, str]:
    """
    Validates date string in 'DD/MM/YYYY' format.
    Returns (is_valid, normalized_date_str, error_message).
    """
    cleaned = sanitize_text(date_str)
    if not cleaned:
        return False, "", f"{field_name} tidak boleh kosong."

    try:
        dt = datetime.strptime(cleaned, "%d/%m/%Y")
    except ValueError:
        return False, "", f"Format {field_name} harus DD/MM/YYYY (contoh: 25/12/2026)."

    if dt.year < 2000 or dt.year > 2100:
        return False, "", f"Tahun pada {field_name} harus antara 2000 dan 2100."

    return True, cleaned, ""


def validate_text_field(
    text: str,
    field_name: str = "Input",
    min_length: int = 1,
    max_length: int = 100,
    allow_empty: bool = False
) -> Tuple[bool, str, str]:
    """
    Validates general text fields (notes, category name, target name).
    Returns (is_valid, sanitized_text, error_message).
    """
    cleaned = sanitize_text(text)

    if not cleaned:
        if allow_empty:
            return True, "", ""
        return False, "", f"{field_name} tidak boleh kosong."

    if len(cleaned) < min_length:
        return False, cleaned, f"{field_name} minimal harus {min_length} karakter."

    if len(cleaned) > max_length:
        return False, cleaned, f"{field_name} melebihi batas {max_length} karakter."

    return True, cleaned, ""


def validate_target_allocation(
    amount: int,
    current_balance: int,
    collected_amount: int,
    target_amount: int
) -> Tuple[bool, str]:
    """
    Validates fund allocation into savings target.
    Ensures allocation does not exceed current balance or remaining target deficit.
    """
    if amount <= 0:
        return False, "Nominal pengisian harus lebih dari Rp 0."

    if amount > current_balance:
        return False, f"Saldo tidak mencukupi (Saldo tersedia: Rp {current_balance:,})."

    remaining_deficit = target_amount - collected_amount
    if remaining_deficit > 0 and amount > remaining_deficit:
        return False, f"Nominal melebihi sisa target (Sisa target: Rp {remaining_deficit:,})."

    return True, ""
