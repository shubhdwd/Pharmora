# MediNexus Backend API Contract (Developer 1 Draft)

Base: /api/v1 (proposed). JSON only. Timestamps ISO-8601 UTC. All IDs UUID.

## Auth conventions
- **Pharmacy/User JWT**: Authorization: Bearer <access_token>
- **Connector API key**: X-API-Key: <raw_key> (per pharmacy; stored hashed server-side)
- RBAC roles (proposed): ADMIN, PHARMACY_OWNER, PHARMACY_STAFF, PATIENT_ANON (no login; anonymous UUID supplied by client).
- Pharmacy isolation: every pharmacy-scoped endpoint validates pharmacy_id ownership/role.

## Common error shape
`json
{"error": {"code": "VALIDATION_ERROR", "message": "...", "details": [{"field": "...", "issue": "..."}]}}
`
Errors: 400 validation, 401 unauth, 403 forbidden, 404 not found, 409 conflict/duplicate, 422 domain rule.

---
## 1) Health / foundation
### GET /health
- Auth: none
- Response 200: {"status":"ok","db":"ok","postgis":true,"pg_trgm":true}

---
## 2) Authentication & users
### POST /auth/register
- Auth: none (or admin-created; configurable)
- Request:
`json
{"email":"owner@demo.com","password":"StrongPass123","full_name":"Owner","role":"PHARMACY_OWNER"}
`
- Response 201: {"id":"uuid","email":"...","role":"PHARMACY_OWNER"}

### POST /auth/login
- Request: {"email":"...","password":"..."}
- Response 200: {"access_token":"jwt","token_type":"bearer","expires_in":3600,"user":{"id":"uuid","role":"..."}}

### GET /auth/me
- Auth: JWT
- Response 200: user profile + pharmacy memberships.

---
## 3) Pharmacy management
### POST /pharmacies
- Auth: JWT (ADMIN/PHARMACY_OWNER)
- Request:
`json
{"name":"Shree Medico","license_no":"MH-123","phone":"...","address":"...","city":"Kalyan","pincode":"421301","lat":19.2403,"lng":73.1305,"opening_hours":{"mon":"09:00-22:00"},"billing_software":"sample_csv_a","sync_mode":"CONNECTOR"}
`
- Response 201: pharmacy object incl. id, geom, created_at.

### GET /pharmacies/{pharmacy_id}
- Auth: JWT (same pharmacy or admin)
- Response 200: pharmacy profile.

### PATCH /pharmacies/{pharmacy_id}
- Auth: JWT (owner/admin). Updates profile/timings/location/sync_mode.

### POST /pharmacies/{pharmacy_id}/users
- Auth: JWT owner/admin
- Request: {"user_id":"uuid","role":"PHARMACY_STAFF"}
- Response 201: membership.

### POST /pharmacies/{pharmacy_id}/connector-key
- Auth: JWT owner/admin
- Response 201: {"api_key":"shown-once","key_id":"uuid","created_at":"..."} (raw key shown once; only hash stored)

---
## 4) Medicine catalogue
### POST /medicines
- Auth: JWT ADMIN
- Request:
`json
{"brand_name":"Dolo 650","generic_name":"Paracetamol","salt_composition":"paracetamol","strength":"650 mg","dosage_form":"tablet","pack_size":"15 tablets","criticality":"NORMAL","restricted_substitution":false}
`
- Response 201: medicine object.

### GET /medicines
- Auth: JWT/admin or internal; supports filters q, salt, orm, estricted.

### GET /medicines/suggest?q=para
- Auth: none (patient) / optional
- Params: q (required), limit (default 10)
- Response 200:
`json
{"items":[{"medicine_id":"uuid","brand_name":"Dolo 650","salt_composition":"paracetamol","strength":"650 mg","dosage_form":"tablet","restricted_substitution":false,"score":0.98}]}
`

### POST /medicines/aliases
- Auth: JWT ADMIN/pharmacy staff (scoped)
- Request: {"alias_text":"dolo650","medicine_id":"uuid","source":"MANUAL_REVIEW","confirmed":true}

### GET /medicines/match-review
- Auth: JWT pharmacy/admin
- Returns uncertain/unmatched ingestion rows with candidate matches.
### POST /medicines/match-review/{review_id}/confirm
- Request: {"medicine_id":"uuid","save_alias":true}

