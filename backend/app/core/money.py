import re
from decimal import Decimal, InvalidOperation


def parse_decimal_amount(raw: str) -> Decimal:
    cleaned = raw.strip().removeprefix("INR").removeprefix("\u20b9").strip()
    if "," in cleaned:
        grouped = (
            r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]+)?"
        )
        if not re.fullmatch(grouped, cleaned):
            raise ValueError("Invalid digit grouping")
        cleaned = cleaned.replace(",", "")
    if not cleaned:
        raise ValueError("Amount is empty")
    try:
        value = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid monetary amount '{raw}'") from exc
    if not value.is_finite():
        raise ValueError("Monetary amount must be finite")
    if value.copy_abs() >= Decimal(1000000000000):
        raise ValueError("Amount exceeds the supported NUMERIC(14,2) range")
    rounded = value.quantize(Decimal("0.01"))
    if rounded != value:
        raise ValueError("Amount must be specified to the nearest paise")
    return rounded
