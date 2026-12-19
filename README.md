<div align="center">

<img src="frontend/public/icons/icon-192.png" alt="Pharmora Logo" width="88" height="88" />

# Pharmora

**AI-Powered Smart Medicine Availability and Pharmacy Inventory Intelligence Network**

Pharmora is an intelligence and medicine-discovery platform built alongside existing pharmacy billing and POS software. It enables patients to locate verified medicine availability nearby, find safe exact-salt substitutes, and reserve stock, while equipping pharmacies with demand forecasting, shortage and expiry risk alerts, reorder recommendations, unmet-demand analytics, and inter-pharmacy surplus sharing.

[Core Capabilities](#core-capabilities) · [Architecture](#system-architecture) · [Tech Stack](#technology-stack) · [Quick Start](#quick-start) · [API Overview](#backend-api-overview) · [Deployment](#deployment)

</div>

---

## Core Capabilities

| Patient Application | Pharmacy Intelligence Dashboard |
| :--- | :--- |
| **Medicine Search & Auto-Suggestions:** Fuzzy brand, generic, salt, strength, and dosage-form matching powered by `rapidfuzz` and `pg_trgm`. | **Non-Invasive Integration:** Connects via REST APIs, multi-format CSV/Excel adapters, or the lightweight Windows Sync Agent without replacing existing POS systems. |
| **Digital Prescription Parsing:** Upload or scan structured JSON/FHIR, CSV, HTML, PDF, or image prescriptions (Gemini Vision fallback when configured). | **Shortage & Expiry Alerts:** Automated detection of low days-of-cover stockouts and batch-level FEFO expiry risks (`open`, `acknowledged`, `dismissed`, `resolved`). |
| **Nearby Pharmacy Discovery:** PostGIS geospatial search and ranking by availability, confidence score, sync freshness, and distance, with Google Maps directions. | **Reorder Recommendations:** Lead-time demand, safety stock, MOQ, and pack-size-rounded order suggestions with explanations and accept/reject audit logs. |
| **Safe Medicine Substitutes:** Exact same-salt, strength, and dosage-form matching, strictly excluding restricted categories with pharmacist confirmation notices. | **Inter-Pharmacy Surplus Sharing:** List near-expiry or excess stock and match with nearby pharmacies within a configurable radius (default 5 km). |
| **Multilingual & Installable PWA:** Full English, Hindi, and Marathi UI + Devanagari search localization, reservations, feedback, and back-in-stock alerts. | **Unmet-Demand Analytics:** Aggregated insights on unavailable searches enforcing a strict minimum threshold (`>= 3` searches) for patient privacy. |

---

## System Architecture

```text
+-------------------+        HTTPS / REST        +---------------------------+
|   Patient PWA     | <------------------------> |                           |
| (React + Vite)    |                            |      FastAPI Backend      |
+-------------------+                            |    Modular Monolith       |
                                                 |  (/api/v1/* + OpenAPI)    |
+-------------------+        HTTPS / REST        |                           |
| Pharmacy Dashboard| <------------------------> |  - Auth & Tenant Isolation|
| (React + Vite)    |                            |  - APScheduler Jobs       |
+-------------------+                            |  - Alembic Migrations     |
                                                 +-------------+-------------+
+-------------------+      CSV / API Key Sync                  |
|   Windows Sync    | -----------------------------------------+
|  Agent (Python)   |                                          |
+-------------------+                                          v
                                                 +---------------------------+
+-------------------+     Bundled / Scheduled    |    PostgreSQL + PostGIS   |
|   AI/ML Engine    | -------------------------> |  (Supabase / Local PG16)  |
| (XGBoost + Rules) |                            +---------------------------+
+-------------------+
```

---

## Technology Stack

| Layer | Technologies | Role |
| :--- | :--- | :--- |
| **Backend** | Python 3.11+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, APScheduler, SlowAPI | Modular REST API, ORM, migrations, scheduler, rate limiting |
| **Database** | PostgreSQL 16, PostGIS (`geoalchemy2`), `psycopg` / `psycopg2-binary` | Relational ledger, spatial radius search, Supabase support |
| **Frontend** | React 18, TypeScript, Vite 8, Tailwind CSS v4, Zustand, React Router, Recharts, Leaflet | Patient PWA, Pharmacy Dashboard, maps, analytics |
| **AI / ML** | XGBoost, scikit-learn, pandas, NumPy, SciPy, RapidFuzz, joblib | M1 demand forecasting, M2–M5 risk, reorder, and substitution |
| **Desktop Sync** | Python folder-watching uploader (`sync_agent/`) | Automated POS export synchronization via `X-API-Key` |
| **Auth & External** | JWT (`python-jose` / `PyJWT`), Argon2/Bcrypt (`passlib`), Resend, Gemini Vision | Tenant isolation, email OTP, optional OCR fallback |
| **Containers** | Docker, Docker Compose (`postgis/postgis:16-3.4`) | Reproducible local and cloud deployment |

---

## Repository Structure

```text
Pharmora/
├── backend/                  # FastAPI modular monolith
│   ├── alembic/              # Database migrations (0001_initial through 0005_frontend_integration)
│   ├── app/
│   │   ├── core/             # Security, exceptions, dependencies, auth helpers
│   │   ├── ml_artifacts/     # Bundled M1 XGBoost model artifact (m1_xgb_v1.joblib)
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── routers/          # Modular REST API routers (16 modules)
│   │   ├── schemas/          # Pydantic request/response contracts
│   │   ├── services/         # Business logic, scheduler, OTP, prescription, surplus, reorder
│   │   ├── config.py         # Environment-backed application settings
│   │   ├── database.py       # Engine and session management
│   │   └── main.py           # FastAPI application entrypoint and lifespan
│   ├── tests/                # Backend unit and integration tests (pytest)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                 # Unified React + TypeScript PWA (Patient + Pharmacy UI)
│   ├── public/               # Web App Manifest, Service Worker, and PWA icons
│   ├── src/                  # Mobile-responsive screens, stores, i18n, API clients, shared UI
│   ├── package.json
│   └── vite.config.ts
├── model/                    # Standalone AI/ML training, backtesting, and evaluation package
│   ├── data/                 # Synthetic data generator and sample billing CSV exports
│   ├── ml/                   # M1-M5 modules, matcher, stock estimator, backtest, pipeline
│   ├── models/               # Serialized model artifacts
│   ├── outputs/              # Generated inference payloads
│   ├── reports/              # Backtest metrics and evaluation charts
│   ├── tests/                # AI/ML unit and invariant tests
│   └── worker_hook_example.py
├── sync_agent/               # Local Windows folder-monitoring CSV sync agent
│   ├── agent.py
│   ├── README.md
│   └── requirements.txt
└── docker-compose.yml        # Local PostgreSQL/PostGIS + Backend stack
```

---

## Quick Start

### 1. Prerequisites

- Python 3.11+
- Node.js 18+ and npm
- PostgreSQL 16 with PostGIS (or Docker Desktop)

### 2. Run with Docker Compose (Database + Backend)

Create or update `backend/.env` with your database URL, JWT secret, and optional API keys (Gemini, Resend), then run:

```bash
docker compose up --build
```

The FastAPI service will be available at `http://localhost:8000` and interactive OpenAPI documentation at `http://localhost:8000/docs`.

### 3. Run Locally (Backend & Frontend)

<table>
<tr>
<td width="50%" valign="top">

**Backend (FastAPI)**

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # Windows
# source .venv/bin/activate    # macOS/Linux

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

</td>
<td width="50%" valign="top">

**Frontend (React + Vite PWA)**

```bash
cd frontend
npm install
npm run dev

# Production build:
npm run build
```

</td>
</tr>
</table>

---

## Backend API Overview

All API endpoints are mounted under `/api/v1`:

| Module | Router | Purpose |
| :--- | :--- | :--- |
| Health | `health.py` | Service and database health checks |
| Authentication | `auth.py` | Registration, email OTP verification, login, JWT tokens |
| Pharmacies | `pharmacies.py` | Pharmacy onboarding, profiles, licence metadata, locations |
| Medicines | `medicines.py` | Medicine master catalogue, aliases, fuzzy matching, review queue |
| Data Ingestion | `ingest.py` | CSV/Excel billing imports, adapters, sync logs |
| Inventory | `inventory.py` | Stock batches, ledger transactions, daily sales |
| Patient Search | `patient.py` | Multi-medicine search, prescription parsing, ranking, substitutes, feedback |
| Alerts | `alerts.py` | Shortage and expiry alert retrieval, acknowledge, dismiss, resolve |
| Reorder | `reorder.py` | Rule-based reorder suggestions, generation, accept/reject |
| Surplus Sharing | `surplus.py` | Surplus listings, nearby matching, requests, exchange lifecycle |
| Reservations | `reservations.py` | Patient holds, pharmacy confirm/reject/cancel, expiry handling |
| Notifications | `notifications.py` | Back-in-stock subscriptions and in-app notifications |
| Insights | `insights.py` | Privacy-preserving unmet-demand analytics and summaries |
| Dashboard | `dashboard.py` | Aggregated pharmacy intelligence metrics |
| Suppliers | `suppliers.py` | Supplier lead times, MOQs, and medicine-specific overrides |
| Audit | `audit.py` | Operational and compliance audit logs |

---

## AI/ML Pipeline & Desktop Sync

| Module | Scope | Description |
| :--- | :--- | :--- |
| **M1** | Demand Forecasting | Moving-average baseline and XGBoost (`m1_xgb_v1.joblib`) producing 7-day and 30-day `P10`/`P50`/`P90` forecasts with cold-start fallback |
| **M2** | Shortage Prediction | Days-to-stockout and shortage risk scoring from stock, forecast demand, lead time, and pending orders |
| **M3** | Expiry Risk | Batch-level FEFO simulation identifying units at risk of expiry before consumption |
| **M4** | Reorder Optimization | Pack-size-rounded and MOQ-enforced order quantities with `order_by_date` calculations |
| **M5** | Medicine Substitution | Deterministic exact-salt, exact-strength, exact-dosage-form matching excluding restricted medicines |

<table>
<tr>
<td width="50%" valign="top">

**Run AI/ML Pipeline (`model/`)**

```bash
cd model
pip install -r requirements.txt
python data/synth_generator.py
python ml/pipeline.py
python ml/backtest.py
```

</td>
<td width="50%" valign="top">

**Run Windows Sync Agent (`sync_agent/`)**

```bash
cd sync_agent
pip install -r requirements.txt
python agent.py --help
```

See [sync_agent/README.md](sync_agent/README.md) for configuration details.

</td>
</tr>
</table>

*Note: Synthetic datasets generated by `synth_generator.py` represent modeled pharmacy clusters for development and testing. No real patient PII is included.*

---

## Deployment

| Target | Configuration |
| :--- | :--- |
| **Backend (Render / Railway / Docker)** | **Root:** `backend` · **Build:** `pip install -r requirements.txt` · **Migrate:** `alembic upgrade head` · **Start:** `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}` |
| **Backend Env Vars** | `APP_ENV=production`, `DEBUG=false`, `REQUIRE_SECURE_CONFIG=true`, `SECRET_KEY`, `DATABASE_URL`, `DIRECT_URL`, `CORS_ORIGINS`, plus optional `GEMINI_API_KEY` and `RESEND_API_KEY` |
| **Frontend & PWA (Vercel / Netlify)** | **Root:** `frontend` · **Build:** `npm install && npm run build` · **Output:** `dist` · **Env:** `VITE_API_BASE_URL=https://<your-backend-domain>` · **HTTPS** required for `/sw.js` |

---

## Testing & Security

<table>
<tr>
<td width="50%" valign="top">

**Test Suites**

```bash
# Backend tests
cd backend && pytest -v

# AI/ML tests
cd model && pytest tests/ -v
```

</td>
<td width="50%" valign="top">

**Security & Privacy Guarantees**

- **Tenant Isolation:** `pharmacy_id` authorization on all pharmacy endpoints.
- **Patient Privacy:** Anonymous search/alert IDs; `>= 3` search floor for insights.
- **Inventory Integrity:** Transactional stock ledgers, reservations, and surplus locks.
- **Substitution Safety:** Restricted drugs excluded; pharmacist confirmation required.

</td>
</tr>
</table>

---

<div align="center">

Made with 🩷 by **Team QuadraSyn**

</div>
