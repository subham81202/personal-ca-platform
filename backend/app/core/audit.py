from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.logging import redact_sensitive_text, request_id_ctx

FORBIDDEN_AUDIT_KEYS = {
    "pan",
    "pan_number",
    "aadhaar",
    "aadhaar_number",
    "password",
    "secret",
    "token",
    "access_token",
    "refresh_token",
    "raw_document",
    "file_bytes",
    "ocr_text",
}


def sanitize_audit_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Remove forbidden sensitive keys and redact PAN/Aadhaar patterns from audit payloads."""
    if not metadata:
        return {}
    cleaned: dict[str, Any] = {}
    for key, value in metadata.items():
        if key.lower() in FORBIDDEN_AUDIT_KEYS:
            cleaned[key] = "[STRIPPED_SENSITIVE_FIELD]"
            continue
        if isinstance(value, str):
            cleaned[key] = redact_sensitive_text(value)
        elif isinstance(value, dict):
            cleaned[key] = sanitize_audit_metadata(value)
        elif isinstance(value, list):
            cleaned[key] = [
                redact_sensitive_text(v) if isinstance(v, str) else v for v in value
            ]
        else:
            cleaned[key] = value
    return cleaned


@dataclass(frozen=True)
class AuditRecord:
    id: str
    tenant_id: str
    actor_id: str
    action: str
    resource_type: str
    resource_id: str
    request_id: str
    occurred_at: datetime
    metadata: dict[str, Any] = field(default_factory=dict)


class InMemoryAuditLog:
    """Append-only audit sink used in unit tests and local dev before DB wiring."""

    def __init__(self) -> None:
        self._events: list[AuditRecord] = []

    def record(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        action: str,
        resource_type: str,
        resource_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> AuditRecord:
        event = AuditRecord(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            actor_id=actor_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            request_id=request_id_ctx.get(),
            occurred_at=datetime.now(UTC),
            metadata=sanitize_audit_metadata(metadata),
        )
        self._events.append(event)
        return event

    def list_for_tenant(self, tenant_id: str) -> list[AuditRecord]:
        return [e for e in self._events if e.tenant_id == tenant_id]
