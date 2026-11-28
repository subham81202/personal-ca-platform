import type { RegimeComparison, TaxCase, TaxpayerInputs } from "../types/tax";

import { API_BASE_URL, authHeaders, handleJson } from "./client";

export async function createTaxCase(
  inputs: Partial<TaxpayerInputs>,
  sourceDocumentId?: string
): Promise<TaxCase> {
  const res = await fetch(`${API_BASE_URL}/tax-cases`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({
      financial_year: "TY-2026-27",
      source_document_id: sourceDocumentId || null,
      inputs,
    }),
  });
  return handleJson<TaxCase>(res);
}

export async function compareRegimes(taxCaseId: string): Promise<RegimeComparison> {
  const res = await fetch(`${API_BASE_URL}/tax-cases/${taxCaseId}/compare-regimes`, {
    method: "POST",
    headers: authHeaders(),
  });
  return handleJson<RegimeComparison>(res);
}
