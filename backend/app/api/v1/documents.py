from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.v1.profile import _audit_log
from app.core.config import get_settings
from app.core.security import AuthenticatedPrincipal, get_current_principal
from app.integrations.storage import PrivateObjectStorage
from app.modules.documents.scanner import MalwareScanner
from app.modules.documents.schemas import (
    ConfirmedFactsResponse,
    ConfirmFieldsRequest,
    DocumentRegisterRequest,
    DocumentResponse,
    DownloadUrlResponse,
    JobStatusResponse,
    UploadIntentRequest,
    UploadIntentResponse,
)
from app.modules.documents.service import DocumentService

router = APIRouter(tags=["documents"])

_settings = get_settings()
_storage = PrivateObjectStorage(
    endpoint_url=_settings.s3_endpoint_url,
    bucket_name=_settings.s3_bucket_documents,
    ttl_seconds=_settings.s3_presigned_ttl_seconds,
)
_document_service = DocumentService(
    storage=_storage,
    scanner=MalwareScanner(),
    audit_log=_audit_log,
)


def get_document_service() -> DocumentService:
    return _document_service


@router.post("/documents/upload-intents", response_model=UploadIntentResponse, status_code=201)
def create_upload_intent(
    payload: UploadIntentRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: DocumentService = Depends(get_document_service),
) -> UploadIntentResponse:
    return service.create_upload_intent(principal, payload)


@router.post("/documents", response_model=DocumentResponse, status_code=201)
def register_document(
    payload: DocumentRegisterRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: DocumentService = Depends(get_document_service),
) -> DocumentResponse:
    return service.register_document(principal, payload)


@router.get("/documents", response_model=list[DocumentResponse])
def list_documents(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: DocumentService = Depends(get_document_service),
) -> list[DocumentResponse]:
    return service.list_documents(principal)


@router.get("/documents/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: DocumentService = Depends(get_document_service),
) -> DocumentResponse:
    return service.get_document(principal, document_id)


@router.get("/documents/{document_id}/download", response_model=DownloadUrlResponse)
def get_download_url(
    document_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: DocumentService = Depends(get_document_service),
) -> DownloadUrlResponse:
    return service.get_download_url(principal, document_id)


@router.post("/documents/{document_id}/extract", response_model=JobStatusResponse, status_code=202)
def extract_document(
    document_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: DocumentService = Depends(get_document_service),
) -> JobStatusResponse:
    return service.start_extraction(principal, document_id)


@router.post("/documents/{document_id}/fields/confirm", response_model=DocumentResponse)
def confirm_document_fields(
    document_id: str,
    payload: ConfirmFieldsRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: DocumentService = Depends(get_document_service),
) -> DocumentResponse:
    return service.confirm_fields(principal, document_id, payload)


@router.get("/documents/{document_id}/confirmed-facts", response_model=ConfirmedFactsResponse)
def get_confirmed_facts(
    document_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: DocumentService = Depends(get_document_service),
) -> ConfirmedFactsResponse:
    return service.get_confirmed_facts(principal, document_id)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_job_status(
    job_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: DocumentService = Depends(get_document_service),
) -> JobStatusResponse:
    return service.get_job_status(principal, job_id)
