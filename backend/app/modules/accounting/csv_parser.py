from __future__ import annotations

import csv
import hashlib
import io
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.core.money import parse_decimal_amount
from app.modules.accounting.schemas import ImportRowError

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y")


@dataclass(frozen=True)
class ParsedTransactionRow:
    row_number: int
    transaction_date: date
    amount: Decimal
    description: str
    source_ref: str
    suggested_category: str | None = None


def parse_date(raw: str) -> date:
    cleaned = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unsupported date format '{cleaned}' (use YYYY-MM-DD or DD/MM/YYYY)")


def _compute_fallback_ref(tx_date: date, amount: Decimal, description: str) -> str:
    payload = f"{tx_date.isoformat()}|{amount:.2f}|{description.strip().lower()}".encode()
    return "hash_" + hashlib.sha256(payload).hexdigest()[:20]


def parse_bank_csv(csv_content: str) -> tuple[list[ParsedTransactionRow], list[ImportRowError]]:
    """Parse bank statement CSV using Decimal arithmetic and row-level validation."""
    rows: list[ParsedTransactionRow] = []
    errors: list[ImportRowError] = []

    reader = csv.DictReader(io.StringIO(csv_content.lstrip("\ufeff").strip()), strict=True)
    try:
        headers = reader.fieldnames
    except csv.Error as exc:
        return [], [ImportRowError(row_number=1, field="header", message=str(exc))]
    if not headers:
        return [], [
            ImportRowError(row_number=1, field="header", message="CSV header row is missing")
        ]

    normalized_headers = {h.strip().lower(): h for h in headers if h}
    if len(normalized_headers) != len(headers):
        return [], [
            ImportRowError(row_number=1, field="header", message="Duplicate or empty column name")
        ]
    date_col = normalized_headers.get("date") or normalized_headers.get("transaction_date")
    amount_col = normalized_headers.get("amount")
    desc_col = normalized_headers.get("description") or normalized_headers.get("narration")
    ref_col = normalized_headers.get("source_ref") or normalized_headers.get("reference")
    cat_col = normalized_headers.get("category")

    if not date_col or not amount_col or not desc_col:
        return [], [
            ImportRowError(
                row_number=1,
                field="header",
                message="CSV must include date (or transaction_date), amount, and description columns",
            )
        ]

    occurrences: dict[str, int] = {}
    while True:
        idx = reader.line_num + 1
        try:
            raw_row = next(reader)
        except StopIteration:
            break
        except csv.Error as exc:
            errors.append(ImportRowError(row_number=idx, field="row", message=str(exc)))
            break
        if None in raw_row:
            errors.append(ImportRowError(row_number=idx, field="row", message="Extra CSV column"))
            continue
        raw_date = (raw_row.get(date_col) or "").strip()
        raw_amount = (raw_row.get(amount_col) or "").strip()
        raw_desc = (raw_row.get(desc_col) or "").strip()
        raw_ref = (raw_row.get(ref_col) or "").strip() if ref_col else ""
        raw_cat = (raw_row.get(cat_col) or "").strip() if cat_col else ""

        try:
            tx_date = parse_date(raw_date)
        except ValueError as exc:
            errors.append(ImportRowError(row_number=idx, field="date", message=str(exc)))
            continue

        try:
            amount = parse_decimal_amount(raw_amount)
        except ValueError as exc:
            errors.append(ImportRowError(row_number=idx, field="amount", message=str(exc)))
            continue

        if not raw_desc:
            errors.append(
                ImportRowError(
                    row_number=idx, field="description", message="Description is required"
                )
            )
            continue

        if len(raw_ref) > 128:
            errors.append(
                ImportRowError(
                    row_number=idx, field="source_ref", message="Reference exceeds 128 characters"
                )
            )
            continue
        source_ref = raw_ref
        if not source_ref:
            base_ref = _compute_fallback_ref(tx_date, amount, raw_desc)
            occurrence = occurrences.get(base_ref, 0) + 1
            occurrences[base_ref] = occurrence
            source_ref = base_ref if occurrence == 1 else f"{base_ref}_{occurrence}"
        rows.append(
            ParsedTransactionRow(
                row_number=idx,
                transaction_date=tx_date,
                amount=amount,
                description=raw_desc,
                source_ref=source_ref,
                suggested_category=raw_cat or None,
            )
        )

    return rows, errors
