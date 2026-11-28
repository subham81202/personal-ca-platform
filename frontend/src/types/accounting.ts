export interface Category {
  id: string;
  tenant_id: string;
  name: string;
  category_type: "income" | "expense" | "deduction" | "transfer";
}

export interface ImportRowError {
  row_number: number;
  field: string;
  message: string;
}

export interface ImportJob {
  id: string;
  tenant_id: string;
  account_id: string;
  filename: string;
  status: string;
  total_rows: number;
  imported_count: number;
  duplicate_count: number;
  error_count: number;
  errors: ImportRowError[];
  created_at: string;
}

export interface Transaction {
  id: string;
  tenant_id: string;
  account_id: string;
  source_ref: string;
  amount: string;
  transaction_date: string;
  description: string;
  category_id: string | null;
  category_name: string | null;
  status: string;
}

export interface TransactionListResponse {
  items: Transaction[];
  total: number;
  limit: number;
  offset: number;
}

export interface Reconciliation {
  id: string;
  account_id: string;
  period_start: string;
  period_end: string;
  status: string;
  total_transactions: number;
  matched_count: number;
  uncategorized_count: number;
  net_amount: string;
  completed_at: string;
}

export interface CashFlowSummary {
  currency: string;
  total_inflow: string;
  total_outflow: string;
  net_cash_flow: string;
  uncategorized_count: number;
  by_category: Array<{
    category_name: string;
    category_type: string;
    total_amount: string;
    transaction_count: number;
  }>;
  by_month: Array<{
    month: string;
    inflow: string;
    outflow: string;
    net: string;
  }>;
}
