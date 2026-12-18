# Pharmora AI/ML Package (`pharmora_ai/`)

Complete AI/ML, synthetic data, evaluation, and teammate handoff package for **PS19: AI-Powered Smart Medicine Availability and Pharmacy Inventory Prediction System**.

> **Synthetic-Data Disclaimer:** All sales, batch stock, search events, e-Rx signals, and evaluation metrics in this package are computed on **Synthetic Data (8 pharmacies × 80 medicines × 18 months ending 2026-12-18, `seed=42`)** modeled for a dense Kalyan West urban cluster (~0.4–4.8 km radius). No real patient data or PII is used.

## One-Command Quickstart

```bash
pip install -r requirements.txt
python data/synth_generator.py && python ml/pipeline.py && python ml/backtest.py && pytest tests/ -v
```

## Individual CLI Commands

| Step | Command | Purpose |
| --- | --- | --- |
| 1. Generate data | `python data/synth_generator.py` | Creates `pharmacies.csv`, `suppliers.csv`, 18-month `data/generated/*`, `demo_manifest.json`, and two messy CSV exports |
| 2. Run pipeline | `python ml/pipeline.py` | Matches messy CSVs, trains/saves `models/m1_xgb/m1_xgb_v1.joblib`, runs M1–M5 + surplus match, writes `outputs/*.json` & `*.csv` |
| 3. Run backtest | `python ml/backtest.py` | Runs 10 weekly rolling-origin folds, M2 P/R tuning, 12-month policy simulation, patient fulfillment share, writes `reports/*` |
| 4. Run tests | `pytest tests/ -v` | Executes 47 unit & integration tests (matcher, 34 M5 cases, all 5 demo scenarios, privacy & invariants) |
| 5. Scheduler hook | `python worker_hook_example.py --once` | Minimal APScheduler wrapper (`hourly`, `nightly 02:00 IST`, `weekly Sun 03:00 IST`) |

## Teammate Handoff Contracts

### 1. Backend Teammate
Seed your PostgreSQL tables directly from `outputs/*.json` (or `*.csv`). All schemas mirror `ml/schemas.py`.

**Required Schema Gap Fixes included in `ml/schemas.py`:**
1. `forecast_error` table (`pharmacy_id, medicine_id, date, horizon_days, predicted_p50, actual, abs_error, wape_4w, used_fallback, model_version`)
2. `pending_orders` table (`id, pharmacy_id, medicine_id, qty, expected_date, status`)
3. `review_queue` table (`id, raw_name, extracted_strength, extracted_form, candidate_medicine_id, score, status, source_file`)
4. Nullable `batch_no` on `alert` so M3 expiry alerts preserve uniqueness on `(pharmacy_id, medicine_id, type, batch_no)`
5. Nullable `medicine_id` override on `supplier` (NULL = pharmacy default, non-NULL = medicine-specific lead time/MOQ)

**Parity Helpers (`ml/stock_estimator.py`):**
- `estimate_stock(last_qty, avg_7d_daily_sales, days_since_as_of, pack_size, manual_out)`
- `compute_confidence(age_hours, sync_mode, recent_neg_feedback_48h, recent_pos_feedback_48h)`
- `rank_pharmacies(basket_items, pharmacy_states, radius_km)`
- `score_surplus_matches(listing, shortage_alerts, pharmacies_coords, max_km=5.0)`

### 2. Connector Teammate
- Test CSV parsers against both distinct messy layouts in `data/sample_exports/`:
  - `billing_a_export.csv`: `ITEM_DESC, BATCH_NO, BAL_QTY, EXP_DT, SALE_QTY, BILL_DT` (`DD-MM-YY`)
  - `billing_b_export.csv`: `Product Name, Batch, CurrentStock, Expiry, UnitsSold, Date` (`YYYY/MM/DD`)
- Pass raw medicine names into `MedicineMatcher.match(raw_name, source_file)`:
  - `>= 90`: `accept`
  - `75–90`: `review` (write to `review_queue`)
  - `< 75`: `reject`
- Call `matcher.confirm_review(raw_name, medicine_id)` after pharmacist review to append into the alias table.

### 3. Frontend Teammate
- Ready-to-render demo payloads live in `outputs/`:
  - `alerts.json` (M2 shortage + M3 expiry alerts with plain-word `reason_text`)
  - `reorder_suggestions.json` (M4 pack-rounded, MOQ-enforced order quantities + `order_by_date`)
  - `substitutes_demo.json` (M5 demo Rx: `MED013` returns exact same-salt matches; `MED069` is restricted & returns `[]`, always labeled `"confirm with pharmacist"`)
  - `surplus_matches_demo.json` (`PH002` near-expiry `MED013` matched to `PH001` open shortage within 1.09 km)
  - `reports/*.png` (5 light-background charts ready for pitch slides)

## Explicit Modeling Assumptions

- **Horizon Bridge (`ml.forecast.scale_horizon`):** M1 outputs 7-day and 30-day forward sums (`P10/P50/P90`). Arbitrary lead time `L` and review period `R` horizons are mapped via:
  - `days <= 7`: linear in `mu`, `sqrt(days / 7)` in `sigma` (where `sigma = (P90 - P10) / 2.56`)
  - `7 < days <= 30`: piecewise linear interpolation in `mu` and `sigma` between 7d and 30d
  - `days > 30`: linear extrapolation in `mu`, `sqrt(days / 30)` in `sigma`
- **Privacy Floor:** Anonymous unmet-demand insights are suppressed whenever `total_searches < 3` (`MIN_SEARCHES_PRIVACY`).
- **Restricted Substitution:** Insulin variants, anti-epileptics, and narrow-therapeutic-index medicines (`restricted_substitution=True`) are hard-excluded from M5 auto-substitution.
