import { useCallback, useEffect, useState, type ChangeEvent } from "react";
import {
  categorizeTransaction,
  fetchCashFlowSummary,
  fetchCategories,
  fetchTransactions,
  runReconciliation,
  uploadCsvImport,
} from "../../api/accounting";
import type {
  CashFlowSummary,
  Category,
  ImportJob,
  Reconciliation,
  Transaction,
} from "../../types/accounting";

function formatInr(amountStr: string): string {
  const num = Number(amountStr);
  if (Number.isNaN(num)) return amountStr;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
  }).format(num);
}

export function AccountingWorkspace() {
  const [accountId, setAccountId] = useState("primary-savings-01");
  const [categories, setCategories] = useState<Category[]>([]);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [cashflow, setCashflow] = useState<CashFlowSummary | null>(null);
  const [lastImport, setLastImport] = useState<ImportJob | null>(null);
  const [lastReconciliation, setLastReconciliation] = useState<Reconciliation | null>(null);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState({ total: 0, limit: 50, offset: 0, query: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const refreshAll = useCallback(async (query = "", offset = 0) => {
    try {
      const [cats, txResp, cf] = await Promise.all([
        fetchCategories(),
        fetchTransactions(query, offset),
        fetchCashFlowSummary(),
      ]);
      setCategories(cats);
      setTransactions(txResp.items);
      setPage({ total: txResp.total, limit: txResp.limit, offset: txResp.offset, query });
      setCashflow(cf);
      setError(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load accounting data");
    }
  }, []);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  async function handleFileUpload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    try {
      const text = await file.text();
      const job = await uploadCsvImport(accountId, file.name, text);
      setLastImport(job);
      await refreshAll(search);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "CSV import failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleCategorize(txId: string, categoryId: string) {
    if (!categoryId) return;
    try {
      await categorizeTransaction(txId, categoryId);
      await refreshAll(search);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Unable to update category");
    }
  }

  async function handleReconcile() {
    setBusy(true);
    try {
      const rec = await runReconciliation(accountId, "2026-04-01", "2027-03-31");
      setLastReconciliation(rec);
      await refreshAll(search);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Reconciliation failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <header className="page-header">
        <div>
          <h1>Cash flow</h1>
          <p>Import bank CSV statements, categorize tax-relevant items, and reconcile Tax Year 2026–27.</p>
        </div>
        <button type="button" className="btn" disabled={busy} onClick={handleReconcile}>
          Run TY 2026–27 Reconciliation
        </button>
      </header>

      {error && (
        <div role="alert" className="error-message">
          {error}
        </div>
      )}

      {cashflow && (
        <section className="kpi-grid" aria-label="Cash flow summary">
          <div className="card">
            <div className="kpi-label">Total Inflow</div>
            <div className="kpi-value money-pos">{formatInr(cashflow.total_inflow)}</div>
          </div>
          <div className="card">
            <div className="kpi-label">Total Outflow</div>
            <div className="kpi-value money-neg">{formatInr(cashflow.total_outflow)}</div>
          </div>
          <div className="card">
            <div className="kpi-label">Net Cash Flow</div>
            <div className="kpi-value">{formatInr(cashflow.net_cash_flow)}</div>
          </div>
          <div className="card">
            <div className="kpi-label">Uncategorized Items</div>
            <div className="kpi-value">{cashflow.uncategorized_count}</div>
          </div>
        </section>
      )}

      <section className="card">
        <h2>Import Bank CSV Statement</h2>
        <div className="toolbar">
          <label>
            Account ID:{" "}
            <input
              className="input"
              value={accountId}
              onChange={(e) => setAccountId(e.target.value)}
            />
          </label>
          <input type="file" aria-label="Import bank statement" accept=".csv,text/csv" onChange={handleFileUpload} disabled={busy} />
        </div>
        {lastImport && (
          <p style={{ margin: 0, fontSize: "0.88rem" }}>
            Last import (<strong>{lastImport.filename}</strong>): {lastImport.imported_count} imported,{" "}
            {lastImport.duplicate_count} duplicates skipped, {lastImport.error_count} row errors.
          </p>
        )}
        {lastReconciliation && (
          <p style={{ margin: "0.5rem 0 0", fontSize: "0.88rem" }}>
            Reconciliation status: <span className="badge">{lastReconciliation.status}</span> —{" "}
            {lastReconciliation.matched_count} matched, {lastReconciliation.uncategorized_count} uncategorized.
          </p>
        )}
        {!!lastImport?.errors.length && (
          <details><summary>Import row errors</summary><ul>
            {lastImport.errors.map((issue, index) =>
              <li key={index}>Row {issue.row_number}, {issue.field}: {issue.message}</li>
            )}
          </ul></details>
        )}
      </section>

      <section className="card">
        <div className="toolbar" style={{ justifyContent: "space-between" }}>
          <h2 style={{ margin: 0 }}>Transactions ({page.total})</h2>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            <input
              className="input"
              aria-label="Search transactions" placeholder="Search description or ref..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => void refreshAll(search)}
            >
              Filter
            </button>
          </div>
        </div>
        <div className="table-scroll"><table className="data-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Description</th>
              <th>Reference</th>
              <th>Category</th>
              <th>Status</th>
              <th className="num-cell">Amount (INR)</th>
            </tr>
          </thead>
          <tbody>
            {transactions.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ color: "#64748b" }}>
                  No transactions yet. Upload a CSV statement (e.g., <code>sample_bank_statement_ty2026_27.csv</code>) to begin.
                </td>
              </tr>
            ) : (
              transactions.map((tx) => {
                const isNeg = tx.amount.startsWith("-");
                return (
                  <tr key={tx.id}>
                    <td>{tx.transaction_date}</td>
                    <td>{tx.description}</td>
                    <td><code>{tx.source_ref}</code></td>
                    <td>
                      <select
                        className="select"
                        aria-label={`Category for ${tx.description}`}
                        value={tx.category_id ?? ""}
                        onChange={(e) => void handleCategorize(tx.id, e.target.value)}
                      >
                        <option value="" disabled>Uncategorized</option>
                        {categories.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <span className={`badge ${tx.status === "reconciled" ? "badge-ok" : "badge-warn"}`}>
                        {tx.status}
                      </span>
                    </td>
                    <td className={`num-cell ${isNeg ? "money-neg" : "money-pos"}`}>
                      {formatInr(tx.amount)}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table></div>
        {page.total > page.limit && <div className="toolbar">
          <button className="btn btn-secondary" disabled={page.offset === 0} onClick={() => void refreshAll(page.query, page.offset - page.limit)}>Previous page</button>
          <span>{page.offset + 1}–{page.offset + transactions.length} of {page.total}</span>
          <button className="btn btn-secondary" disabled={page.offset + page.limit >= page.total} onClick={() => void refreshAll(page.query, page.offset + page.limit)}>Next page</button>
        </div>}
      </section>
    </div>
  );
}
