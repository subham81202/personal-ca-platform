import type { HealthResponse } from "../types/api";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}`);
  }
  return (await response.json()) as HealthResponse;
}

export function authHeaders(): HeadersInit {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
  };
  if (import.meta.env.DEV) {
    headers.Authorization = `Bearer ${import.meta.env.VITE_DEV_AUTH_TOKEN ?? "local-dev-only-never-use-in-prod"}`;
  }
  return headers;
}

export async function requestJson<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(API_BASE_URL + path, {
    method,
    headers: authHeaders(),
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return handleJson<T>(response);
}

export async function handleJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const issue = await response.json().catch(() => null);
    const fields = issue?.details;
    const detail = Array.isArray(fields)
      ? fields.map(field => `${field.loc?.slice(-1)[0]}: ${field.msg}`).join(", ")
      : "";
    throw new Error(detail || issue?.message || `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}
