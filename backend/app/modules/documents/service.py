from __future__ import annotations

import base64
import binascii
import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from threading import Lock

from fastapi import HTTPException, status

from app.core.audit import InMemoryAuditLog
from app.core.permissions import assert_tenant_access
from app.core.security import AuthenticatedPrincipal
from app.integrations.storage import PrivateObjectStorage, UploadIntent
from app.modules.documents.extractor import (
    LOW_CONFIDENCE_THRESHOLD,
    extract_document_fields,
    normalize_field_value,
)
from app.modules.documents.scanner import MalwareScanner
from app.modules.documents.schemas import (
    ConfirmedFactsResponse,
    ConfirmFieldsRequest,
    DocumentRegisterRequest,
    DocumentResponse,
    DownloadUrlResponse,
    ExtractedFieldResponse,
    JobStatusResponse,
    UploadIntentRequest,
    UploadIntentResponse,
)


@dataclass(frozen=True)
class _IssuedIntent:
    tenant_id: str
    request: UploadIntentRequest
    upload: UploadIntent


@dataclass
class _StoredField:
    id: str
    document_id: str
    field_name: str
    field_value: str
    confidence: Decimal
    page_number: int
    confirmed_by_user: bool = False


@dataclass
class _StoredDocument:
    id: str
    tenant_id: str
    document_type: str
    classified_type: str | None
    filename: str
    object_key: str
    content_type: str
    sha256_hash: str
    scan_status: str
    status: str
    raw_bytes: bytes
    extraction_job_id: str | None = None
    validation_warnings: list[str] = field(default_factory=list)
    fields: dict[str, _StoredField] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class DocumentService:
    """Secure tenant-scoped document ingestion, scanning, extraction, and confirmation service."""

    def __init__(
        self,
        storage: PrivateObjectStorage,
        scanner: MalwareScanner,
        audit_log: InMemoryAuditLog,
    ) -> None:
        self._storage = storage
        self._scanner = scanner
        self._audit = audit_log
        self._issued_intents: dict[str, _IssuedIntent] = {}
        self._extraction_lock = Lock()
        self._documents: dict[str, _StoredDocument] = {}
        self._jobs: dict[str, JobStatusResponse] = {}

    def _to_doc_response(self, doc: _StoredDocument) -> DocumentResponse:
        return DocumentResponse(
            id=doc.id,
            tenant_id=doc.tenant_id,
            document_type=doc.document_type,
            classified_type=doc.classified_type,
            filename=doc.filename,
            object_key=doc.object_key,
            sha256_hash=doc.sha256_hash,
            scan_status=doc.scan_status,
            status=doc.status,
            validation_warnings=list(doc.validation_warnings),
            extracted_fields=[
                ExtractedFieldResponse(
                    id=f.id,
                    document_id=f.document_id,
                    field_name=f.field_name,
                    field_value=f.field_value,
                    confidence=f"{f.confidence:.4f}",
                    page_number=f.page_number,
                    needs_review=not f.confirmed_by_user
                    and f.confidence < LOW_CONFIDENCE_THRESHOLD,
                    confirmed_by_user=f.confirmed_by_user,
                )
                for f in doc.fields.values()
            ],
            created_at=doc.created_at,
        )

    def create_upload_intent(
        self, principal: AuthenticatedPrincipal, payload: UploadIntentRequest
    ) -> UploadIntentResponse:
        doc_id = str(uuid.uuid4())
        try:
            intent = self._storage.create_upload_intent(
                tenant_id=principal.tenant_id,
                document_id=doc_id,
                content_type=payload.content_type,
                filename=payload.filename,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=422, detail=str(exc)
            ) from exc

        if payload.file_size_bytes > intent.max_bytes:
            raise HTTPException(status_code=422, detail="File exceeds the allowed size")
        self._issued_intents[doc_id] = _IssuedIntent(principal.tenant_id, payload, intent)
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="document.upload_intent_created",
            resource_type="document",
            resource_id=doc_id,
            metadata={"document_type": payload.document_type, "content_type": payload.content_type},
        )
        return UploadIntentResponse(
            document_id=doc_id,
            object_key=intent.object_key,
            upload_url=intent.upload_url,
            expires_at=intent.expires_at,
            max_bytes=intent.max_bytes,
            content_type=intent.content_type,
        )

    def register_document(
        self, principal: AuthenticatedPrincipal, payload: DocumentRegisterRequest
    ) -> DocumentResponse:
        issued = self._issued_intents.get(payload.document_id)
        if issued is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unknown document_id; request an upload intent first",
            )
        assert_tenant_access(principal, issued.tenant_id)
        if payload.object_key != issued.upload.object_key:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Arbitrary object storage paths are not permitted",
            )

        request = issued.request
        if (payload.filename, payload.document_type, payload.content_type) != (
            request.filename,
            request.document_type,
            request.content_type,
        ):
            raise HTTPException(status_code=422, detail="Metadata differs from upload intent")
        if not payload.content_base64:
            raise HTTPException(status_code=422, detail="Document content is required")
        if len(payload.content_base64) > 4 * ((request.file_size_bytes + 2) // 3):
            raise HTTPException(status_code=422, detail="Document exceeds declared size")
        try:
            raw_bytes = base64.b64decode(payload.content_base64, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise HTTPException(
                status_code=422,
                detail="Invalid base64 document payload",
            ) from exc

        sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
        existing = self._documents.get(payload.document_id)
        if existing is not None:
            if existing.sha256_hash != sha256_hash:
                raise HTTPException(status_code=409, detail="Document already registered")
            return self._to_doc_response(existing)
        if issued.upload.expires_at <= datetime.now(UTC):
            raise HTTPException(status_code=410, detail="Upload intent expired")
        scan = self._scanner.scan_bytes(raw_bytes)
        if not scan.clean:
            self._audit.record(
                tenant_id=principal.tenant_id,
                actor_id=principal.user_id,
                action="document.quarantined_malware",
                resource_type="document",
                resource_id=payload.document_id,
                metadata={"reason": scan.reason, "sha256_hash": sha256_hash},
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Document rejected by malware scanner ({scan.reason})",
            )

        if len(raw_bytes) != request.file_size_bytes:
            raise HTTPException(status_code=422, detail="Document size differs from upload intent")
        doc = _StoredDocument(
            id=payload.document_id,
            tenant_id=principal.tenant_id,
            document_type=payload.document_type,
            classified_type=None,
            filename=payload.filename,
            object_key=payload.object_key,
            content_type=payload.content_type,
            sha256_hash=sha256_hash,
            scan_status="clean",
            status="uploaded",
            raw_bytes=raw_bytes,
        )
        stored = self._documents.setdefault(doc.id, doc)
        if stored is not doc:
            if stored.sha256_hash != sha256_hash:
                raise HTTPException(status_code=409, detail="Document already registered")
            return self._to_doc_response(stored)
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="document.registered",
            resource_type="document",
            resource_id=doc.id,
            metadata={"document_type": doc.document_type, "sha256_hash": sha256_hash},
        )
        return self._to_doc_response(doc)

    def list_documents(self, principal: AuthenticatedPrincipal) -> list[DocumentResponse]:
        docs = [d for d in self._documents.values() if d.tenant_id == principal.tenant_id]
        docs.sort(key=lambda d: d.created_at, reverse=True)
        return [self._to_doc_response(d) for d in docs]

    def get_document(self, principal: AuthenticatedPrincipal, document_id: str) -> DocumentResponse:
        doc = self._documents.get(document_id)
        if doc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
        assert_tenant_access(principal, doc.tenant_id)
        return self._to_doc_response(doc)

    def get_download_url(
        self, principal: AuthenticatedPrincipal, document_id: str
    ) -> DownloadUrlResponse:
        doc = self._documents.get(document_id)
        if doc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
        assert_tenant_access(principal, doc.tenant_id)
        url = self._storage.create_download_url(principal.tenant_id, doc.object_key)
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="document.download_url_issued",
            resource_type="document",
            resource_id=doc.id,
        )
        return DownloadUrlResponse(
            document_id=doc.id, download_url=url, expires_in_seconds=self._storage.ttl_seconds
        )

    def start_extraction(
        self, principal: AuthenticatedPrincipal, document_id: str
    ) -> JobStatusResponse:
        doc = self._documents.get(document_id)
        if doc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
        assert_tenant_access(principal, doc.tenant_id)

        with self._extraction_lock:
            if doc.extraction_job_id is not None:
                return self._jobs[doc.extraction_job_id]
            return self._extract(principal, doc)

    def _extract(
        self, principal: AuthenticatedPrincipal, doc: _StoredDocument
    ) -> JobStatusResponse:
        classified, candidates, warnings = extract_document_fields(
            doc.raw_bytes, doc.content_type, doc.document_type
        )
        doc.classified_type = classified
        doc.validation_warnings = warnings
        doc.fields = {}
        for cand in candidates:
            fid = str(uuid.uuid4())
            doc.fields[fid] = _StoredField(
                id=fid,
                document_id=doc.id,
                field_name=cand.field_name,
                field_value=cand.field_value,
                confidence=cand.confidence,
                page_number=cand.page_number,
                confirmed_by_user=False,
            )
        doc.status = "awaiting_confirmation"

        job_id = str(uuid.uuid4())
        job = JobStatusResponse(
            job_id=job_id,
            tenant_id=principal.tenant_id,
            job_type="document_extraction",
            resource_id=doc.id,
            status="completed",
            attempt_count=1,
            result_summary={
                "classified_type": classified,
                "extracted_count": len(doc.fields),
                "warning_count": len(warnings),
            },
            updated_at=datetime.now(UTC),
        )
        self._jobs[job_id] = job
        doc.extraction_job_id = job_id
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="document.extraction_completed",
            resource_type="document",
            resource_id=doc.id,
            metadata={"job_id": job_id, "extracted_count": len(doc.fields)},
        )
        return job

    def get_job_status(self, principal: AuthenticatedPrincipal, job_id: str) -> JobStatusResponse:
        job = self._jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
        assert_tenant_access(principal, job.tenant_id)
        return job

    def confirm_fields(
        self,
        principal: AuthenticatedPrincipal,
        document_id: str,
        payload: ConfirmFieldsRequest,
    ) -> DocumentResponse:
        doc = self._documents.get(document_id)
        if doc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
        assert_tenant_access(principal, doc.tenant_id)

        updates: dict[str, str] = {}
        for item in payload.fields:
            if item.field_id not in doc.fields:
                raise HTTPException(status_code=404, detail="Extracted field not found")
            if item.field_id in updates:
                raise HTTPException(status_code=422, detail="Duplicate field confirmation")
            field = doc.fields[item.field_id]
            value = field.field_value if item.confirmed_value is None else item.confirmed_value
            try:
                updates[item.field_id] = normalize_field_value(field.field_name, value)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

        confirmed_names: list[str] = []
        for item in payload.fields:
            stored = doc.fields[item.field_id]
            stored.field_value = updates[item.field_id]
            stored.confirmed_by_user = item.confirm
            if item.confirm:
                confirmed_names.append(stored.field_name)

        if doc.fields:
            doc.status = (
                "confirmed"
                if all(f.confirmed_by_user for f in doc.fields.values())
                else "awaiting_confirmation"
            )

        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="document.fields_confirmed",
            resource_type="document",
            resource_id=doc.id,
            metadata={"confirmed_fields": confirmed_names, "document_status": doc.status},
        )
        return self._to_doc_response(doc)

    def get_confirmed_facts(
        self, principal: AuthenticatedPrincipal, document_id: str
    ) -> ConfirmedFactsResponse:
        """Return ONLY user-confirmed facts with source page references for tax-case ingestion."""
        doc = self._documents.get(document_id)
        if doc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
        assert_tenant_access(principal, doc.tenant_id)

        facts: dict[str, dict[str, object]] = {}
        pending = 0
        for f in doc.fields.values():
            if f.confirmed_by_user:
                facts[f.field_name] = {
                    "value": f.field_value,
                    "source_document_id": doc.id,
                    "page_number": f.page_number,
                    "confidence": f"{f.confidence:.4f}",
                }
            else:
                pending += 1

        return ConfirmedFactsResponse(
            document_id=doc.id,
            document_type=doc.classified_type or doc.document_type,
            sha256_hash=doc.sha256_hash,
            confirmed_count=len(facts),
            pending_count=pending,
            facts=facts,
        )

    def reset(self) -> None:
        self._issued_intents.clear()
        self._documents.clear()
        self._jobs.clear()
