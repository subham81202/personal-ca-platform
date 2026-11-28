import { requestJson } from "../../api/client";
import { fetchDocuments } from "../../api/documents";
import type { DocumentItem } from "../../types/documents";
import { useEffect, useState } from "react";
import { compareRegimes, createTaxCase } from "../../api/tax";
import type { RegimeComparison, TaxCalculationReport } from "../../types/tax";

function formatInr(amountStr: string): string {
  const num = Number(amountStr);
  if (Number.isNaN(num)) return amountStr;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
  }).format(num);
}

function RegimeCard({
  report,
  recommended,
}: {
  report: TaxCalculationReport;
  recommended: boolean;
}) {
  return (
    <div
      className="card"
      style={{
        borderColor: recommended ? "#0f766e" : undefined,
        borderWidth: recommended ? 2 : 1,
      }}
    >
      <div className="toolbar" style={{ justifyContent: "space-between", marginBottom: "0.5rem" }}>
        <h2 style={{ margin: 0 }}>{report.regime_label}</h2>
        {recommended && <span className="badge badge-ok">Lower Tax</span>}
      </div>
      <div className="table-scroll"><table className="data-table">
        <tbody>
          <tr>
            <td>Gross Salary</td>
            <td className="num-cell">{formatInr(report.gross_salary)}</td>
          </tr>
          <tr>
            <td>Standard Deduction</td>
            <td className="num-cell">-{formatInr(report.standard_deduction)}</td>
          </tr>
          <tr>
            <td>Chapter VI-A Deductions</td>
            <td className="num-cell">-{formatInr(report.chapter_via_deductions)}</td>
          </tr>
          <tr>
            <td><strong>Taxable Income (Rounded)</strong></td>
            <td className="num-cell"><strong>{formatInr(report.taxable_income_rounded)}</strong></td>
          </tr>
          <tr>
            <td>Slab Tax</td>
            <td className="num-cell">{formatInr(report.slab_tax)}</td>
          </tr>
          <tr>
            <td>Rebate / Marginal Relief</td>
            <td className="num-cell">
              -{formatInr(String(Number(report.rebate_amount) + Number(report.marginal_relief)))}
            </td>
          </tr>
          <tr>
            <td>Health &amp; Education Cess (4%)</td>
            <td className="num-cell">{formatInr(report.health_education_cess)}</td>
          </tr>
          <tr>
            <td><strong>Total Tax Liability</strong></td>
            <td className="num-cell"><strong>{formatInr(report.total_tax_liability)}</strong></td>
          </tr>
          <tr>
            <td>TDS / Tax Paid</td>
            <td className="num-cell">{formatInr(report.total_tax_paid)}</td>
          </tr>
          <tr>
            <td><strong>{Number(report.refund_due) > 0 ? "Estimated Refund" : "Net Tax Payable"}</strong></td>
            <td className={`num-cell ${Number(report.refund_due) > 0 ? "money-pos" : "money-neg"}`}>
              <strong>
                {Number(report.refund_due) > 0
                  ? formatInr(report.refund_due)
                  : formatInr(report.net_tax_payable)}
              </strong>
            </td>
          </tr>
        </tbody>
      </table></div>
    </div>
  );
}

