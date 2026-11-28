import { useCallback, useEffect, useState, type ChangeEvent } from "react";
import {
  confirmDocumentFields,
  createUploadIntent,
  fetchDocuments,
  registerDocument,
  triggerExtraction,
} from "../../api/documents";
import type { DocumentItem } from "../../types/documents";

function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.byteLength; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

export function DocumentsWorkspace() {
  const [docType, setDocType] = useState("form16");
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draftValues, setDraftValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const list = await fetchDocuments();
      setDocuments(list);
      setSelectedId(current => current ?? list[0]?.id ?? null);
      setError(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load documents");
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const selectedDoc = documents.find((d) => d.id === selectedId) ?? null;

  async function handleUpload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    try {
      const contentType = file.type || "application/pdf";
      const intent = await createUploadIntent(docType, file.name, contentType, file.size);
      const b64 = arrayBufferToBase64(await file.arrayBuffer());
      const doc = await registerDocument(intent, docType, file.name, b64);
      await triggerExtraction(doc.id);
      setSelectedId(doc.id);
      await refresh();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Document upload failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirmAll() {
    if (!selectedDoc) return;
    setBusy(true);
    try {
      const payload = selectedDoc.extracted_fields.map((f) => ({
        field_id: f.id,
        confirmed_value: draftValues[f.id] ?? f.field_value,
        confirm: true,
      }));
      await confirmDocumentFields(selectedDoc.id, payload);
      await refresh();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Confirmation failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <header className="page-header">
        <div>
          <h1>Document review</h1>
          <p>
            Upload Form 16 or investment proofs to private storage, inspect extracted fields with page
            references, and confirm facts before they enter your tax case.
          </p>
        </div>
      </header>

      {error && (
        <div role="alert" className="error-message">
          {error}
        </div>
      )}

      <section className="card">
        <h2>Secure Document Upload</h2>
        <div className="toolbar">
          <select className="select" aria-label="Document type" value={docType} onChange={(e) => setDocType(e.target.value)}>
            <option value="form16">Form 16 (Salary &amp; TDS)</option>
            <option value="interest_certificate">Bank Interest Certificate</option>
            <option value="investment_proof_80c">Section 80C Proof</option>
            <option value="health_insurance_80d">Section 80D Health Insurance</option>
          </select>
          <input
            type="file" aria-label="Upload document"
            accept=".pdf,.png,.jpg,.jpeg,.csv,.txt"
            disabled={busy}
            onChange={handleUpload}
          />
        </div>
      </section>

      <section className="card">
        <h2>Uploaded Documents ({documents.length})</h2>
        <div className="table-scroll"><table className="data-table">
          <thead>
            <tr>
              <th>Filename</th>
              <th>Type</th>
              <th>SHA-256</th>
              <th>Scan</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {documents.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ color: "#64748b" }}>
                  No documents uploaded yet.
                </td>
              </tr>
            ) : (
              documents.map((doc) => (
                <tr key={doc.id}>
                  <td>{doc.filename}</td>
                  <td>{doc.classified_type ?? doc.document_type}</td>
                  <td><code>{doc.sha256_hash.slice(0, 12)}…</code></td>
                  <td><span className="badge badge-ok">{doc.scan_status}</span></td>
                  <td>
                    <span className={`badge ${doc.status === "confirmed" ? "badge-ok" : "badge-warn"}`}>
                      {doc.status}
                    </span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => setSelectedId(doc.id)}
                    >
                      Review Fields
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table></div>
      </section>

      {selectedDoc && (
        <section className="card result-panel">
          <div className="toolbar" style={{ justifyContent: "space-between" }}>
            <h2 style={{ margin: 0 }}>Extracted Fields — {selectedDoc.filename}</h2>
            <button
              type="button"
              className="btn"
              disabled={busy || selectedDoc.extracted_fields.length === 0}
              onClick={() => void handleConfirmAll()}
            >
              Confirm All Fields for Tax Case
            </button>
          </div>
          {selectedDoc.validation_warnings.length > 0 && (
            <div style={{ marginBottom: "0.85rem", color: "#92400e", fontSize: "0.88rem" }}>
              {selectedDoc.validation_warnings.map((w, i) => (
                <div key={i}>⚠ {w}</div>
              ))}
            </div>
          )}
          <div className="table-scroll"><table className="data-table">
            <thead>
              <tr>
                <th>Field</th>
                <th>Extracted Value (Editable)</th>
                <th>Source Page</th>
                <th>Confidence</th>
                <th>Confirmed</th>
              </tr>
            </thead>
            <tbody>
              {selectedDoc.extracted_fields.map((f) => (
                <tr key={f.id}>
                  <td><code>{f.field_name}</code></td>
                  <td>
                    <input
                      className="input"
                      aria-label={f.field_name}
                      value={draftValues[f.id] ?? f.field_value}
                      onChange={(e) =>
                        setDraftValues((prev) => ({ ...prev, [f.id]: e.target.value }))
                      }
                    />
                  </td>
                  <td>Page {f.page_number}</td>
                  <td>
                    <span className={`badge ${f.needs_review ? "badge-warn" : "badge-ok"}`}>
                      {(Number(f.confidence) * 100).toFixed(0)}%{f.needs_review ? " (Review)" : ""}
                    </span>
                  </td>
                  <td>{f.confirmed_by_user ? "Yes" : "Pending"}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </section>
      )}
    </div>
  );
}
