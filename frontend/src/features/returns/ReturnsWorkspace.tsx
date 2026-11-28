import { requestJson } from "../../api/client";
import { ReturnCover } from "./ReturnCover";
import { Icon } from "../../components/Icon";
import type { NavSection } from "../../components/AppShell";
import { useEffect, useState } from "react";

interface ComplianceTask {
  id: string;
  title: string;
  due_date: string;
  verification_note: string;
  category: string;
  status: string;
}

interface ReturnDraft {
  id: string;
  tax_case_id: string;
  form_type: string;
  regime: string;
  status: string;
  rule_pack_version: string;
  review_payload: Record<string, unknown>;
  approved_at: string | null;
}

export function ReturnsWorkspace({ onNavigate }: { onNavigate: (section: NavSection) => void }) {
  const [tasks, setTasks] = useState<ComplianceTask[]>([]);
  const [drafts, setDrafts] = useState<ReturnDraft[]>([]);
  const [exportJson, setExportJson] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [review, setReview] = useState<ReturnDraft | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [figures, setFigures] = useState(false);
  const [scope, setScope] = useState(false);
  const [busy, setBusy] = useState(false);
  const [phase, setPhase] = useState<"loading" | "ready" | "unavailable">("loading");

  async function refresh() {
    setPhase("loading");
    try {
      const [tasks, drafts] = await Promise.all([
        requestJson<ComplianceTask[]>("/compliance/tasks"),
        requestJson<ReturnDraft[]>("/returns/drafts"),
      ]);
      setTasks(tasks);
      setDrafts(drafts);
      setPhase("ready");
    } catch {
      setPhase("unavailable");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function runAction(action: () => Promise<void>) {
    setError(null);
    setBusy(true);
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  async function openReview(draft: ReturnDraft) {
    setReview(null);
    setExportJson(null);
    const validation = await requestJson<{ valid: boolean; errors: string[]; warnings: string[] }>(
      `/returns/drafts/${draft.id}/validate`, "POST"
    );
    if (!validation.valid) throw new Error(validation.errors.join(", "));
    setWarnings(validation.warnings);
    setFigures(false);
    setScope(false);
    setReview(draft);
    await refresh();
  }

  async function exportDraft(id: string) {
    const data = await requestJson(`/returns/drafts/${id}/export`);
    setExportJson(JSON.stringify(data, null, 2));
  }

  return (
    <div>
      <ReturnCover onNavigate={onNavigate}/>
      <div className="quick-links">
        <button onClick={() => onNavigate("documents")}><span className="tile-icon"><Icon name="documents"/></span><span><strong>Review documents</strong><small>Form 16 and investment proofs</small></span><Icon name="arrow"/></button>
        <button onClick={() => onNavigate("assistant")}><span className="tile-icon"><Icon name="assistant"/></span><span><strong>Ask the tax assistant</strong><small>Guidance with official sources</small></span><Icon name="arrow"/></button>
      </div>
      {phase === "unavailable" && <div className="connection" role="status"><span>Couldn’t load deadlines and drafts.</span><button className="text-button" onClick={() => void refresh()}>Retry</button></div>}

      {error && (
        <div role="alert" className="error-message">
          {error}
        </div>
      )}

      <section className="card">
        <h2 className="section-title"><Icon name="calendar"/>Compliance reminders</h2>
        <p className="compliance-note" id="compliance-note">Verify current statutory due dates on <a href="https://www.incometax.gov.in/">incometax.gov.in</a> before relying on deadlines.</p>
        <div className="table-scroll" role="region" aria-label="Compliance reminders" tabIndex={0}><table className="data-table" aria-describedby="compliance-note">
          <thead>
            <tr>
              <th>Due Date</th>
              <th>Task</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {tasks.length === 0 && <tr><td colSpan={4} className="empty-row">{phase === "loading" ? "Loading reminders…" : phase === "unavailable" ? "Reminders are unavailable." : "No reminders scheduled for this tax year."}</td></tr>}
            {tasks.map((t) => (
              <tr key={t.id}>
                <td><code>{t.due_date}</code></td>
                <td>{t.title}</td>
                <td>
                  <span className={`badge ${t.status === "completed" ? "badge-ok" : "badge-warn"}`}>
                    {t.status}
                  </span>
                </td>
                <td>
                  {t.status !== "completed" && (
                    <button
                      type="button"
                      className="btn btn-secondary"
                      disabled={busy}
                      onClick={() => void runAction(async () => {
                        await requestJson(`/compliance/tasks/${t.id}/complete`, "POST");
                        await refresh();
                      })}
                    >
                      Mark Complete
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table></div>
      </section>

      <section className="card">
        <h2 className="section-title"><Icon name="file"/>Return drafts {phase === "ready" && <span className="count">{drafts.length}</span>}</h2>
        <div className="table-scroll"><table className="data-table">
          <thead>
            <tr>
              <th>Form</th>
              <th>Regime</th>
              <th>Rule Pack</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {drafts.length === 0 ? (
              <tr>
                <td colSpan={5} className="empty-row">
                  {phase === "loading" ? "Loading drafts…" : phase === "unavailable" ? "Drafts are unavailable." : "No return drafts yet. Generated ITR-1 drafts will appear here for review."}
                </td>
              </tr>
            ) : (
              drafts.map((d) => (
                <tr key={d.id}>
                  <td>{d.form_type}</td>
                  <td>{d.regime}</td>
                  <td><code>{d.rule_pack_version}</code></td>
                  <td>
                    <span className={`badge ${d.status === "approved" ? "badge-ok" : "badge-warn"}`}>
                      {d.status}
                    </span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn"
                      disabled={busy}
                      onClick={() => void runAction(() => d.status === "approved" ? exportDraft(d.id) : openReview(d))}
                    >
                      {d.status === "approved" ? "Export draft" : "Review draft"}
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table></div>
      </section>

      {review && (
        <section className="card">
          <h2>Review draft figures</h2>
          <pre style={{ overflowX: "auto" }}>{JSON.stringify(review.review_payload, null, 2)}</pre>
          <ul>{warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>
          <p><label><input type="checkbox" checked={figures} onChange={e => setFigures(e.target.checked)} /> I reviewed these figures.</label></p>
          <p><label><input type="checkbox" checked={scope} onChange={e => setScope(e.target.checked)} /> I approve draft export only. This does not file my return.</label></p>
          <button className="btn" disabled={busy || !figures || !scope} onClick={() => void runAction(async () => {
            await requestJson(`/returns/drafts/${review.id}/approve`, "POST", {
              confirm_reviewed_figures: figures, confirm_not_live_filing: scope,
            });
            setReview(null);
            await refresh();
          })}>Approve draft</button>
        </section>
      )}
      {exportJson && (
        <section className="card result-panel">
          <h2>Exported Draft JSON (Draft Only — Not Filed)</h2>
          <pre style={{ fontSize: "0.8rem", overflowX: "auto", background: "#f8fafc", padding: "1rem" }}>
            {exportJson}
          </pre>
        </section>
      )}
    </div>
  );
}