export function TaxEngineWorkspace({ openReturns }: { openReturns: () => void }) {
  const [grossSalary, setGrossSalary] = useState("1500000.00");
  const [savingsInterest, setSavingsInterest] = useState("12400.00");
  const [ded80c, setDed80c] = useState("150000.00");
  const [ded80d, setDed80d] = useState("25000.00");
  const [tdsPaid, setTdsPaid] = useState("110000.00");
  const [comparison, setComparison] = useState<RegimeComparison | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [source, setSource] = useState("");
  useEffect(() => {
    void fetchDocuments().then(list => setDocuments(list.filter(doc =>
      doc.extracted_fields.some(field => field.confirmed_by_user)
    ))).catch(() => setError("Could not load confirmed documents."));
  }, []);

  async function createDraft(regime: string) {
    if (!comparison) return;
    setBusy(true);
    setError(null);
    try {
      await requestJson("/returns/drafts", "POST", { tax_case_id: comparison.tax_case_id, regime });
      openReturns();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create draft");
    } finally {
      setBusy(false);
    }
  }

  async function handleCalculate() {
    setBusy(true);
    setError(null);
    try {
      setComparison(null);
      const tc = await createTaxCase(source ? {} : {
        gross_salary: grossSalary,
        savings_interest: savingsInterest,
        deduction_80c: ded80c,
        deduction_80d: ded80d,
        tds_paid: tdsPaid,
      }, source);
      const comp = await compareRegimes(tc.id);
      setComparison(comp);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Tax calculation failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <header className="page-header">
        <div>
          <h1>Tax calculator</h1>
          <p>
            Test-only calculation. Compare your ITR-1 estimate under the old and new regimes using your income, deductions and tax already paid.
          </p>
        </div>
        <button type="button" className="btn" aria-busy={busy} disabled={busy} onClick={() => void handleCalculate()}>
          {busy ? "Calculating..." : "Calculate & Compare Regimes"}
        </button>
      </header>

      {error && (
        <div role="alert" className="error-message">
          {error}
        </div>
      )}

      <section className="card">
        <h2>Income and deductions (INR)</h2>
        <label>Income source <select disabled={busy} value={source} onChange={e => { setComparison(null); setSource(e.target.value); }}>
          <option value="">Manual entry</option>
          {documents.map(doc => <option key={doc.id} value={doc.id}>{doc.filename}</option>)}
        </select></label>
        {source ? <p>Uses confirmed document amounts. Other amounts default to zero.</p> :
        <fieldset disabled={busy} className="kpi-grid" onChange={() => setComparison(null)}>
          <div>
            <label className="kpi-label" htmlFor="grossSalary">Gross Salary</label>
            <input className="input" id="grossSalary" inputMode="decimal" style={{ width: "100%" }} value={grossSalary} onChange={(e) => setGrossSalary(e.target.value)} />
          </div>
          <div>
            <label className="kpi-label" htmlFor="savingsInterest">Savings Interest</label>
            <input className="input" id="savingsInterest" inputMode="decimal" style={{ width: "100%" }} value={savingsInterest} onChange={(e) => setSavingsInterest(e.target.value)} />
          </div>
          <div>
            <label className="kpi-label" htmlFor="ded80c">Section 80C (Old Regime)</label>
            <input className="input" id="ded80c" inputMode="decimal" style={{ width: "100%" }} value={ded80c} onChange={(e) => setDed80c(e.target.value)} />
          </div>
          <div>
            <label className="kpi-label" htmlFor="ded80d">Section 80D (Old Regime)</label>
            <input className="input" id="ded80d" inputMode="decimal" style={{ width: "100%" }} value={ded80d} onChange={(e) => setDed80d(e.target.value)} />
          </div>
          <div>
            <label className="kpi-label" htmlFor="tdsPaid">TDS Paid</label>
            <input className="input" id="tdsPaid" inputMode="decimal" style={{ width: "100%" }} value={tdsPaid} onChange={(e) => setTdsPaid(e.target.value)} />
          </div>
        </fieldset>}
      </section>

      {comparison && (
        <>
          <section className="card result-panel" style={{ background: "#f0fdfa", borderColor: "#99f6e4" }}>
            <div className="toolbar" style={{ justifyContent: "space-between", marginBottom: "0.4rem" }}>
              <strong>{comparison.summary_note}</strong>
              <span className="badge badge-warn">
                Rule Pack {comparison.new_regime.rule_pack_version} ({comparison.new_regime.rule_pack_status})
              </span>
            </div>
            <div style={{ fontSize: "0.82rem", color: "#475569" }}>
              Checksum: <code>{comparison.new_regime.rule_pack_checksum.slice(0, 16)}…</code> •{" "}
              {comparison.new_regime.warnings.join(" ")}
            </div>
          </section>

          <div className="comparison-grid">
            <RegimeCard
              report={comparison.new_regime}
              recommended={Number(comparison.tax_savings_amount) > 0 && comparison.recommended_regime === "new"}
            />
            <RegimeCard
              report={comparison.old_regime}
              recommended={Number(comparison.tax_savings_amount) > 0 && comparison.recommended_regime === "old"}
            />
          </div>
          <div className="toolbar">{["new", "old"].map(regime =>
            <button key={regime} className="btn" disabled={busy} onClick={() => void createDraft(regime)}>
              Create {regime} regime draft
            </button>
          )}</div>
        </>
      )}
    </div>
  );
}
