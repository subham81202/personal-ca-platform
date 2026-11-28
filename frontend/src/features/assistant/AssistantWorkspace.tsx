import { requestJson } from "../../api/client";
import { useState } from "react";

interface Citation {
  source_id: string;
  title: string;
  source_url: string;
  effective_period: string;
  content_hash: string;
}

interface AssistantResponse {
  answer: string;
  applicable_tax_period: string;
  citations: Citation[];
  assumptions: string[];
  unresolved_questions: string[];
  escalation_required: boolean;
  escalation_reason: string | null;
  pii_redacted_before_model: boolean;
  tools_invoked: string[];
  disclaimer: string;
}

const SAMPLE_QUESTIONS = [
  "What is Tax Year 2026-27 under the Income-tax Act, 2025?",
  "Who is eligible to file ITR-1 (Sahaj)?",
  "How do the New and Old tax regimes compare for salaried individuals?",
  "Can I report cryptocurrency gains in ITR-1?",
];

export function AssistantWorkspace() {
  const [question, setQuestion] = useState(SAMPLE_QUESTIONS[0]);
  const [response, setResponse] = useState<AssistantResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleAsk(qText?: string) {
    const query = (qText ?? question).trim();
    if (!query) return;
    setBusy(true);
    setError(null);
    try {
      setResponse(null);
      setResponse(await requestJson<AssistantResponse>("/assistant/questions", "POST", {
        question: query, tax_period: "TY-2026-27",
      }));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to query assistant");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <header className="page-header">
        <div>
          <h1>Tax assistant</h1>
          <p>
            Source-grounded Indian tax guidance with validated official citations, PII redaction,
            and automatic CA escalation for complex topics.
          </p>
        </div>
      </header>

      <section className="card">
        <h2>Ask a Tax Question</h2>
        <div className="toolbar">
          {SAMPLE_QUESTIONS.map((sq) => (
            <button
              key={sq} disabled={busy}
              type="button"
              className="btn btn-secondary"
              style={{ fontSize: "0.78rem" }}
              onClick={() => {
                setQuestion(sq);
                void handleAsk(sq);
              }}
            >
              {sq}
            </button>
          ))}
        </div>
        <div className="toolbar">
          <input
            className="input"
            style={{ flex: 1 }}
            aria-label="Tax question" value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about ITR-1 eligibility, Tax Year 2026-27, regimes..."
          />
          <button type="button" className="btn" aria-busy={busy} disabled={busy || !question.trim()} onClick={() => void handleAsk()}>
            {busy ? "Searching..." : "Ask Assistant"}
          </button>
        </div>
      </section>

      {error && (
        <div role="alert" className="error-message">
          {error}
        </div>
      )}

      {response && (
        <section className="card result-panel">
          {response.escalation_required && (
            <div
              style={{
                background: "#fef3c7",
                color: "#92400e",
                padding: "0.75rem 1rem",
                borderRadius: 6,
                marginBottom: "1rem",
                fontSize: "0.88rem",
              }}
            >
              <strong>CA Escalation Recommended:</strong> {response.escalation_reason}
            </div>
          )}
          <p style={{ marginTop: 0 }}>{response.answer}</p>

          {response.citations.length > 0 && (
            <div style={{ marginTop: "1rem" }}>
              <div className="kpi-label">Validated Official Citations</div>
              <ul>
                {response.citations.map((c) => (
                  <li key={c.source_id} style={{ fontSize: "0.88rem" }}>
                    <a href={c.source_url} target="_blank" rel="noreferrer">
                      {c.title}
                    </a>{" "}
                    ({c.effective_period} • <code>{c.content_hash.slice(0, 10)}</code>)
                  </li>
                ))}
              </ul>
            </div>
          )}

          <p style={{ fontSize: "0.78rem", color: "#64748b", marginBottom: 0 }}>
            {response.disclaimer}
          </p>
        </section>
      )}
    </div>
  );
}
