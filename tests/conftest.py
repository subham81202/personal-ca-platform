from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from app.api.v1.accounting import get_accounting_service
from app.api.v1.documents import get_document_service
from app.api.v1.planning_returns import get_compliance_service, get_return_draft_service
from app.api.v1.tax_cases import get_tax_case_service
from app.core.audit import InMemoryAuditLog
from app.main import create_app
from app.modules.returns.service import ReturnDraftService
from app.modules.tax_engine.service import TaxCaseService

if TYPE_CHECKING:
    from collections.abc import Generator

_tax_cases = TaxCaseService(get_document_service(), InMemoryAuditLog())
_returns = ReturnDraftService(_tax_cases, InMemoryAuditLog())


def get_memory_return_service():
    return _returns


def create_test_app(*args, **kwargs):
    """Explicit test doubles; the deployed API always uses PostgreSQL."""
    app = create_app(*args, **kwargs)
    app.dependency_overrides[get_tax_case_service] = lambda: _tax_cases
    app.dependency_overrides[get_return_draft_service] = lambda: _returns
    return app

@pytest.fixture(autouse=True)
def reset_in_memory_services() -> Generator[None, None, None]:
    get_accounting_service().reset()
    get_document_service().reset()
    _tax_cases.reset()
    get_compliance_service().reset()
    _returns.reset()
    yield
    get_accounting_service().reset()
    get_document_service().reset()
    _tax_cases.reset()
    get_compliance_service().reset()
    _returns.reset()
