from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from app.api.v1.profile import _audit_log
from app.core.security import AuthenticatedPrincipal, get_current_principal
from app.modules.accounting.schemas import (
    CashFlowSummaryResponse,
    CategoryCreateRequest,
    CategoryResponse,
    CsvImportRequest,
    ImportJobResponse,
    ReconciliationCreateRequest,
    ReconciliationResponse,
    TransactionCategorizeRequest,
    TransactionListResponse,
    TransactionResponse,
    TransactionUpdateRequest,
)
from app.modules.accounting.service import AccountingService

router = APIRouter(tags=["accounting"])
_accounting_service = AccountingService(audit_log=_audit_log)


def get_accounting_service() -> AccountingService:
    return _accounting_service


@router.get("/categories", response_model=list[CategoryResponse])
def list_categories(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: AccountingService = Depends(get_accounting_service),
) -> list[CategoryResponse]:
    return service.list_categories(principal)


@router.post("/categories", response_model=CategoryResponse, status_code=201)
def create_category(
    payload: CategoryCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: AccountingService = Depends(get_accounting_service),
) -> CategoryResponse:
    return service.create_category(principal, payload)


@router.post("/imports", response_model=ImportJobResponse, status_code=201)
def create_csv_import(
    payload: CsvImportRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: AccountingService = Depends(get_accounting_service),
) -> ImportJobResponse:
    return service.import_csv(principal, payload)


@router.get("/imports/{import_id}", response_model=ImportJobResponse)
def read_csv_import(
    import_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: AccountingService = Depends(get_accounting_service),
) -> ImportJobResponse:
    return service.get_import(principal, import_id)


@router.get("/transactions", response_model=TransactionListResponse)
def list_transactions(
    account_id: str | None = Query(default=None),
    category_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: AccountingService = Depends(get_accounting_service),
) -> TransactionListResponse:
    return service.list_transactions(
        principal,
        account_id=account_id,
        category_id=category_id,
        tx_status=status,
        q=q,
        limit=limit,
        offset=offset,
    )


@router.patch("/transactions/{transaction_id}", response_model=TransactionResponse)
def patch_transaction(
    transaction_id: str,
    payload: TransactionUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: AccountingService = Depends(get_accounting_service),
) -> TransactionResponse:
    return service.update_transaction(principal, transaction_id, payload)


@router.post("/transactions/{transaction_id}/categorize", response_model=TransactionResponse)
def categorize_transaction(
    transaction_id: str,
    payload: TransactionCategorizeRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: AccountingService = Depends(get_accounting_service),
) -> TransactionResponse:
    return service.categorize_transaction(principal, transaction_id, payload)


@router.post("/reconciliations", response_model=ReconciliationResponse, status_code=201)
def create_reconciliation(
    payload: ReconciliationCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: AccountingService = Depends(get_accounting_service),
) -> ReconciliationResponse:
    return service.run_reconciliation(principal, payload)


@router.get("/reconciliations", response_model=list[ReconciliationResponse])
def list_reconciliations(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: AccountingService = Depends(get_accounting_service),
) -> list[ReconciliationResponse]:
    return service.list_reconciliations(principal)


@router.get("/reports/cashflow", response_model=CashFlowSummaryResponse)
def read_cashflow_report(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: AccountingService = Depends(get_accounting_service),
) -> CashFlowSummaryResponse:
    return service.get_cashflow_summary(principal, date_from=date_from, date_to=date_to)
