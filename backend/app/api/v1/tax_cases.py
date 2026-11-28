from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.documents import get_document_service
from app.core.security import AuthenticatedPrincipal, get_current_principal
from app.db.workflow import get_workflow_db
from app.db.workflow_repository import TaxCaseRepository, WorkflowAuditLog
from app.modules.tax_engine.schemas import (
    CalculateRequest,
    EvidenceGapItem,
    RegimeComparisonResponse,
    TaxCalculationReport,
    TaxCaseCreateRequest,
    TaxCaseInputsUpdateRequest,
    TaxCaseResponse,
)
from app.modules.tax_engine.service import TaxCaseService

router = APIRouter(tags=["tax-engine"])
def get_tax_case_service(
    db: Session = Depends(get_workflow_db, scope="function"),
) -> TaxCaseService:
    return TaxCaseService(
        document_service=get_document_service(), audit_log=WorkflowAuditLog(db),
        repository=TaxCaseRepository(db),
    )


@router.post("/tax-cases", response_model=TaxCaseResponse, status_code=201)
def create_tax_case(
    payload: TaxCaseCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: TaxCaseService = Depends(get_tax_case_service),
) -> TaxCaseResponse:
    return service.create_case(principal, payload)


@router.get("/tax-cases", response_model=list[TaxCaseResponse])
def list_tax_cases(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: TaxCaseService = Depends(get_tax_case_service),
) -> list[TaxCaseResponse]:
    return service.list_cases(principal)


@router.get("/tax-cases/{tax_case_id}", response_model=TaxCaseResponse)
def get_tax_case(
    tax_case_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: TaxCaseService = Depends(get_tax_case_service),
) -> TaxCaseResponse:
    return service.get_case(principal, tax_case_id)


@router.patch("/tax-cases/{tax_case_id}/inputs", response_model=TaxCaseResponse)
def update_tax_case_inputs(
    tax_case_id: str,
    payload: TaxCaseInputsUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: TaxCaseService = Depends(get_tax_case_service),
) -> TaxCaseResponse:
    return service.update_inputs(principal, tax_case_id, payload)


@router.post("/tax-cases/{tax_case_id}/calculate", response_model=TaxCalculationReport)
def calculate_tax(
    tax_case_id: str,
    payload: CalculateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: TaxCaseService = Depends(get_tax_case_service),
) -> TaxCalculationReport:
    return service.calculate(principal, tax_case_id, payload.regime)


@router.post("/tax-cases/{tax_case_id}/compare-regimes", response_model=RegimeComparisonResponse)
def compare_tax_regimes(
    tax_case_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: TaxCaseService = Depends(get_tax_case_service),
) -> RegimeComparisonResponse:
    return service.compare_regimes(principal, tax_case_id)


@router.get("/tax-cases/{tax_case_id}/evidence-gaps", response_model=list[EvidenceGapItem])
def get_evidence_gaps(
    tax_case_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: TaxCaseService = Depends(get_tax_case_service),
) -> list[EvidenceGapItem]:
    return service.list_evidence_gaps(principal, tax_case_id)
