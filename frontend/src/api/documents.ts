import type { DocumentItem, JobStatus, UploadIntent } from "../types/documents";

import { API_BASE_URL, authHeaders, handleJson } from "./client";

export async function createUploadIntent(
  documentType: string,
  filename: string,
  contentType: string,
  fileSizeBytes: number
): Promise<UploadIntent> {
  const res = await fetch(`${API_BASE_URL}/documents/upload-intents`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({
      document_type: documentType,
      filename,
      content_type: contentType,
      file_size_bytes: fileSizeBytes,
    }),
  });
  return handleJson<UploadIntent>(res);
}

export async function registerDocument(
  intent: UploadIntent,
  documentType: string,
  filename: string,
  contentBase64: string
): Promise<DocumentItem> {
  const res = await fetch(`${API_BASE_URL}/documents`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({
      document_id: intent.document_id,
      document_type: documentType,
      object_key: intent.object_key,
      filename,
      content_type: intent.content_type,
      content_base64: contentBase64,
    }),
  });
  return handleJson<DocumentItem>(res);
}

export async function triggerExtraction(documentId: string): Promise<JobStatus> {
  const res = await fetch(`${API_BASE_URL}/documents/${documentId}/extract`, {
    method: "POST",
    headers: authHeaders(),
  });
  return handleJson<JobStatus>(res);
}

export async function fetchDocuments(): Promise<DocumentItem[]> {
  const res = await fetch(`${API_BASE_URL}/documents`, { headers: authHeaders() });
  return handleJson<DocumentItem[]>(res);
}

export async function confirmDocumentFields(
  documentId: string,
  fields: Array<{ field_id: string; confirmed_value: string; confirm: boolean }>
): Promise<DocumentItem> {
  const res = await fetch(`${API_BASE_URL}/documents/${documentId}/fields/confirm`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ fields }),
  });
  return handleJson<DocumentItem>(res);
}