---
## 5) Connector ingestion (backend integration contract)
### POST /ingest/batch
- Auth: X-API-Key (connector)
- Request:
`json
{
  "file_hash":"sha256:...",
  "source_file":"stock_export_2026-12-18.csv",
  "exported_at":"2026-12-18T09:00:00Z",
  "rows":[
    {
      "row_id":"1",
      "medicine_name":"Dolo 650",
      "salt":"Paracetamol",
      "strength":"650 mg",
      "form":"tablet",
      "batch_no":"B123",
      "expiry_date":"2027-06-30",
      "quantity":40,
      "mrp":32.0,
      "recorded_at":"2026-12-18T08:55:00Z",
      "daily_sales":[{"date":"2026-12-17","units_sold":6,"pharmacy_open":true,"stockout":false}]
    }
  ]
}
`
- Behavior: validate; idempotent by file_hash per pharmacy; match medicine (no silent uncertain assignment); upsert stock_batch/sales_daily; update last_sync_at; log ingest.
- Response 200/201:
`json
{"ingest_id":"uuid","status":"PROCESSED","total_rows":1,"accepted_rows":1,"rejected_rows":0,"unmatched_rows":0,"review_rows":0,"duplicate":false,"errors":[]}
`
- Duplicate response: {"status":"DUPLICATE","duplicate":true,"existing_ingest_id":"uuid",...}
- Row error example: {"row_id":"7","code":"INVALID_EXPIRY","message":"expiry_date is past format/invalid"}

### GET /ingest/status?limit=20
- Auth: X-API-Key or pharmacy JWT
- Response 200: list of ingest logs with counts/status/timestamps.

---
## 6) Inventory (pharmacy)
### GET /pharmacies/{pharmacy_id}/inventory
- Auth: JWT (same pharmacy/admin)
- Params: q, status, include_expired=false, limit, offset
- Response 200:
`json
{"items":[{"medicine_id":"uuid","brand_name":"Dolo 650","total_quantity":40,"est_quantity":28.0,"status":"IN_STOCK","confidence":0.91,"confidence_label":"HIGH","last_sync_at":"2026-12-18T09:00:00Z","batches":[{"batch_no":"B123","qty":40,"expiry_date":"2027-06-30","as_of":"2026-12-18T08:55:00Z"}]}]}
`

### POST /pharmacies/{pharmacy_id}/stock/manual
- Auth: JWT pharmacy staff/owner
- Request:
`json
{"medicine_id":"uuid","status":"OUT_OF_STOCK","quantity":0,"as_of":"2026-12-18T10:00:00Z","note":"Checked shelf"}
`
- Response 200: updated availability record + audit logged.

---
## 7) Patient APIs
### POST /prescriptions/parse
- Auth: none (anonymous allowed)
- Request (structured; no image OCR):
`json
{
  "input_type":"STRUCTURED_JSON",
  "prescription_id":"optional-mock-id",
  "anon_id":"uuid",
  "items":[{"name":"Dolo 650","strength":"650 mg","form":"tablet","qty":1}]
}
`
- Also supported: input_type":"QR_PAYLOAD" with payload string, or MOCK_ID resolving stored JSON.
- Response 200:
`json
{"parsed_items":[{"input_name":"Dolo 650","medicine_id":"uuid","match_confidence":0.96,"needs_confirmation":false,"candidates":[]}],"unmatched_items":[]}
`

### POST /search
- Auth: none (anonymous UUID)
- Request:
`json
{"anon_id":"uuid","lat":19.2403,"lng":73.1305,"radius_km":5,"items":[{"medicine_id":"uuid","requested_qty":1}]}
`
- Behavior: PostGIS ST_DWithin; excludes expired/quarantined batches; computes estimate/confidence/ranking; logs search_event with coarse area_cell only (no exact lat/lng stored).
- Response 200:
`json
{
  "best_single_pharmacy": {"pharmacy_id":"uuid","name":"Shree Medico","distance_km":1.2,"coverage":1.0,"score":0.86},
  "results":[
    {
      "pharmacy_id":"uuid","name":"Shree Medico","distance_km":1.2,"last_sync_at":"2026-12-18T09:00:00Z",
      "coverage":1.0,"mean_confidence":0.91,"rank_score":0.86,
      "items":[
        {"medicine_id":"uuid","status":"IN_STOCK","confidence":0.91,"confidence_label":"HIGH","est_quantity":28.0,
         "explanation":"Last reported 40, avg daily sales 6, 2 days since sync",
         "substitutes":[]}
      ]
    }
  ]
}
`
- Substitute entry (only when unavailable): {"medicine_id":"uuid","brand_name":"Calpol 650","salt_composition":"paracetamol","strength":"650 mg","dosage_form":"tablet","confidence":0.88,"distance_km":1.8,"confirm_with_pharmacist":true,"reason":"Identical salt/strength/form; original unavailable"}

### POST /feedback
- Auth: none
- Request:
`json
{"anon_id":"uuid","pharmacy_id":"uuid","medicine_id":"uuid","available":false,"reported_at":"2026-12-18T11:00:00Z","source":"PATIENT_APP"}
`
- Response 201: {"id":"uuid","accepted":true} (also affects confidence per rules)

---
## 8) Audit / observability (minimal)
### GET /pharmacies/{pharmacy_id}/audit
- Auth: JWT owner/admin
- Returns suggestion/selection/manual/ingest audit entries.

## Notes / boundaries
- No image OCR. No forecasting/alert/reorder/surplus/reserve/notify endpoints (other developers) except data compatibility.
- Ranking weights, confidence tau/thresholds, low-stock days/pack fallback are config-driven.
- All demo seed data labeled synthetic.
