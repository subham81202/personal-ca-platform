from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestIdMiddleware
from app.core.security_headers import RateLimitMiddleware, SecurityHeadersMiddleware


def create_app(
    settings: Settings | None = None,
    *,
    rate_limit_rpm: int = 120,
) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    workflow_engine = create_engine(cfg.database_url, pool_pre_ping=True)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            yield
        finally:
            workflow_engine.dispose()

    app = FastAPI(
        lifespan=lifespan,
        title="AI-Powered Personal CA Platform API",
        version="1.0.0-rc1",
        docs_url="/docs" if cfg.app_env != "production" else None,
        redoc_url=None,
    )

    app.state.workflow_sessions = sessionmaker(bind=workflow_engine, autoflush=False)

    app.add_middleware(RateLimitMiddleware, max_requests_per_minute=rate_limit_rpm)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    app.add_middleware(SecurityHeadersMiddleware, is_production=(cfg.app_env == "production"))
    app.add_middleware(RequestIdMiddleware)

    if settings is not None:
        app.dependency_overrides[get_settings] = lambda: cfg

    @app.get("/")
    def root():
        return {
            "name": "AI-Powered Personal CA Platform API",
            "version": "1.0.0-rc1",
            "status": "healthy",
            "docs": "/docs",
            "health": f"{cfg.api_v1_prefix}/health",
        }

    register_exception_handlers(app)
    app.include_router(api_router, prefix=cfg.api_v1_prefix)
    return app


app = create_app()
