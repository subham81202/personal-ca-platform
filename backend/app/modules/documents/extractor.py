from __future__ import annotations

import io
import re
from dataclasses import dataclass
from decimal import Decimal

from app.core.money import parse_decimal_amount

LOW_CONFIDENCE_THRESHOLD = Decimal("0.8500")

# Treat document text strictly as untrusted data; detect prompt-injection markers
PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt", re.IGNORECASE),
    re.compile(r"override\s+tax\s+rule", re.IGNORECASE),
)


@dataclass(frozen=True)
class ExtractedCandidate:
    field_name: str
    field_value: str
    confidence: Decimal
    page_number: int


def _extract_pages_text(raw_bytes: bytes, content_type: str) -> list[tuple[int, str]]:
    if content_type.startswith("image/"):
        return []  # Image OCR needs a separate adapter.
    if content_type == "application/pdf" and raw_bytes.startswith(b"%PDF-"):
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError

        try:
            reader = PdfReader(io.BytesIO(raw_bytes))
            return [(idx, page.extract_text() or "") for idx, page in enumerate(reader.pages, 1)]
        except (PyPdfError, ValueError, KeyError, IndexError, TypeError, OverflowError):
            return []
    # Historical synthetic PDF fixtures contain plain text with form-feed page breaks.
    decoded = raw_bytes.decode("utf-8", errors="ignore")
    parts = decoded.split("\f") if "\f" in decoded else [decoded]
    return [(idx, part) for idx, part in enumerate(parts, start=1)]


def classify_document(full_text: str, declared_type: str) -> str:
    lowered = full_text.lower()
    if "form no. 16" in lowered or "form 16" in lowered or "gross salary" in lowered:
        return "form16"
    if "interest certificate" in lowered or "savings bank interest" in lowered:
        return "interest_certificate"
    if "80d" in lowered or "health insurance" in lowered:
        return "health_insurance_80d"
    if "80c" in lowered or "ppf" in lowered or "elss" in lowered:
        return "investment_proof_80c"
    return declared_type


def _parse_money_str(raw: str) -> str | None:
    try:
        val = parse_decimal_amount(raw)
    except ValueError:
        return None
    return f"{val:.2f}" if val >= 0 else None


FIELD_PATTERNS: tuple[tuple[str, re.Pattern[str], Decimal, bool], ...] = (
    (
        "employer_tan",
        re.compile(r"TAN\s*(?:of\s*Deductor)?\s*[:\-]\s*([A-Z]{4}[0-9]{5}[A-Z])", re.IGNORECASE),
        Decimal("0.9400"),
        False,
    ),
    (
        "tax_period",
        re.compile(r"(?:Tax\s*Year|Financial\s*Year|FY)\s*[:\-]\s*([0-9]{4}\s*[\-–]\s*[0-9]{2,4})", re.IGNORECASE),
        Decimal("0.9300"),
        False,
    ),
    (
        "gross_salary",
        re.compile(r"Gross\s*Salary\s*[:\-]\s*(?:Rs\.?|INR|₹)?\s*([0-9,]+(?:\.[0-9]+)?)", re.IGNORECASE),
        Decimal("0.9200"),
        True,
    ),
    (
        "standard_deduction",
        re.compile(r"Standard\s*Deduction\s*[:\-]\s*(?:Rs\.?|INR|₹)?\s*([0-9,]+(?:\.[0-9]+)?)", re.IGNORECASE),
        Decimal("0.9100"),
        True,
    ),
    (
        "tds_deducted",
        re.compile(r"(?:Total\s*TDS|Tax\s*Deducted\s*at\s*Source)\s*[:\-]\s*(?:Rs\.?|INR|₹)?\s*([0-9,]+(?:\.[0-9]+)?)", re.IGNORECASE),
        Decimal("0.9000"),
        True,
    ),
    (
        "deduction_80c",
        re.compile(r"(?:Section\s*80C|Deduction\s*80C)\s*[:\-]\s*(?:Rs\.?|INR|₹)?\s*([0-9,]+(?:\.[0-9]+)?)", re.IGNORECASE),
        Decimal("0.8100"),
        True,
    ),
    (
        "deduction_80d",
        re.compile(r"(?:Section\s*80D|Health\s*Insurance\s*80D)\s*[:\-]\s*(?:Rs\.?|INR|₹)?\s*([0-9,]+(?:\.[0-9]+)?)", re.IGNORECASE),
        Decimal("0.8000"),
        True,
    ),
    (
        "savings_interest",
        re.compile(r"Savings\s*(?:Bank)?\s*Interest\s*[:\-]\s*(?:Rs\.?|INR|₹)?\s*([0-9,]+(?:\.[0-9]+)?)", re.IGNORECASE),
        Decimal("0.8200"),
        True,
    ),
)


MONEY_FIELDS = {name for name, _, _, is_money in FIELD_PATTERNS if is_money}


def normalize_field_value(name: str, raw: str) -> str:
    value = raw.strip()
    if name in MONEY_FIELDS:
        parsed = _parse_money_str(value)
        if parsed is None:
            raise ValueError("Enter a nonnegative monetary amount in rupees and paise")
        return parsed
    if name == "employer_tan":
        value = value.upper()
        if not re.fullmatch(r"[A-Z]{4}[0-9]{5}[A-Z]", value):
            raise ValueError("Invalid employer TAN format")
    if name == "tax_period" and not re.fullmatch(r"[0-9]{4}\s*[-\u2013]\s*[0-9]{2,4}", value):
        raise ValueError("Invalid tax period format")
    return value


def extract_document_fields(
    raw_bytes: bytes, content_type: str, declared_type: str
) -> tuple[str, list[ExtractedCandidate], list[str]]:
    """Extract structured tax fields with page numbers, confidence scores, and consistency warnings."""
    pages = _extract_pages_text(raw_bytes, content_type)
    full_text = "\n".join(text for _, text in pages)
    classified = classify_document(full_text, declared_type)

    warnings: list[str] = []
    for pat in PROMPT_INJECTION_PATTERNS:
        if pat.search(full_text):
            warnings.append(
                "Untrusted instruction-like text detected inside document; treated strictly as inert data."
            )
            break

    candidates: list[ExtractedCandidate] = []
    seen_fields: set[str] = set()
    for page_num, page_text in pages:
        for field_name, pattern, base_conf, is_money in FIELD_PATTERNS:
            if field_name in seen_fields:
                continue
            match = pattern.search(page_text)
            if not match:
                continue
            raw_val = match.group(1).strip()
            if is_money:
                parsed = _parse_money_str(raw_val)
                if parsed is None:
                    continue
                val = parsed
            else:
                val = raw_val.upper() if field_name == "employer_tan" else raw_val
            seen_fields.add(field_name)
            candidates.append(
                ExtractedCandidate(
                    field_name=field_name,
                    field_value=val,
                    confidence=base_conf,
                    page_number=page_num,
                )
            )

    # Cross-field consistency validation
    field_map = {c.field_name: c.field_value for c in candidates}
    if (
        "gross_salary" in field_map and "tds_deducted" in field_map
        and Decimal(field_map["tds_deducted"]) > Decimal(field_map["gross_salary"])
    ):
        warnings.append("Consistency check: TDS deducted exceeds gross salary; verify manually.")
    if not candidates:
        warnings.append("No structured fields detected automatically; manual entry required.")

    return classified, candidates, warnings
