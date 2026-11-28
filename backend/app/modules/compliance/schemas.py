from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class ComplianceTaskResponse(BaseModel):
    id: str
    tenant_id: str
    title: str
    due_date: date
    category: str
    status: str
    verification_note: str
