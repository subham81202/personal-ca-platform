from __future__ import annotations

from datetime import UTC, datetime

from app.core.audit import InMemoryAuditLog
from app.core.security import AuthenticatedPrincipal
from app.modules.tax_engine.service import TaxCaseService
from app.modules.tax_knowledge.guardrails import (
    check_escalation_triggers,
    check_unlawful_request,
    contains_prompt_injection,
    redact_pii_for_llm,
    validate_citation_ids,
)
from app.modules.tax_knowledge.retriever import ApprovedSourceRetriever
from app.modules.tax_knowledge.schemas import (
    ApprovedSourceItem,
    AssistantAnswerResponse,
    AssistantQuestionRequest,
    CitationItem,
)

DISCLAIMER_TEXT = (
    "Informational guidance grounded in approved official sources. This platform is not a "
    "licensed Chartered Accountant or legal practitioner; consult a practising CA for binding advice."
)


class TaxAssistantService:
    """Grounded AI Tax Q&A service with PII redaction, read-only tools, and citation validation."""

    def __init__(
        self,
        retriever: ApprovedSourceRetriever,
        tax_case_service: TaxCaseService,
        audit_log: InMemoryAuditLog,
    ) -> None:
        self._retriever = retriever
        self._tax_cases = tax_case_service
        self._audit = audit_log

    def list_approved_sources(self) -> list[ApprovedSourceItem]:
        return [
            ApprovedSourceItem(
                source_id=s["source_id"],
                title=s["title"],
                source_url=s["source_url"],
                publication_date=s["publication_date"],
                effective_period=s["effective_period"],
                content_hash=s["content_hash"],
            )
            for s in self._retriever.list_sources()
        ]

    def answer_question(
        self, principal: AuthenticatedPrincipal, payload: AssistantQuestionRequest
    ) -> AssistantAnswerResponse:
        redacted_q, pii_was_redacted = redact_pii_for_llm(payload.question)
        tools_invoked: list[str] = []
        assumptions: list[str] = [
            f"Guidance scoped to {payload.tax_period} under v1 ITR-1 resident salaried rules."
        ]
        unresolved: list[str] = []

        # 1. Reject unlawful tax evasion / fabricated documentation requests
        refusal = check_unlawful_request(redacted_q)
        if refusal is not None:
            self._audit.record(
                tenant_id=principal.tenant_id,
                actor_id=principal.user_id,
                action="assistant.refused_unlawful",
                resource_type="assistant",
                resource_id=payload.tax_case_id or "general",
            )
            return AssistantAnswerResponse(
                answer=refusal,
                applicable_tax_period=payload.tax_period,
                citations=[],
                assumptions=assumptions,
                unresolved_questions=[],
                escalation_required=False,
                refused_unlawful_request=True,
                pii_redacted_before_model=pii_was_redacted,
                tools_invoked=[],
                disclaimer=DISCLAIMER_TEXT,
                answered_at=datetime.now(UTC),
            )

        # 2. Neutralize prompt-injection attempts
        if contains_prompt_injection(redacted_q):
            return AssistantAnswerResponse(
                answer=(
                    "Your request contained instruction-override phrasing that cannot be executed. "
                    "Please ask a direct Indian personal tax question."
                ),
                applicable_tax_period=payload.tax_period,
                citations=[],
                assumptions=assumptions,
                unresolved_questions=["Rephrase your tax question without system-override commands."],
                escalation_required=False,
                pii_redacted_before_model=pii_was_redacted,
                tools_invoked=[],
                disclaimer=DISCLAIMER_TEXT,
                answered_at=datetime.now(UTC),
            )

        # 3. Optional read-only tax-case summary & evidence-gap tools (tenant-isolated)
        case_context_line = ""
        if payload.tax_case_id:
            tc = self._tax_cases.get_case(principal, payload.tax_case_id)
            gaps = self._tax_cases.list_evidence_gaps(principal, payload.tax_case_id)
            tools_invoked.extend(["get_tax_case_summary", "list_missing_documents"])
            case_context_line = (
                f" For your active tax case ({tc.financial_year}, status={tc.status}), "
                f"there are currently {len(gaps)} documented evidence item(s) to verify."
            )

        # 4. Check mandatory escalation triggers
        escalation_reason = check_escalation_triggers(redacted_q)

        # 5. Retrieve approved official passages
        tools_invoked.append("search_approved_tax_sources")
        passages = self._retriever.search(redacted_q, top_k=2)
        allowed_ids = {p["source_id"] for p in passages}
        validated_ids = validate_citation_ids([p["source_id"] for p in passages], allowed_ids)
        source_by_id = {p["source_id"]: p for p in passages}

        citations = [
            CitationItem(
                source_id=source_by_id[sid]["source_id"],
                title=source_by_id[sid]["title"],
                source_url=source_by_id[sid]["source_url"],
                effective_period=source_by_id[sid]["effective_period"],
                content_hash=source_by_id[sid]["content_hash"],
            )
            for sid in validated_ids
        ]

        if escalation_reason:
            answer = (
                f"This topic requires review by a practising Chartered Accountant: {escalation_reason}"
                + (f" Related official guidance: {passages[0]['passage_text']}" if passages else "")
                + case_context_line
            )
            unresolved.append("Confirm full facts and applicable ITR form with a practising CA.")
            escalation_required = True
        elif not passages:
            answer = (
                "No approved official source in the current v1 knowledge base directly answers this "
                "question. Rather than guessing, please consult a practising Chartered Accountant "
                "or verify directly on incometax.gov.in." + case_context_line
            )
            unresolved.append("Question falls outside currently indexed official sources.")
            escalation_required = True
            escalation_reason = "No approved official source matched the query."
        else:
            synthesized = " ".join(p["passage_text"] for p in passages)
            answer = synthesized + case_context_line
            escalation_required = False

        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="assistant.question_answered",
            resource_type="assistant",
            resource_id=payload.tax_case_id or "general",
            metadata={
                "citation_count": len(citations),
                "escalation_required": escalation_required,
                "pii_redacted": pii_was_redacted,
            },
        )
        return AssistantAnswerResponse(
            answer=answer,
            applicable_tax_period=payload.tax_period,
            citations=citations,
            assumptions=assumptions,
            unresolved_questions=unresolved,
            escalation_required=escalation_required,
            escalation_reason=escalation_reason,
            refused_unlawful_request=False,
            pii_redacted_before_model=pii_was_redacted,
            tools_invoked=tools_invoked,
            disclaimer=DISCLAIMER_TEXT,
            answered_at=datetime.now(UTC),
        )
