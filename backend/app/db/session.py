from __future__ import annotations

import uuid
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_settings = get_settings()
engine = create_engine(_settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def set_tenant_context(db: Session, tenant_id: str) -> None:
    """Set PostgreSQL session-local tenant_id used by Row-Level Security (RLS) policies."""
    parsed = str(uuid.UUID(tenant_id))
    db.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": parsed})


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
