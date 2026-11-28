# Security Threat Model (STRIDE)

**Project:** AI-Powered Personal CA Platform (India-First)  
**Version:** 1.0-RC1  

| Threat (STRIDE) | Target Component | Mitigating Controls Implemented | Verification Test |
| :--- | :--- | :--- | :--- |
| **Spoofing** | OIDC Auth / JWT | Managed OIDC JWKS signature verification (`RS256`/`ES256`), strict `iss`/`aud`/`exp`, mandatory MFA (`amr` check), dev bypass forbidden outside `development`. | `test_foundation.py`, `test_tenant_isolation_and_audit.py` |
| **Tampering** | Audit Logs & Tax Rules | PostgreSQL `BEFORE UPDATE OR DELETE` trigger on `audit_events`; SHA-256 rule-pack checksums stored per `tax_calculations` row. | `test_schema_invariants.py` |
| **Repudiation** | Return Draft Approval | Explicit `ReturnDraftApproveRequest` confirmation flags + immutable `audit_events` with `actor_id`, `request_id`, and UTC timestamp. | `test_planning_and_returns.py` |
| **Information Disclosure** | Multi-Tenant Data & PAN | Tenant ID derived strictly from verified JWT; `assert_tenant_access()` + PostgreSQL `FORCE ROW LEVEL SECURITY` on 26 tables; Fernet PAN encryption + blind index; PII redaction before logs and LLM calls. | `test_tenant_isolation_and_audit.py`, `test_ai_assistant_eval.py` |
| **Denial of Service** | Public API & OCR Workers | Sliding-window `RateLimitMiddleware` (`429`), 15 MB upload size cap, malware scanner gate before OCR. | `test_full_e2e_release_gate.py`, `test_document_security.py` |
| **Elevation of Privilege** | AI Tools & Live Filing | Read-only AI tool registry (no SQL/shell/write access); `LIVE_FILING_ENABLED=false` hard boot guard; prompt-injection detection. | `test_ai_assistant_eval.py`, `test_foundation.py` |
