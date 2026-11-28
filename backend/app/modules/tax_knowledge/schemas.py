from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.tax_engine.schemas import SupportedTaxPeriod


class ApprovedSourceItem(BaseModel):
    source_id: str
    title: str
    source_url: str
    publication_date: str
    effective_period: str
    content_hash: str


class CitationItem(BaseModel):
    source_id: str
    title: str
    source_url: str
    effective_period: str
    content_hash: str


class AssistantQuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1500)
    tax_case_id: str | None = None
    tax_period: SupportedTaxPeriod = "TY-2026-27"


class AssistantAnswerResponse(BaseModel):
    answer: str
    applicable_tax_period: str
    citations: list[CitationItem]
    assumptions: list[str]
    unresolved_questions: list[str]
    escalation_required: bool
    escalation_reason: str | None = None
    refused_unlawful_request: bool = False
    pii_redacted_before_model: bool = False
    tools_invoked: list[str]
    disclaimer: str
    answered_at: datetime
