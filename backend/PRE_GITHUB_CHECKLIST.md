# PRE_GITHUB_CHECKLIST (MediNexus Backend - Dev 1)

## Scope / Safety
- [x] No frontend/ML/forecasting/chatbot/OCR/reorder modules added (Dev 1 scope only)
- [x] No Supabase data reset/truncate/drop performed
- [x] No secrets printed in logs/report

## Code/Config
- [x] `.env.example` contains placeholders only
- [x] `.gitignore` ignores `.env`, `.venv/`, caches, test artifacts
- [x] CORS uses configured origins (no wildcard+credentials fallback)
- [x] Runtime config validation added for insecure `SECRET_KEY` when hardened/non-debug
- [x] Manual stock audit `entity_id` length bug fixed (code + migration + DB column widened)

## Database/Migrations
- [x] Alembic migrations present (`0001_initial`, `0002_widen_audit_entity_id`)
- [x] Fresh local DB migration test passed: `alembic upgrade head` on temp SQLite (RC=0)
- [x] Supabase migration state verified (`alembic_version = 0002_widen_audit_entity_id`)
- [x] PostGIS/pg_trgm extensions verified on Supabase
- [ ] Recommended: on a fresh Postgres+PostGIS test DB, run `alembic upgrade head` end-to-end before production deployment

## Tests / Verification
- [x] `pytest -q --ignore=.venv --maxfail=40` passed (16 passed, 41 warnings)
- [x] `python -m compileall app scripts alembic` passed
- [x] FastAPI health endpoint verified (`/api/v1/health`)
- [x] Supabase API smoke verified (register/login/medicine/pharmacy/stock/inventory/search)

## Known issues to review before push
- [ ] Public registration is enabled by default (`ALLOW_PUBLIC_REGISTRATION=true`) except ADMIN bootstrap restriction
- [ ] No rate limiting / lockout / refresh-token flow
- [ ] Error response format is not fully standardized to API_CONTRACT error envelope
- [ ] Deprecation warnings (`python-jose` utcnow, Starlette/anyio testclient warning, pytest-asyncio config)
- [ ] Some routes return untyped dict responses (schema hardening can be improved)

## Git hygiene (manual before commit)
- [ ] Run `git status` and confirm `.env` is NOT staged/tracked
- [ ] Confirm no secrets in staged diff (`DATABASE_URL`, passwords, Supabase keys)
- [ ] Commit only source/docs/config templates
- [ ] Rotate any credentials shared in chat/screenshots

## Suggested commit scope
- `app/`, `alembic/`, `scripts/`, `docs/`, `README.md`, `.env.example`, `.gitignore`, `requirements.txt`, `alembic.ini`, `TEST_REPORT.md`, `PRE_GITHUB_CHECKLIST.md`
