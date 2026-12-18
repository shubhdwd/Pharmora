
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import Base, engine
from app.routers import health, auth, pharmacies, medicines, ingest, inventory, patient, audit


def validate_runtime_config() -> None:
    if settings.secret_key == "change-me-in-real-env":
        if settings.require_secure_config or not settings.debug:
            raise RuntimeError("SECRET_KEY must be set to a non-default value")
    if settings.is_postgres and not settings.database_url:
        raise RuntimeError("DATABASE_URL must be set for Postgres runtime")


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_runtime_config()
    if not settings.is_postgres:
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", description="MediNexus Developer 1 - Core Backend & Data", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api = settings.api_v1_prefix
app.include_router(health.router, prefix=api)
app.include_router(auth.router, prefix=api)
app.include_router(pharmacies.router, prefix=api)
app.include_router(medicines.router, prefix=api)
app.include_router(ingest.router, prefix=api)
app.include_router(inventory.router, prefix=api)
app.include_router(patient.router, prefix=api)
app.include_router(audit.router, prefix=api)

# For local dev/tests convenience (SQLite). For Postgres use Alembic migrations.


@app.get("/")
def root():
    return {"name": settings.app_name, "docs": "/docs", "health": f"{api}/health"}
