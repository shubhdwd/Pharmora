# TEST_REPORT (MediNexus Backend - Dev 1)

## Environment
- Date: 2026-03-13 (local run)
- Project: `C:\PharmaSense\backend`
- Python: 3.12.10 (`.venv`)
- DB target (runtime config): Supabase PostgreSQL (pooler) + PostGIS/pg_trgm
- Migration target: `DIRECT_URL` (session/pooler 5432) used by Alembic

## Automated checks executed

### 1) Pytest (isolated test DB)
Command:
```powershell
.\.venv\Scripts\python.exe -m pytest -q --ignore=.venv --maxfail=40
```
Result:
- **16 passed, 41 warnings in 14.41s**

Warnings observed (not test failures):
- `pytest_asyncio` deprecation: `asyncio_default_fixture_loop_scope` unset
- Starlette TestClient deprecation (`anyio.abc.BlockingPortal`)
- `python-jose` deprecation (`datetime.utcnow()`)

### 2) Compile/import smoke
Command:
```powershell
.\.venv\Scripts\python.exe -m compileall app scripts alembic
```
Result:
- **PASS** (no syntax errors)

### 3) Fresh migration build (local temp DB, no Supabase reset)
Command (Python subprocess, temp SQLite file):
- `alembic upgrade head` with temporary `DATABASE_URL=sqlite+pysqlite:///...` and `DIRECT_URL=''`

Result:
- **PASS** (RC=0)
- Output included:
  - `Running upgrade  -> 0001_initial, initial schema`
  - `Running upgrade 0001_initial -> 0002_widen_audit_entity_id, widen audit_logs.entity_id`
- Temp DB created (size ~348 KB), then deleted

## Supabase integration verification (no destructive ops)

### Schema / extensions / migration state
- `alembic_version`: `0002_widen_audit_entity_id`
- Extensions present: `postgis 3.3.7`, `pg_trgm 1.6`
- Public base tables: 16 (includes domain tables + `alembic_version` + `spatial_ref_sys`)
- Indexes/FKs/unique constraints: 67 indexes, 16 FKs, 21 unique/PK constraints
- Important indexes confirmed: `ix_pharmacies_geom` (GiST), trigram GIN indexes on medicine names/aliases

### API smoke (against configured Supabase DB)
- `GET /api/v1/health` -> **200** `{"status":"ok","db":"ok","postgis":true,"pg_trgm":true,...}`
- Register/login (admin + owner) -> **PASS**
- Medicine create -> **PASS**
- Pharmacy create -> **PASS**
- Manual stock update -> **PASS (fixed)** previously failed with 500 due audit `entity_id` length
- Inventory fetch -> **PASS** (created item returned)
- Nearby search -> **PASS** (created pharmacy returned)

### PostGIS proof (Supabase)
- Created pharmacy geom populated: `POINT(73.1305 19.2403)`, SRID 4326
- `ST_DWithin`/`ST_Distance` query returned created pharmacy at ~`0.06218046751 km`

## Bug fixed during hardening
- **Manual stock 500 (Supabase/Postgres)**: `audit_logs.entity_id` was too short (`varchar(64)`) for composite entity IDs.
  - Code fix: use `batch.id` for audit entity and widen model to `String(255)`.
  - Migration added: `0002_widen_audit_entity_id`.
  - Existing Supabase DB: column widened manually to `VARCHAR(255)` (verified) and Alembic stamped to `0002_widen_audit_entity_id`.

## Tests added/expanded (this pass)
Added/extended `app/tests/test_core.py` to cover:
- invalid/missing JWT and expired JWT rejection
- cross-pharmacy inventory/audit access forbidden
- invalid/missing connector API key rejection
- invalid manual stock payload (missing medicine_id / negative quantity)
- invalid ingestion payload validation (schema/negative quantity)
- restricted substitution not suggested
- duplicate manual stock upsert same batch (idempotent update behavior)
- ambiguous medicine match goes to review
- DB unique constraint enforcement (duplicate email)

## Remaining gaps (not blocking current smoke/test pass)
- No full Postgres/PostGIS automated test run in CI-style env here (only local SQLite tests + Supabase smoke)
- Public registration still enabled by default (ADMIN bootstrap restricted after first user)
- No rate limiting / account lockout / token refresh
- Error response envelope not fully standardized across all endpoints
