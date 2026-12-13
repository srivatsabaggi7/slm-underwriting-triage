"""FastAPI application factory with CORS, lifespan DB/checkpointer setup, and error scrubbing."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.event_bus import SSEEventBus
from src.api.routes_submissions import router as submissions_router
from src.core.config import Settings, get_settings
from src.core.logging import get_logger, redact_pii
from src.core.telemetry import configure_langsmith
from src.db.session import get_session_factory, init_db_schema

logger = get_logger(__name__)


def create_app(
    *,
    settings: Settings | None = None,
    session_factory: Any | None = None,
    init_db_on_startup: bool = True,
) -> FastAPI:
    """Create configured FastAPI application instance."""
    cfg = settings or get_settings()
    configure_langsmith(cfg)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        if init_db_on_startup and session_factory is None:
            try:
                await init_db_schema()
                app.state.session_factory = get_session_factory()
            except Exception as exc:
                logger.warning(
                    "Database initialization skipped or failed at startup",
                    extra={"error": str(exc)},
                )
        yield

    app = FastAPI(
        title="Commercial Property Underwriting Triage Engine",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.state.event_bus = SSEEventBus()
    app.state.session_factory = session_factory or get_session_factory()
    app.state.background_tasks = set()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def pii_safe_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        safe_msg = redact_pii(str(exc))
        logger.error("Unhandled API exception", extra={"error": safe_msg})
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "reference": safe_msg[:180]},
        )

    @app.get("/health")
    async def healthcheck() -> dict[str, str]:
        return {"status": "ok", "service": "slm-underwriting-triage"}

    app.include_router(submissions_router)
    return app


app = create_app()
