from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    accounting,
    assistant,
    documents,
    health,
    me,
    planning_returns,
    profile,
    tax_cases,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(me.router)
api_router.include_router(profile.router)
api_router.include_router(accounting.router)
api_router.include_router(documents.router)
api_router.include_router(tax_cases.router)
api_router.include_router(assistant.router)
api_router.include_router(planning_returns.router)
