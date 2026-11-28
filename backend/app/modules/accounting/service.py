from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from threading import Lock

from fastapi import HTTPException, status

from app.core.audit import InMemoryAuditLog
from app.core.permissions import assert_tenant_access
from app.core.security import AuthenticatedPrincipal
from app.modules.accounting.csv_parser import parse_bank_csv
from app.modules.accounting.schemas import (
    CashFlowSummaryResponse,
    CategoryCashFlow,
    CategoryCreateRequest,
    CategoryResponse,
    CsvImportRequest,
    ImportJobResponse,
    MonthlyCashFlow,
    ReconciliationCreateRequest,
    ReconciliationResponse,
    TransactionCategorizeRequest,
    TransactionListResponse,
    TransactionResponse,
    TransactionUpdateRequest,
)

DEFAULT_CATEGORIES: tuple[tuple[str, str], ...] = (
    ("Salary Credit", "income"),
    ("Bank Interest", "income"),
    ("Dividend Income", "income"),
    ("Health Insurance (80D)", "deduction"),
    ("Tax-Saving Investment (80C)", "deduction"),
    ("Housing Loan Interest", "deduction"),
    ("Rent Paid", "expense"),
    ("Living Expenses", "expense"),
    ("Internal Transfer", "transfer"),
)


@dataclass
class _StoredTransaction:
    id: str
    tenant_id: str
    account_id: str
    source_ref: str
    amount: Decimal
    transaction_date: date
    description: str
    category_id: str | None
    status: str


