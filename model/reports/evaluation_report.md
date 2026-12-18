# Pharmora AI/ML Evaluation Report

> **Dataset label:** Synthetic Data (8 pharmacies × 80 medicines × 18 months ending 2026-12-18, `seed=42`).

## 1. M1 Demand Forecasting — Rolling-Origin Backtest (10 Weekly Folds)

| Horizon | Model | WAPE | Floored MAPE (floor=1) | P10–P90 Coverage (target ~80%) |
| --- | --- | --- | --- | --- |
| 7-day | Global XGBoost | 26.06% | 35.32% | 77.8% |
| 7-day | 28d MA Baseline | 29.30% | 39.22% | 68.8% |
| 30-day | Global XGBoost | 17.97% | 22.04% | 75.8% |
| 30-day | 28d MA Baseline | 26.01% | 28.72% | 51.7% |

## 2. M2 Shortage Alert Evaluation (Tuned Threshold)

- **Best threshold:** `0.4`
- **Precision:** `0.805`
- **Recall:** `0.776`
- **F1 Score:** `0.790`
- **True stockout rate (eval set):** `27.6%`

## 3. 12-Month Policy Simulation (With Pharmora vs Static Baseline)

Scaled to full 640 pharmacy–medicine pairs (sampled 120 pairs):

| Metric | Static Baseline | With Pharmora | Improvement |
| --- | --- | --- | --- |
| Expired units | 30,634.9 | 205.7 | 99.3% reduction |
| Stockout pair-days | 12,677 | 5,296 | 58.2% reduction |
| Avg stock value (INR) | ₹3,727,480 | ₹1,185,784 | — |

Units saved from expiry range: **P10=23,734.8 | P50=30,429.2 | P90=37,123.6**.

## 4. Patient-Side Usefulness Metric

- **Share of 2–4 medicine prescription searches fully served by one pharmacy:** `100.0%` (across 300 simulated baskets within 5 km).

## 5. Generated Charts

- `forecast_band_vs_actual.png`
- `wape_mape_comparison.png`
- `shortage_pr_tuning.png`
- `simulation_waste_stockouts.png`
- `xgb_feature_importances.png`
