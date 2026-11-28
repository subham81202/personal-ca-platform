from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.v1.profile import _audit_log
from app.api.v1.tax_cases import get_tax_case_service
from app.core.security import AuthenticatedPrincipal, get_current_principal
from app.modules.tax_engine.service import TaxCaseService
from app.modules.tax_knowledge.retriever import ApprovedSourceRetriever
from app.modules.tax_knowledge.schemas import (
    ApprovedSourceItem,
    AssistantAnswerResponse,
    AssistantQuestionRequest,
)
from app.modules.tax_knowledge.service import TaxAssistantService

router = APIRouter(tags=["ai-assistant"])
def get_assistant_service(
    tax_cases: TaxCaseService = Depends(get_tax_case_service),
) -> TaxAssistantService:
    return TaxAssistantService(
        retriever=ApprovedSourceRetriever(), tax_case_service=tax_cases, audit_log=_audit_log,
    )


@router.get("/assistant/sources", response_model=list[ApprovedSourceItem])
def list_approved_sources(
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: TaxAssistantService = Depends(get_assistant_service),
) -> list[ApprovedSourceItem]:
    return service.list_approved_sources()


@router.post("/assistant/questions", response_model=AssistantAnswerResponse)
def ask_assistant(
    payload: AssistantQuestionRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: TaxAssistantService = Depends(get_assistant_service),
) -> AssistantAnswerResponse:
    return service.answer_question(principal, payload)
