from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

ALLOWED_MIME_TYPES = {
    "application/pdf": ".pdf",
    "text/csv": ".csv",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "text/plain": ".txt",
}
SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,120}$")


@dataclass(frozen=True)
class UploadIntent:
    object_key: str
    upload_url: str
    expires_at: datetime
    max_bytes: int
    content_type: str


class PrivateObjectStorage:
    """Generates tenant-scoped object keys and short-lived signed URLs.

    Never accepts arbitrary object-storage paths from the browser.
    """

    def __init__(
        self,
        *,
        endpoint_url: str,
        bucket_name: str,
        ttl_seconds: int = 300,
        max_upload_bytes: int = 15 * 1024 * 1024,
    ) -> None:
        self._endpoint_url = endpoint_url.rstrip("/")
        self._bucket = bucket_name
        self._ttl_seconds = ttl_seconds
        self._max_upload_bytes = max_upload_bytes

    @property
    def ttl_seconds(self) -> int:
        return self._ttl_seconds

    def build_scoped_object_key(
        self, tenant_id: str, document_id: str, content_type: str, filename: str
    ) -> str:
        if content_type not in ALLOWED_MIME_TYPES:
            raise ValueError(f"Unsupported content type: {content_type}")
        if "/" in filename or "\\" in filename or ".." in filename or not SAFE_FILENAME_RE.match(filename):
            raise ValueError("Invalid filename; path segments are not permitted")
        ext = ALLOWED_MIME_TYPES[content_type]
        return f"tenants/{tenant_id}/documents/{document_id}/{uuid.uuid4().hex}{ext}"

    def create_upload_intent(
        self, tenant_id: str, document_id: str, content_type: str, filename: str
    ) -> UploadIntent:
        key = self.build_scoped_object_key(tenant_id, document_id, content_type, filename)
        expires_at = datetime.now(UTC) + timedelta(seconds=self._ttl_seconds)
        upload_url = (
            f"{self._endpoint_url}/{self._bucket}/{key}"
            f"?X-Amz-Expires={self._ttl_seconds}&scope=upload"
        )
        return UploadIntent(
            object_key=key,
            upload_url=upload_url,
            expires_at=expires_at,
            max_bytes=self._max_upload_bytes,
            content_type=content_type,
        )

    def create_download_url(self, tenant_id: str, object_key: str) -> str:
        expected_prefix = f"tenants/{tenant_id}/"
        if not object_key.startswith(expected_prefix) or ".." in object_key:
            raise PermissionError("Object key does not belong to authenticated tenant")
        return (
            f"{self._endpoint_url}/{self._bucket}/{object_key}"
            f"?X-Amz-Expires={self._ttl_seconds}&scope=download"
        )
