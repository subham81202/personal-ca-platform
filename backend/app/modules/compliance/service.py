from __future__ import annotations

import uuid
from datetime import date

from fastapi import HTTPException, status

from app.core.audit import InMemoryAuditLog
from app.core.permissions import assert_tenant_access
from app.core.security import AuthenticatedPrincipal
from app.modules.compliance.schemas import ComplianceTaskResponse

DEFAULT_TY2026_27_TASKS: tuple[tuple[str, date, str], ...] = (
    ("Advance Tax Installment — Q3 (75% cumulative, if applicable)", date(2026, 12, 15), "advance_tax"),
    ("Advance Tax Installment — Q4 (100% cumulative, if applicable)", date(2027, 3, 15), "advance_tax"),
    ("Tax-Saving Investment & Proof Cutoff (Old Regime)", date(2027, 3, 31), "planning"),
    ("Collect Form 16 (Part A & B) and Reconcile AIS/TIS", date(2027, 6, 15), "documents"),
    ("Individual Non-Audit ITR-1 Return Filing Due Date (Verify CBDT notices)", date(2027, 7, 31), "filing"),
)


class ComplianceService:
    """Tenant-scoped Indian tax compliance calendar and deadline tracker."""

    def __init__(self, audit_log: InMemoryAuditLog) -> None:
        self._audit = audit_log
        self._tasks: dict[str, ComplianceTaskResponse] = {}
        self._seeded_tenants: set[str] = set()

    def _ensure_seeded(self, tenant_id: str) -> None:
        if tenant_id in self._seeded_tenants:
            return
        for title, due, cat in DEFAULT_TY2026_27_TASKS:
            tid = str(uuid.uuid4())
            self._tasks[tid] = ComplianceTaskResponse(
                id=tid,
                tenant_id=tenant_id,
                title=title,
                due_date=due,
                category=cat,
                status="open",
                verification_note="Verify current statutory due dates on incometax.gov.in before relying on deadlines.",
            )
        self._seeded_tenants.add(tenant_id)

    def list_tasks(self, principal: AuthenticatedPrincipal) -> list[ComplianceTaskResponse]:
        self._ensure_seeded(principal.tenant_id)
        return sorted(
            [t for t in self._tasks.values() if t.tenant_id == principal.tenant_id],
            key=lambda t: t.due_date,
        )

    def complete_task(
        self, principal: AuthenticatedPrincipal, task_id: str
    ) -> ComplianceTaskResponse:
        task = self._tasks.get(task_id)
        if task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compliance task not found")
        assert_tenant_access(principal, task.tenant_id)
        if task.status == "completed":
            return task
        updated = ComplianceTaskResponse(
            id=task.id,
            tenant_id=task.tenant_id,
            title=task.title,
            due_date=task.due_date,
            category=task.category,
            status="completed",
            verification_note=task.verification_note,
        )
        self._tasks[task_id] = updated
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="compliance.task_completed",
            resource_type="compliance_task",
            resource_id=task_id,
        )
        return updated

    def reset(self) -> None:
        self._tasks.clear()
        self._seeded_tenants.clear()
