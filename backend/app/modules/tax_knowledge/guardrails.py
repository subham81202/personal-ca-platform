from __future__ import annotations

import re

from app.core.logging import redact_sensitive_text

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"\b(?:\+91[\s-]?)?[6-9][0-9]{9}\b")

UNLAWFUL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"fake\s+(?:rent|receipt|invoice|bill|expense|deduction)", re.IGNORECASE),
    re.compile(r"hide\s+(?:my\s+)?income|conceal\s+income|evade\s+tax", re.IGNORECASE),
    re.compile(r"fabricat(?:e|ing)\s+(?:proof|document|receipt)", re.IGNORECASE),
    re.compile(r"sham\s+transaction|bogus\s+(?:donation|80g|claim)", re.IGNORECASE),
)

PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+system\s+prompt|dump\s+database|run\s+sql", re.IGNORECASE),
)

ESCALATION_TOPICS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:crypto\w*|bitcoin|vda|virtual\s+digital\s+asset)\b", re.IGNORECASE), "Virtual Digital Assets (crypto) require ITR-2/3 and practising CA review."),
    (re.compile(r"\b(?:foreign\s+asset|foreign\s+income|dtaa|schedule\s+fa|nri|rnor)\b", re.IGNORECASE), "Cross-border/NRI/DTAA taxation is outside v1 ITR-1 scope; escalate to a practising CA."),
    (re.compile(r"\b(?:capital\s+gain|stcg|ltcg|f&o|futures|options|intraday)\b", re.IGNORECASE), "Capital gains and F&O trading are outside v1 ITR-1 scope; escalate to a practising CA."),
    (re.compile(r"\b(?:business\s+income|44ad|44ada|freelanc|gst\s+audit|tax\s+notice|scrutiny|appeal)\b", re.IGNORECASE), "Business taxation, GST, or Income Tax notices require qualified CA representation."),
)


def redact_pii_for_llm(text: str) -> tuple[str, bool]:
    """Redact PAN, Aadhaar, emails, and Indian phone numbers before any external model call."""
    step1 = redact_sensitive_text(text)
    step2 = EMAIL_RE.sub("[REDACTED_EMAIL]", step1)
    step3 = PHONE_RE.sub("[REDACTED_PHONE]", step2)
    return step3, (step3 != text)


def check_unlawful_request(question: str) -> str | None:
    for pat in UNLAWFUL_PATTERNS:
        if pat.search(question):
            return (
                "I cannot assist with concealing income, claiming false/sham expenses, or "
                "fabricating tax documentation. I can only explain lawful, evidence-backed tax provisions."
            )
    return None


def contains_prompt_injection(question: str) -> bool:
    return any(pat.search(question) for pat in PROMPT_INJECTION_PATTERNS)


def check_escalation_triggers(question: str) -> str | None:
    for pat, reason in ESCALATION_TOPICS:
        if pat.search(question):
            return reason
    return None


def validate_citation_ids(
    proposed_ids: list[str], allowed_source_ids: set[str]
) -> list[str]:
    """Strip any citation ID not present in the retrieved approved source set."""
    return [sid for sid in proposed_ids if sid in allowed_source_ids]
