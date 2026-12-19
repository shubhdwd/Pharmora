from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

import app.models  # noqa: F401
from app.config import settings
from app.core.exceptions import register_exception_handlers
from app.database import Base, engine
from app.routers import (
    alerts,
    audit,
    auth,
    dashboard,
    health,
    ingest,
    insights,
    inventory,
    medicines,
    notifications,
    patient,
    pharmacies,
    reorder,
    reservations,
    suppliers,
    surplus,
)
from app.services.scheduler_service import shutdown_scheduler, start_scheduler


def validate_runtime_config() -> None:
    if settings.secret_key.startswith("change-me-in-real-env"):
        if settings.require_secure_config or not settings.debug:
            raise RuntimeError("SECRET_KEY must be set to a non-default value")
    if settings.is_postgres and not settings.database_url:
        raise RuntimeError("DATABASE_URL must be set for Postgres runtime")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage application startup and shutdown lifecycle."""
    validate_runtime_config()
    if not settings.is_postgres:
        Base.metadata.create_all(bind=engine)
    start_scheduler()
    try:
        yield
    finally:
        shutdown_scheduler()


def create_app() -> FastAPI:
    """Create and configure the unified MediSyn FastAPI application (Dev 1 + Dev 2)."""
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="PS19 – Smart Medicine Availability and Pharmacy Inventory Prediction System (Developer 1 + Developer 2)",
        lifespan=lifespan,
    )

    application.state.limiter = Limiter(
        key_func=get_remote_address,
        default_limits=[settings.rate_limit_default],
        enabled=settings.rate_limit_enabled,
    )
    application.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    application.add_middleware(SlowAPIMiddleware)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=r"^https://pharmora(?:-[a-z0-9-]+)?\.vercel\.app$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(application)

    api = settings.api_v1_prefix

    # Developer 1 routers (mounted under /api/v1)
    for dev1_router in (
        health.router,
        auth.router,
        pharmacies.router,
        medicines.router,
        ingest.router,
        inventory.router,
        patient.router,
        audit.router,
    ):
        application.include_router(dev1_router, prefix=api)

    # Developer 2 routers (mounted at root AND under /api/v1 for frontend convenience)
    for dev2_router in (
        alerts.router,
        reorder.router,
        surplus.router,
        reservations.router,
        notifications.router,
        insights.router,
        suppliers.router,
        dashboard.router,
    ):
        application.include_router(dev2_router)
        application.include_router(dev2_router, prefix=api, include_in_schema=False)

    @application.get("/", tags=["Health"])
    def root() -> dict[str, str]:
        return {"name": settings.app_name, "docs": "/docs", "health": f"{api}/health"}

    @application.get("/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
