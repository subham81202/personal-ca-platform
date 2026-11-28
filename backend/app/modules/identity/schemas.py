from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ProfileResponse(BaseModel):
    tenant_id: str
    display_name: str
    pan_masked: str | None = None
    financial_year: str = "TY-2026-27"
    residency_status: str = "ROR"
    age_bracket: str = "under_60"


class ProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    pan: str | None = Field(default=None, min_length=10, max_length=10)
    financial_year: str | None = Field(default=None, pattern=r"^(TY|FY)-[0-9]{4}-[0-9]{2}$")
    residency_status: str | None = Field(default=None, pattern=r"^(ROR|RNOR|NRI)$")
    age_bracket: str | None = Field(default=None, pattern=r"^(under_60|senior_60_79|super_senior_80_plus)$")


class ConsentCreateRequest(BaseModel):
    purpose: str = Field(pattern=r"^(data_processing|document_ocr|ai_assistant)$")
    scope: str = Field(min_length=3, max_length=255)
    notice_version: str = Field(default="1.0", max_length=32)


class ConsentResponse(BaseModel):
    id: str
    tenant_id: str
    purpose: str
    scope: str
    notice_version: str
    granted_at: datetime
    revoked_at: datetime | None = None
