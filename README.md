# Pharmora 
**AI-Powered Smart Medicine Availability and Pharmacy Inventory Intelligence Network**

Pharmora is an intelligence and medicine-discovery platform built alongside existing pharmacy billing and POS software. It enables patients to locate verified medicine availability nearby, find safe exact-salt substitutes, and reserve stock, while equipping pharmacies with demand forecasting, shortage and expiry risk alerts, reorder recommendations, unmet-demand analytics, and inter-pharmacy surplus sharing.

---

## Table of Contents

1. [Core Capabilities](#core-capabilities)
2. [System Architecture](#system-architecture)
3. [Technology Stack](#technology-stack)
4. [Repository Structure](#repository-structure)
5. [Quick Start](#quick-start)
6. [Backend API Overview](#backend-api-overview)
7. [AI/ML Pipeline](#aiml-pipeline)
8. [Windows Desktop Sync Agent](#windows-desktop-sync-agent)
9. [Testing](#testing)
10. [Security and Privacy](#security-and-privacy)

---

## Core Capabilities

### Patient Application
- **Medicine Search and Auto-Suggestions:** Fuzzy brand, generic, salt, strength, and dosage-form matching powered by `rapidfuzz` and `pg_trgm`.
- **Digital Prescription Parsing:** Upload or scan structured JSON/QR payloads and prescription documents (including Gemini-assisted extraction when configured) for multi-medicine lookup.
- **Nearby Pharmacy Discovery:** PostGIS-backed geospatial search and ranking based on stock availability, confidence score, last-sync freshness, and distance, with external Google Maps navigation links.
- **Safe Medicine Substitutes:** Rule-based matching requiring exact active salt combination, strength, and dosage form, while strictly excluding restricted categories (such as insulin variants, anti-epileptics, and narrow-therapeutic-index drugs) and surfacing pharmacist confirmation warnings.
- **Patient Engagement:** Medicine reservations with pharmacy confirmation and automatic hold expiration, availability feedback, and back-in-stock notifications.
- **Multilingual & Installable PWA:** Full English, Hindi, and Marathi localization (including Devanagari medicine search, locations, and pharmacy names) with mobile-responsive layouts and Progressive Web App (`manifest.webmanifest` + `sw.js`) support.

### Pharmacy Intelligence Dashboard
- **Non-Invasive Integration:** Connects to existing pharmacy software via REST APIs, multi-format CSV/Excel adapters, or the lightweight Windows Sync Agent without replacing existing POS systems.
- **Shortage and Expiry Alerts:** Automated detection of low days-of-cover stockouts and batch-level FEFO expiry risks with duplicate alert prevention and lifecycle tracking (`open`, `acknowledged`, `dismissed`, `resolved`).
- **Reorder Recommendations:** Lead-time demand, safety stock, MOQ, and pack-size-rounded order suggestions with clear explanations and human-in-the-loop accept/reject audit logging.
- **Inter-Pharmacy Surplus Sharing:** Pharmacies can list near-expiry or excess batches and discover or request surplus stock from nearby pharmacies within a configurable radius (default 5 km).
- **Unmet-Demand Analytics:** Aggregated insights on unavailable medicine searches with a strict minimum search threshold (`>= 3` searches) to preserve patient privacy.

---

## System Architecture

```
+-------------------+        HTTPS / REST        +---------------------------+
|   Patient Web UI  | <------------------------> |                           |
|  (React + Vite)   |                            |      FastAPI Backend      |
+-------------------+                            |    Modular Monolith       |
                                                 |  (/api/v1/* + OpenAPI)    |
+-------------------+        HTTPS / REST        |                           |
| Pharmacy Dashboard| <------------------------> |  - Auth & Tenant Isolation|
|  (React + Vite)   |                            |  - APScheduler Jobs       |
+-------------------+                            |  - Alembic Migrations     |
                                                 +-------------+-------------+
+-------------------+      CSV / API Key Sync                  |
|   Windows Sync    | -----------------------------------------+
|  Agent (Python)   |                                          |
+-------------------+                                          v
                                                 +---------------------------+
+-------------------+     Offline / Scheduled    |    PostgreSQL + PostGIS   |
|   AI/ML Engine    | -------------------------> |  (Supabase / Local PG16)  |
| (XGBoost + Rules) |                            +---------------------------+
+-------------------+
```

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Backend** | Python, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, APScheduler, SlowAPI |
| **Database** | PostgreSQL 16, PostGIS (`geoalchemy2`), `psycopg` / `psycopg2-binary` |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS v4, Zustand, React Router, Recharts, Leaflet |
| **AI / ML** | XGBoost, scikit-learn, pandas, NumPy, SciPy, RapidFuzz, joblib |
| **Desktop Sync** | Python local folder-watching uploader (`sync_agent/`) |
| **Auth & Security** | JWT (`python-jose` / `PyJWT`), Argon2/Bcrypt (`passlib`), Resend email OTP verification |
| **Containers** | Docker, Docker Compose (`postgis/postgis:16-3.4`) |

---

## Repository Structure

```text
Pharmora/
├── backend/                  # FastAPI modular monolith
│   ├── alembic/              # Database migrations (0001_initial through 0005_frontend_integration)
│   ├── app/
│   │   ├── core/             # Security, exceptions, dependencies, auth helpers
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
├── frontend/                 # Unified React + TypeScript application (Patient + Pharmacy UI)
│   ├── src/                  # Mobile-responsive screens, stores, API clients, shared UI
│   ├── package.json
│   └── vite.config.ts
├── model/                    # AI/ML forecasting, risk scoring, and evaluation package
│   ├── data/                 # Synthetic data generator and sample billing CSV exports
│   ├── ml/                   # M1-M5 modules, matcher, stock estimator, backtest, pipeline
│   ├── models/               # Serialized model artifacts (e.g., m1_xgb_v1.joblib)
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

### 3. Run Backend Locally

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Run Frontend Locally

```bash
cd frontend
npm install
npm run dev
```

For a production build:

```bash
cd frontend
npm run build
```

---

## Backend API Overview

All API endpoints are mounted under `/api/v1`:

| Module | Router | Purpose |
| --- | --- | --- |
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

## AI/ML Pipeline

The `model/` directory contains the standalone forecasting, risk, and evaluation pipeline:

- **M1 (Demand Forecasting):** Moving-average baseline and XGBoost (`m1_xgb_v1.joblib`) producing 7-day and 30-day `P10`/`P50`/`P90` demand forecasts with cold-start fallback and rolling-origin backtesting.
- **M2 (Shortage Prediction):** Days-to-stockout and shortage risk scoring using estimated current stock, forecast demand, supplier lead time, and pending incoming orders.
- **M3 (Expiry Risk):** Batch-level FEFO simulation identifying units at risk of expiry before consumption.
- **M4 (Reorder Optimization):** Pack-size-rounded and MOQ-enforced order quantities with `order_by_date` calculations.
- **M5 (Medicine Substitution):** Deterministic exact-salt, exact-strength, exact-dosage-form matching with hard exclusion of restricted medicines.

Run the full synthetic pipeline and evaluation suite:

```bash
cd model
pip install -r requirements.txt
python data/synth_generator.py
python ml/pipeline.py
python ml/backtest.py
```

*Note: Synthetic datasets generated by `synth_generator.py` represent modeled pharmacy clusters for development and testing. No real patient PII is included.*

---

## Windows Desktop Sync Agent

Pharmacies can automate inventory and sales synchronization from existing billing exports without manual uploads:

```bash
cd sync_agent
pip install -r requirements.txt
python agent.py --help
```

See [sync_agent/README.md](sync_agent/README.md) for folder-monitoring configuration, pharmacy API key setup, and retry behavior.

---

## Deployment

### Backend (Render / Railway / Docker)
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Migration Command:** `alembic upgrade head`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`
- **Required Env Vars:** `APP_ENV=production`, `DEBUG=false`, `REQUIRE_SECURE_CONFIG=true`, `SECRET_KEY`, `DATABASE_URL`, `DIRECT_URL`, `CORS_ORIGINS`, plus optional `GEMINI_API_KEY` and `RESEND_API_KEY`.

### Frontend & PWA (Vercel / Netlify)
- **Root Directory:** `frontend`
- **Build Command:** `npm install && npm run build`
- **Output Directory:** `dist`
- **Env Var:** `VITE_API_BASE_URL=https://<your-backend-domain>`
- **HTTPS:** Required for Service Worker (`/sw.js`) registration and mobile PWA installation.

---

## Testing

### Backend Test Suite

```bash
cd backend
pytest -v
```

### AI/ML Test Suite

```bash
cd model
pytest tests/ -v
```

---

## Security and Privacy

- **Tenant Isolation:** Every pharmacy-scoped endpoint enforces `pharmacy_id` authorization so pharmacies cannot read or mutate another pharmacy's inventory, alerts, reorders, or reservations.
- **Patient Privacy:** Search events and back-in-stock subscriptions use anonymous identifiers. Unmet-demand analytics enforce a strict minimum threshold of `>= 3` searches before exposing aggregated metrics.
- **Inventory Integrity:** Stock changes, reservations, and surplus exchanges execute inside database transactions with audit logging and non-negative stock validation.
- **Substitution Safety:** Narrow-therapeutic-index and restricted medicines are excluded from substitute suggestions, and all substitute results require pharmacist confirmation.

---

Made with 🩷 by Team QuadraSyn
