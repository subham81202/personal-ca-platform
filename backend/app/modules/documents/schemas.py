from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class UploadIntentRequest(BaseModel):
    document_type: str = Field(
        pattern=r"^(form16|salary_slip|interest_certificate|investment_proof_80c|health_insurance_80d|bank_statement)$"
    )
    filename: str = Field(min_length=1, max_length=120)
    content_type: str = Field(min_length=3, max_length=64)
    file_size_bytes: int = Field(ge=1, le=15 * 1024 * 1024)


class UploadIntentResponse(BaseModel):
    document_id: str
    object_key: str
    upload_url: str
    expires_at: datetime
    max_bytes: int
    content_type: str


class DocumentRegisterRequest(BaseModel):
    document_id: str = Field(min_length=1)
    document_type: str = Field(
        pattern=r"^(form16|salary_slip|interest_certificate|investment_proof_80c|health_insurance_80d|bank_statement)$"
    )
    object_key: str = Field(min_length=1, max_length=512)
    filename: str = Field(min_length=1, max_length=120)
    content_type: str = Field(min_length=3, max_length=64)
    # Base64-encoded content used in local dev/testing when MinIO is not attached
    content_base64: str | None = None


class ExtractedFieldResponse(BaseModel):
    id: str
    document_id: str
    field_name: str
    field_value: str
    confidence: str
    page_number: int
    needs_review: bool
    confirmed_by_user: bool


class DocumentResponse(BaseModel):
    id: str
    tenant_id: str
    document_type: str
    classified_type: str | None = None
    filename: str
    object_key: str
    sha256_hash: str
    scan_status: str
    status: str
    validation_warnings: list[str]
    extracted_fields: list[ExtractedFieldResponse]
    created_at: datetime


class DownloadUrlResponse(BaseModel):
    document_id: str
    download_url: str
    expires_in_seconds: int


class JobStatusResponse(BaseModel):
    job_id: str
    tenant_id: str
    job_type: str
    resource_id: str
    status: str
    attempt_count: int
    error_code: str | None = None
    result_summary: dict[str, object]
    updated_at: datetime


class FieldConfirmationItem(BaseModel):
    field_id: str
    confirmed_value: str | None = None
    confirm: bool = True


class ConfirmFieldsRequest(BaseModel):
    fields: list[FieldConfirmationItem] = Field(min_length=1)


class ConfirmedFactsResponse(BaseModel):
    document_id: str
    document_type: str
    sha256_hash: str
    confirmed_count: int
    pending_count: int
    facts: dict[str, dict[str, object]]
