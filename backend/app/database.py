from collections.abc import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from app.config import settings

connect_args = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)
engine_kwargs: dict = {"echo": False, "future": True, "connect_args": connect_args}

if settings.is_postgres:
    engine_kwargs["pool_pre_ping"] = True
    # psycopg3 uses prepare_threshold; disable prepared statements for Supabase transaction pooler
    if "+psycopg:" in settings.database_url and "pooler.supabase.com:6543" in settings.database_url:
        connect_args = {**connect_args, "prepare_threshold": None}
        engine_kwargs["connect_args"] = connect_args

engine = create_engine(settings.database_url, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def db_has_extension(db: Session, ext: str) -> bool:
    if not settings.is_postgres:
        return False
    row = db.execute(text("SELECT 1 FROM pg_extension WHERE extname=:n"), {"n": ext}).first()
    return row is not None
