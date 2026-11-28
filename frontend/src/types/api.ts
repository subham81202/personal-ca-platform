export interface HealthResponse {
  status: string;
  service: string;
  environment: string;
  live_filing_enabled: boolean;
}

export interface ApiErrorEnvelope {
  code: string;
  message: string;
  details: unknown;
  request_id: string;
}