class AccountingService:
    """Tenant-scoped accounting, CSV import, categorization, reconciliation, and cash-flow service."""

    def __init__(self, audit_log: InMemoryAuditLog) -> None:
        self._audit = audit_log
        self._import_lock = Lock()
        self._categories: dict[str, CategoryResponse] = {}
        self._seeded_tenants: set[str] = set()
        self._transactions: dict[str, _StoredTransaction] = {}
        self._dedup_index: dict[tuple[str, str, str], str] = {}
        self._imports: dict[str, ImportJobResponse] = {}
        self._reconciliations: dict[str, ReconciliationResponse] = {}

    def reset(self) -> None:
        self._categories.clear()
        self._seeded_tenants.clear()
        self._transactions.clear()
        self._dedup_index.clear()
        self._imports.clear()
        self._reconciliations.clear()

    def _ensure_default_categories(self, tenant_id: str) -> None:
        if tenant_id in self._seeded_tenants:
            return
        for name, ctype in DEFAULT_CATEGORIES:
            cid = str(uuid.uuid4())
            self._categories[cid] = CategoryResponse(
                id=cid, tenant_id=tenant_id, name=name, category_type=ctype
            )
        self._seeded_tenants.add(tenant_id)

    def _find_category_by_name(self, tenant_id: str, name: str | None) -> str | None:
        if not name:
            return None
        needle = name.strip().lower()
        for cat in self._categories.values():
            if cat.tenant_id == tenant_id and cat.name.lower() == needle:
                return cat.id
        return None

    def _to_tx_response(self, tx: _StoredTransaction) -> TransactionResponse:
        cat_name = None
        if tx.category_id and tx.category_id in self._categories:
            cat_name = self._categories[tx.category_id].name
        return TransactionResponse(
            id=tx.id,
            tenant_id=tx.tenant_id,
            account_id=tx.account_id,
            source_ref=tx.source_ref,
            amount=f"{tx.amount:.2f}",
            transaction_date=tx.transaction_date,
            description=tx.description,
            category_id=tx.category_id,
            category_name=cat_name,
            status=tx.status,
        )

    def list_categories(self, principal: AuthenticatedPrincipal) -> list[CategoryResponse]:
        self._ensure_default_categories(principal.tenant_id)
        return sorted(
            [c for c in self._categories.values() if c.tenant_id == principal.tenant_id],
            key=lambda c: c.name,
        )

    def create_category(
        self, principal: AuthenticatedPrincipal, payload: CategoryCreateRequest
    ) -> CategoryResponse:
        self._ensure_default_categories(principal.tenant_id)
        if self._find_category_by_name(principal.tenant_id, payload.name):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Category with this name already exists",
            )
        cid = str(uuid.uuid4())
        cat = CategoryResponse(
            id=cid,
            tenant_id=principal.tenant_id,
            name=payload.name.strip(),
            category_type=payload.category_type,
        )
        self._categories[cid] = cat
        return cat

    def import_csv(
        self, principal: AuthenticatedPrincipal, payload: CsvImportRequest
    ) -> ImportJobResponse:
        self._ensure_default_categories(principal.tenant_id)
        parsed_rows, errors = parse_bank_csv(payload.csv_content)

        with self._import_lock:
            imported = 0
            duplicates = 0
            for row in parsed_rows:
                dedup_key = (principal.tenant_id, payload.account_id, row.source_ref)
                if dedup_key in self._dedup_index:
                    duplicates += 1
                    continue
                tx_id = str(uuid.uuid4())
                cat_id = self._find_category_by_name(principal.tenant_id, row.suggested_category)
                self._transactions[tx_id] = _StoredTransaction(
                    id=tx_id,
                    tenant_id=principal.tenant_id,
                    account_id=payload.account_id,
                    source_ref=row.source_ref,
                    amount=row.amount,
                    transaction_date=row.transaction_date,
                    description=row.description,
                    category_id=cat_id,
                    status="imported",
                )
                self._dedup_index[dedup_key] = tx_id
                imported += 1

        import_id = str(uuid.uuid4())
        job = ImportJobResponse(
            id=import_id,
            tenant_id=principal.tenant_id,
            account_id=payload.account_id,
            filename=payload.filename,
            status="completed_with_errors" if errors else "completed",
            total_rows=len(parsed_rows) + len(errors),
            imported_count=imported,
            duplicate_count=duplicates,
            error_count=len(errors),
            errors=errors,
            created_at=datetime.now(UTC),
        )
        self._imports[import_id] = job
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="accounting.csv_imported",
            resource_type="import_job",
            resource_id=import_id,
            metadata={
                "account_id": payload.account_id,
                "imported_count": imported,
                "duplicate_count": duplicates,
                "error_count": len(errors),
            },
        )
        return job

    def get_import(self, principal: AuthenticatedPrincipal, import_id: str) -> ImportJobResponse:
        job = self._imports.get(import_id)
        if job is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Import job not found")
        assert_tenant_access(principal, job.tenant_id)
        return job

    def list_transactions(
        self,
        principal: AuthenticatedPrincipal,
        *,
        account_id: str | None = None,
        category_id: str | None = None,
        tx_status: str | None = None,
        q: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> TransactionListResponse:
        self._ensure_default_categories(principal.tenant_id)
        matched = [
            tx
            for tx in self._transactions.values()
            if tx.tenant_id == principal.tenant_id
            and (account_id is None or tx.account_id == account_id)
            and (category_id is None or tx.category_id == category_id)
            and (tx_status is None or tx.status == tx_status)
            and (q is None or q.lower() in tx.description.lower() or q.lower() in tx.source_ref.lower())
        ]
        matched.sort(key=lambda t: (t.transaction_date, t.id), reverse=True)
        page = matched[offset : offset + limit]
        return TransactionListResponse(
            items=[self._to_tx_response(tx) for tx in page],
            total=len(matched),
            limit=limit,
            offset=offset,
        )

    def update_transaction(
        self,
        principal: AuthenticatedPrincipal,
        transaction_id: str,
        payload: TransactionUpdateRequest,
    ) -> TransactionResponse:
        tx = self._transactions.get(transaction_id)
        if tx is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
        assert_tenant_access(principal, tx.tenant_id)

        if payload.category_id is not None:
            cat = self._categories.get(payload.category_id)
            if cat is None or cat.tenant_id != principal.tenant_id:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
            tx.category_id = cat.id

        if payload.description is not None:
            tx.description = payload.description
        if payload.status is not None:
            tx.status = payload.status

        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="accounting.transaction_updated",
            resource_type="transaction",
            resource_id=tx.id,
        )
        return self._to_tx_response(tx)

    def categorize_transaction(
        self,
        principal: AuthenticatedPrincipal,
        transaction_id: str,
        payload: TransactionCategorizeRequest,
    ) -> TransactionResponse:
        return self.update_transaction(
            principal,
            transaction_id,
            TransactionUpdateRequest(category_id=payload.category_id, status="reviewed"),
        )

    def run_reconciliation(
        self, principal: AuthenticatedPrincipal, payload: ReconciliationCreateRequest
    ) -> ReconciliationResponse:
        if payload.period_end < payload.period_start:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="period_end must be on or after period_start",
            )
        in_period = [
            tx
            for tx in self._transactions.values()
            if tx.tenant_id == principal.tenant_id
            and tx.account_id == payload.account_id
            and payload.period_start <= tx.transaction_date <= payload.period_end
            and tx.status != "ignored"
        ]
        matched = 0
        uncategorized = 0
        net = Decimal("0.00")
        for tx in in_period:
            net += tx.amount
            if tx.category_id is not None:
                tx.status = "reconciled"
                matched += 1
            else:
                uncategorized += 1

        rec_id = str(uuid.uuid4())
        rec = ReconciliationResponse(
            id=rec_id,
            tenant_id=principal.tenant_id,
            account_id=payload.account_id,
            period_start=payload.period_start,
            period_end=payload.period_end,
            status="completed" if uncategorized == 0 else "needs_review",
            total_transactions=len(in_period),
            matched_count=matched,
            uncategorized_count=uncategorized,
            net_amount=f"{net:.2f}",
            completed_at=datetime.now(UTC),
        )
        self._reconciliations[rec_id] = rec
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="accounting.reconciliation_run",
            resource_type="reconciliation",
            resource_id=rec_id,
            metadata={"matched_count": matched, "uncategorized_count": uncategorized},
        )
        return rec

    def list_reconciliations(
        self, principal: AuthenticatedPrincipal
    ) -> list[ReconciliationResponse]:
        return sorted(
            [r for r in self._reconciliations.values() if r.tenant_id == principal.tenant_id],
            key=lambda r: r.completed_at,
            reverse=True,
        )

    def get_cashflow_summary(
        self,
        principal: AuthenticatedPrincipal,
        *,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> CashFlowSummaryResponse:
        self._ensure_default_categories(principal.tenant_id)
        if date_from and date_to and date_from > date_to:
            raise HTTPException(status_code=422, detail="date_to must be on or after date_from")
        txs = [
            tx
            for tx in self._transactions.values()
            if tx.tenant_id == principal.tenant_id
            and tx.status != "ignored"
            and (date_from is None or tx.transaction_date >= date_from)
            and (date_to is None or tx.transaction_date <= date_to)
        ]

        total_inflow = Decimal("0.00")
        total_outflow = Decimal("0.00")
        uncategorized = 0
        cat_totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        cat_counts: dict[str, int] = defaultdict(int)
        cat_types: dict[str, str] = {}
        month_in: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        month_out: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))

        for tx in txs:
            month_key = tx.transaction_date.strftime("%Y-%m")
            if tx.amount >= Decimal("0.00"):
                total_inflow += tx.amount
                month_in[month_key] += tx.amount
            else:
                total_outflow += abs(tx.amount)
                month_out[month_key] += abs(tx.amount)

            if tx.category_id and tx.category_id in self._categories:
                cat = self._categories[tx.category_id]
                cname = cat.name
                cat_types[cname] = cat.category_type
            else:
                cname = "Uncategorized"
                cat_types[cname] = "uncategorized"
                uncategorized += 1
            cat_totals[cname] += tx.amount
            cat_counts[cname] += 1

        by_category = [
            CategoryCashFlow(
                category_name=name,
                category_type=cat_types[name],
                total_amount=f"{cat_totals[name]:.2f}",
                transaction_count=cat_counts[name],
            )
            for name in sorted(cat_totals.keys())
        ]
        all_months = sorted(set(month_in.keys()) | set(month_out.keys()))
        by_month = [
            MonthlyCashFlow(
                month=m,
                inflow=f"{month_in[m]:.2f}",
                outflow=f"{month_out[m]:.2f}",
                net=f"{(month_in[m] - month_out[m]):.2f}",
            )
            for m in all_months
        ]

        return CashFlowSummaryResponse(
            currency="INR",
            total_inflow=f"{total_inflow:.2f}",
            total_outflow=f"{total_outflow:.2f}",
            net_cash_flow=f"{(total_inflow - total_outflow):.2f}",
            uncategorized_count=uncategorized,
            by_category=by_category,
            by_month=by_month,
        )
