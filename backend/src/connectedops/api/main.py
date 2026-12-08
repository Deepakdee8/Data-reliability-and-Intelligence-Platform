"""FastAPI entrypoint for the ConnectedOps control plane."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from connectedops.api.middleware import CorrelationIdMiddleware
from connectedops.api.routers import graph, health
from connectedops.core.exceptions import ConnectedOpsError
from connectedops.core.logging import configure_logging
from connectedops.core.settings import get_settings


def create_app() -> FastAPI:
    """Application factory creating configured FastAPI app."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="ConnectedOps — Data Reliability & Intelligence Platform",
        version="0.1.0",
        description="L0-L3 Neuro-Symbolic DataOps Control Plane on Google Cloud.",
    )

    app.add_middleware(CorrelationIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ConnectedOpsError)
    async def connectedops_exception_handler(
        request: Request, exc: ConnectedOpsError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error_code": exc.code,
                "message": exc.message,
                "correlation_id": getattr(request.state, "correlation_id", "corr-unbound"),
            },
        )

    app.include_router(health.router)
    app.include_router(graph.router)
    return app


app = create_app()
