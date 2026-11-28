from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.profile import _audit_log
from app.api.v1.tax_cases import get_tax_case_service
from app.core.security import AuthenticatedPrincipal, get_current_principal
from app.db.workflow import get_workflow_db
from app.db.workflow_repository import ReturnDraftRepository, WorkflowAuditLog
from app.modules.compliance.schemas import ComplianceTaskResponse
from app.modules.compliance.service import ComplianceService
from app.modules.recommendations.schemas import RecommendationsResponse
from app.modules.recommendations.service import RecommendationService
from app.modules.returns.schemas import (
    ReturnDraftApproveRequest,
    ReturnDraftCreateRequest,
    ReturnDraftExportResponse,
    ReturnDraftResponse,
    ValidationResultResponse,
)
from app.modules.returns.service import ReturnDraftService
from app.modules.tax_engine.service import TaxCaseService

router = APIRouter(tags=["planning-compliance-returns"])

_compliance_service = ComplianceService(audit_log=_audit_log)

def get_compliance_service() -> ComplianceService:
    return _compliance_service


def get_return_draft_service(
    db: Session = Depends(get_workflow_db, scope="function"),
    tax_cases: TaxCaseService = Depends(get_tax_case_service),
) -> ReturnDraftService:
    return ReturnDraftService(
        tax_case_service=tax_cases, audit_log=WorkflowAuditLog(db),
        repository=ReturnDraftRepository(db),
    )


@router.post("/tax-cases/{tax_case_id}/recommendations", response_model=RecommendationsResponse)
def generate_recommendations(
    tax_case_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    tax_cases: TaxCaseService = Depends(get_tax_case_service),
) -> RecommendationsResponse:
    return RecommendationService(tax_cases, _audit_log).generate_scenarios(principal, tax_case_id)


@router.get("/compliance/tasks", response_model=list[ComplianceTaskResponse])
def list_compliance_tasks(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> list[ComplianceTaskResponse]:
    return _compliance_service.list_tasks(principal)


@router.post("/compliance/tasks/{task_id}/complete", response_model=ComplianceTaskResponse)
def complete_compliance_task(
    task_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> ComplianceTaskResponse:
    return _compliance_service.complete_task(principal, task_id)


@router.post("/returns/drafts", response_model=ReturnDraftResponse, status_code=201)
def create_return_draft(
    payload: ReturnDraftCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: ReturnDraftService = Depends(get_return_draft_service),
) -> ReturnDraftResponse:
    return service.create_draft(principal, payload)


@router.get("/returns/drafts", response_model=list[ReturnDraftResponse])
def list_return_drafts(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: ReturnDraftService = Depends(get_return_draft_service),
) -> list[ReturnDraftResponse]:
    return service.list_drafts(principal)


@router.post("/returns/drafts/{draft_id}/validate", response_model=ValidationResultResponse)
def validate_return_draft(
    draft_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: ReturnDraftService = Depends(get_return_draft_service),
) -> ValidationResultResponse:
    return service.validate_draft(principal, draft_id)


@router.post("/returns/drafts/{draft_id}/approve", response_model=ReturnDraftResponse)
def approve_return_draft(
    draft_id: str,
    payload: ReturnDraftApproveRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: ReturnDraftService = Depends(get_return_draft_service),
) -> ReturnDraftResponse:
    return service.approve_draft(principal, draft_id, payload)


@router.get("/returns/drafts/{draft_id}/export", response_model=ReturnDraftExportResponse)
def export_return_draft(
    draft_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: ReturnDraftService = Depends(get_return_draft_service),
) -> ReturnDraftExportResponse:
    return service.export_draft(principal, draft_id)
