import type {
  CashFlowSummary,
  Category,
  ImportJob,
  Reconciliation,
  Transaction,
  TransactionListResponse,
} from "../types/accounting";

import { API_BASE_URL, authHeaders, handleJson } from "./client";

export async function fetchCategories(): Promise<Category[]> {
  const res = await fetch(`${API_BASE_URL}/categories`, { headers: authHeaders() });
  return handleJson<Category[]>(res);
}

export async function uploadCsvImport(
  accountId: string,
  filename: string,
  csvContent: string
): Promise<ImportJob> {
  const res = await fetch(`${API_BASE_URL}/imports`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({
      account_id: accountId,
      filename,
      csv_content: csvContent,
    }),
  });
  return handleJson<ImportJob>(res);
}

export async function fetchTransactions(query = "", offset = 0): Promise<TransactionListResponse> {
  const params = new URLSearchParams({ offset: String(offset) });
  if (query) params.set("q", query);
  const res = await fetch(`${API_BASE_URL}/transactions?${params}`, {
    headers: authHeaders(),
  });
  return handleJson<TransactionListResponse>(res);
}

export async function categorizeTransaction(
  transactionId: string,
  categoryId: string
): Promise<Transaction> {
  const res = await fetch(
    `${API_BASE_URL}/transactions/${transactionId}/categorize`,
    {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({ category_id: categoryId }),
    }
  );
  return handleJson<Transaction>(res);
}

export async function runReconciliation(
  accountId: string,
  periodStart: string,
  periodEnd: string
): Promise<Reconciliation> {
  const res = await fetch(`${API_BASE_URL}/reconciliations`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({
      account_id: accountId,
      period_start: periodStart,
      period_end: periodEnd,
    }),
  });
  return handleJson<Reconciliation>(res);
}

export async function fetchCashFlowSummary(): Promise<CashFlowSummary> {
  const res = await fetch(`${API_BASE_URL}/reports/cashflow`, {
    headers: authHeaders(),
  });
  return handleJson<CashFlowSummary>(res);
}
