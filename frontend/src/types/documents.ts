export interface UploadIntent {
  document_id: string;
  object_key: string;
  upload_url: string;
  expires_at: string;
  max_bytes: number;
  content_type: string;
}

export interface ExtractedField {
  id: string;
  document_id: string;
  field_name: string;
  field_value: string;
  confidence: string;
  page_number: number;
  needs_review: boolean;
  confirmed_by_user: boolean;
}

export interface DocumentItem {
  id: string;
  tenant_id: string;
  document_type: string;
  classified_type: string | null;
  filename: string;
  object_key: string;
  sha256_hash: string;
  scan_status: string;
  status: string;
  validation_warnings: string[];
  extracted_fields: ExtractedField[];
  created_at: string;
}

export interface JobStatus {
  job_id: string;
  job_type: string;
  resource_id: string;
  status: string;
  attempt_count: number;
  result_summary: Record<string, unknown>;
}
