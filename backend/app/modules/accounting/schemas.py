from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class CategoryCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=120)
    category_type: str = Field(pattern=r"^(income|expense|deduction|transfer)$")


class CategoryResponse(BaseModel):
    id: str
    tenant_id: str
    name: str
    category_type: str


class CsvImportRequest(BaseModel):
    account_id: str = Field(min_length=1, max_length=64)
    filename: str = Field(default="statement.csv", max_length=120)
    csv_content: str = Field(min_length=1)


class ImportRowError(BaseModel):
    row_number: int
    field: str
    message: str


class ImportJobResponse(BaseModel):
    id: str
    tenant_id: str
    account_id: str
    filename: str
    status: str
    total_rows: int
    imported_count: int
    duplicate_count: int
    error_count: int
    errors: list[ImportRowError]
    created_at: datetime


class TransactionResponse(BaseModel):
    id: str
    tenant_id: str
    account_id: str
    source_ref: str
    amount: str
    transaction_date: date
    description: str
    category_id: str | None = None
    category_name: str | None = None
    status: str


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    total: int
    limit: int
    offset: int


class TransactionUpdateRequest(BaseModel):
    description: str | None = Field(default=None, max_length=500)
    status: str | None = Field(default=None, pattern=r"^(imported|reviewed|reconciled|ignored)$")
    category_id: str | None = None


class TransactionCategorizeRequest(BaseModel):
    category_id: str = Field(min_length=1)


class ReconciliationCreateRequest(BaseModel):
    account_id: str = Field(min_length=1, max_length=64)
    period_start: date
    period_end: date


class ReconciliationResponse(BaseModel):
    id: str
    tenant_id: str
    account_id: str
    period_start: date
    period_end: date
    status: str
    total_transactions: int
    matched_count: int
    uncategorized_count: int
    net_amount: str
    completed_at: datetime


class CategoryCashFlow(BaseModel):
    category_name: str
    category_type: str
    total_amount: str
    transaction_count: int


class MonthlyCashFlow(BaseModel):
    month: str
    inflow: str
    outflow: str
    net: str


class CashFlowSummaryResponse(BaseModel):
    currency: str = "INR"
    total_inflow: str
    total_outflow: str
    net_cash_flow: str
    uncategorized_count: int
    by_category: list[CategoryCashFlow]
    by_month: list[MonthlyCashFlow]
