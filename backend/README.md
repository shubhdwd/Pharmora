# MediNexus Backend (Developer 1 - Core Backend & Data)

Independent backend module for PS19 MediNexus. Scope: backend foundation, auth/RBAC, pharmacy management, medicine catalogue/matching, connector ingest API, inventory/sales, stock estimation + confidence, nearby pharmacy search, patient APIs, substitution safety/audit.

## Requirements
- Python 3.12+
- PostgreSQL with PostGIS and pg_trgm extensions (required for full geo + trigram matching)

## Windows PowerShell setup
```powershell
cd C:\PharmaSense\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env (DATABASE_URL / DIRECT_URL / SECRET_KEY). Never commit .env.
```

## Local PostgreSQL (dev)
```powershell
# create DB and extensions (adjust credentials/port)
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -h localhost -p 5432 -c "CREATE DATABASE medinexus;"
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -h localhost -p 5432 -d medinexus -c "CREATE EXTENSION IF NOT EXISTS postgis;"
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -h localhost -p 5432 -d medinexus -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;"
```

## Supabase (project DB)
- Set `DATABASE_URL` to Supabase Postgres connection string (SQLAlchemy format: `postgresql+psycopg://...`).
- For Supabase pooler, set `DIRECT_URL` to the session/direct connection (5432) for Alembic migrations.
- Do not commit real Supabase keys/passwords.

## Run
```powershell
cd C:\PharmaSense\backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:app --reload
```
Open docs: http://127.0.0.1:8000/docs

## Tests
```powershell
cd C:\PharmaSense\backend
.\.venv\Scripts\Activate.ps1
pytest -q
```
Notes:
- Tests use an in-memory SQLite DB (isolated) via `app/tests/conftest.py`; they do not use real Supabase records.
- PostGIS/pg_trgm behavior is validated on PostgreSQL/Supabase separately (see `TEST_REPORT.md`).

## Seed demo data (synthetic only)
```powershell
cd C:\PharmaSense\backend
.\.venv\Scripts\Activate.ps1
python scripts/seed_demo.py
```
Synthetic demo data only (Kalyan/Dombivli/Ulhasnagar/Thane). Not live pharmacy inventory.

## Security/config notes
- `SECRET_KEY` must be changed for non-dev use.
- `ALLOW_PUBLIC_REGISTRATION` and `REQUIRE_SECURE_CONFIG` control hardening behavior.
- CORS origins are configured via `CORS_ORIGINS` (comma-separated).
- Never commit `.env`, API keys, DB passwords, or Supabase service keys.
