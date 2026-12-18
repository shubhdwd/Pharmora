"""M1: Tiered demand forecasting with global XGBoost quantile model + fallback ladder.

Tiers by history length & intermittency:
- <28 days (cold_start): area-level medicine avg scaled by pharmacy sales volume ratio
- 28-90 days (mid_history): 28-day moving average with weekday adjustment
- >60% zero-sales days (intermittent): Croston SBA method
- 90+ days non-intermittent (xgb_global): global XGBoost quantile regressors (P10/P50/P90)
  for 7-day and 30-day forward sums, with automatic 1.3x MA-baseline fallback ladder.
"""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

from ml.config import (
    COLD_START_DAYS,
    FALLBACK_WAPE_MULTIPLIER,
    FORECAST_HORIZONS,
    INTERMITTENT_ZERO_RATIO,
    MID_HISTORY_DAYS,
    MODEL_VERSION_PREFIX,
    MODELS_DIR,
    QUANTILES,
    RANDOM_SEED,
)
from ml.features import FEATURE_COLUMNS, add_forward_targets


def scale_horizon(forecast_7d: dict, forecast_30d: dict, days: float) -> tuple[float, float]:
    """Consistent horizon bridge mapping 7d & 30d P10/P50/P90 sums to arbitrary horizon `days`.

    Explicit assumption documented in README.md:
    - days <= 7: linear in mu, sqrt(days/7) in sigma from 7d quantile width / 2.56
    - 7 < days <= 30: piecewise linear interpolation in mu and sigma between 7d and 30d
    - days > 30: linear extrapolation in mu, sqrt(days/30) in sigma from 30d
    """
    d = max(0.0, float(days))
    if d <= 0.0:
        return 0.0, 0.0

    p10_7, p50_7, p90_7 = float(forecast_7d["p10"]), float(forecast_7d["p50"]), float(forecast_7d["p90"])
    p10_30, p50_30, p90_30 = float(forecast_30d["p10"]), float(forecast_30d["p50"]), float(forecast_30d["p90"])

    sig_7 = max(0.0, (p90_7 - p10_7) / 2.56)
    sig_30 = max(0.0, (p90_30 - p10_30) / 2.56)

    if d <= 7.0:
        mu = p50_7 * (d / 7.0)
        sigma = sig_7 * math.sqrt(d / 7.0)
    elif d <= 30.0:
        w = (d - 7.0) / 23.0
        mu = p50_7 + w * (p50_30 - p50_7)
        sigma = sig_7 + w * (sig_30 - sig_7)
    else:
        mu = p50_30 * (d / 30.0)
        sigma = sig_30 * math.sqrt(d / 30.0)

    return max(0.0, mu), max(0.0, sigma)


def _enforce_monotonic(p10: float, p50: float, p90: float) -> tuple[float, float, float]:
    p10 = max(0.0, float(p10))
    p50 = max(0.0, float(p50))
    p90 = max(0.0, float(p90))
    vals = sorted([p10, p50, p90])
    return round(vals[0], 3), round(vals[1], 3), round(vals[2], 3)


def _croston_sba_rate(series: np.ndarray, alpha: float = 0.2) -> float:
    """Croston Syntetos-Boylan Approximation daily demand rate for intermittent series."""
    nz = np.where(series > 0)[0]
    if len(nz) == 0:
        return 0.0
    if len(nz) == 1:
        return float(series[nz[0]] / max(len(series), 1))

    z = float(series[nz[0]])
    p = float(max(1, nz[0] + 1))
    prev_idx = int(nz[0])
    for idx in nz[1:]:
        demand = float(series[idx])
        interval = float(idx - prev_idx)
        z = alpha * demand + (1.0 - alpha) * z
        p = alpha * interval + (1.0 - alpha) * p
        prev_idx = int(idx)
    rate = (1.0 - alpha / 2.0) * (z / max(p, 1.0))
    return max(0.0, float(rate))


def _ma_baseline_quantiles(series: np.ndarray, horizon: int) -> tuple[float, float, float]:
    """28-day moving average baseline with empirical std-based P10/P90 band."""
    window = series[-28:] if len(series) >= 28 else series
    if len(window) == 0:
        return 0.0, 0.0, 0.0
    mu_daily = float(np.mean(window))
    sd_daily = float(np.std(window)) if len(window) > 1 else max(0.25 * mu_daily, 0.1)
    mu = mu_daily * horizon
    sig = max(sd_daily * math.sqrt(horizon), 0.15 * mu, 0.25)
    return _enforce_monotonic(mu - 1.28 * sig, mu, mu + 1.28 * sig)


class GlobalXGBQuantileForecaster:
    """Trains and serves global XGBoost quantile models for 7d and 30d forward sums."""

    def __init__(self, version: Optional[str] = None, random_state: int = RANDOM_SEED):
        self.version = version or f"{MODEL_VERSION_PREFIX}_v1"
        self.random_state = random_state
        self.models: dict[tuple[int, float], xgb.XGBRegressor] = {}
        self.feature_importances_: dict[str, float] = {}
        self.trained_at: Optional[str] = None

    def fit(self, feat_df: pd.DataFrame, max_train_rows: int = 120_000) -> "GlobalXGBQuantileForecaster":
        """Fit 6 quantile XGBoost models: (7d, 30d) x (P10, P50, P90)."""
        train_all = add_forward_targets(feat_df, horizons=FORECAST_HORIZONS)
        # Keep only non-intermittent 90+ day history rows for global model training
        pair_counts = train_all.groupby(["pharmacy_id", "medicine_id"])["date"].transform("count")
        zero_ratio = train_all.groupby(["pharmacy_id", "medicine_id"])["units"].transform(
            lambda s: (s == 0).mean()
        )
        eligible = train_all[(pair_counts >= MID_HISTORY_DAYS) & (zero_ratio <= INTERMITTENT_ZERO_RATIO)].copy()
        if eligible.empty:
            eligible = train_all.copy()

        # Sample deterministically if very large to keep hackathon training fast (~5-15s)
        rng = np.random.default_rng(self.random_state)
        importances_accum: dict[str, float] = {col: 0.0 for col in FEATURE_COLUMNS}
        imp_count = 0

        for h in FORECAST_HORIZONS:
            tcol = f"target_{h}d"
            sub = eligible.dropna(subset=[tcol])
            if len(sub) > max_train_rows:
                idx = rng.choice(sub.index.to_numpy(), size=max_train_rows, replace=False)
                sub = sub.loc[idx]

            X = sub[FEATURE_COLUMNS].astype(float)
            y = sub[tcol].astype(float).clip(lower=0.0)

            for q in QUANTILES:
                model = xgb.XGBRegressor(
                    objective="reg:quantileerror",
                    quantile_alpha=q,
                    n_estimators=110,
                    max_depth=5,
                    learning_rate=0.07,
                    subsample=0.8,
                    colsample_bytree=0.8,
                    min_child_weight=5,
                    random_state=self.random_state,
                    n_jobs=4,
                    tree_method="hist",
                )
                model.fit(X, y)
                self.models[(h, q)] = model

                if abs(q - 0.5) < 1e-6:
                    for col, imp in zip(FEATURE_COLUMNS, model.feature_importances_):
                        importances_accum[col] += float(imp)
                    imp_count += 1

        if imp_count > 0:
            self.feature_importances_ = {
                k: round(v / imp_count, 6) for k, v in importances_accum.items()
            }
        self.trained_at = datetime.now().isoformat(timespec="seconds")
        return self

    def predict_frame(self, df: pd.DataFrame, horizon: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        X = df[FEATURE_COLUMNS].astype(float)
        p10 = np.clip(self.models[(horizon, 0.1)].predict(X), 0.0, None)
        p50 = np.clip(self.models[(horizon, 0.5)].predict(X), 0.0, None)
        p90 = np.clip(self.models[(horizon, 0.9)].predict(X), 0.0, None)
        # Ensure monotonicity row-wise
        stacked = np.sort(np.vstack([p10, p50, p90]), axis=0)
        return stacked[0], stacked[1], stacked[2]

    def save(self, models_dir: Path = MODELS_DIR) -> Path:
        models_dir.mkdir(parents=True, exist_ok=True)
        artifact_path = models_dir / f"{self.version}.joblib"
        payload = {
            "version": self.version,
            "trained_at": self.trained_at,
            "feature_columns": FEATURE_COLUMNS,
            "models": self.models,
            "feature_importances": self.feature_importances_,
        }
        joblib.dump(payload, artifact_path)

        meta_path = models_dir / f"{self.version}_metadata.json"
        meta = {
            "version": self.version,
            "trained_at": self.trained_at,
            "feature_columns": FEATURE_COLUMNS,
            "horizons": list(FORECAST_HORIZONS),
            "quantiles": list(QUANTILES),
            "feature_importances": self.feature_importances_,
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        return artifact_path

    @classmethod
    def load(cls, path: Path) -> "GlobalXGBQuantileForecaster":
        payload = joblib.load(path)
        obj = cls(version=payload["version"])
        obj.trained_at = payload.get("trained_at")
        obj.models = payload["models"]
        obj.feature_importances_ = payload.get("feature_importances", {})
        return obj


def _compute_pair_trailing_4w_wape(
    pair_df: pd.DataFrame,
    forecaster: Optional[GlobalXGBQuantileForecaster],
    horizon: int = 7,
) -> tuple[Optional[float], Optional[float]]:
    """Compute trailing 4-week WAPE for XGB vs MA baseline on a single pair."""
    if len(pair_df) < 42 or forecaster is None:
        return None, None
    # Evaluate on last 4 weekly checkpoints where target_7d is known
    arr = pair_df["units_imputed"].to_numpy(dtype=float)
    eval_indices = [len(pair_df) - 1 - horizon - 7 * k for k in range(4)]
    eval_indices = [i for i in eval_indices if i >= 28]
    if not eval_indices:
        return None, None

    actuals = np.array([arr[i + 1 : i + 1 + horizon].sum() for i in eval_indices])
    denom = float(np.sum(np.abs(actuals)))
    if denom <= 1e-6:
        return None, None

    sub = pair_df.iloc[eval_indices]
    _, xgb_p50, _ = forecaster.predict_frame(sub, horizon=horizon)
    xgb_wape = float(np.sum(np.abs(actuals - xgb_p50)) / denom)

    ma_preds = np.array([
        np.mean(arr[max(0, i - 27) : i + 1]) * horizon for i in eval_indices
    ])
    ma_wape = float(np.sum(np.abs(actuals - ma_preds)) / denom)
    return xgb_wape, ma_wape


def generate_forecasts(
    feat_df: pd.DataFrame,
    forecaster: Optional[GlobalXGBQuantileForecaster] = None,
    as_of_date: str | pd.Timestamp | None = None,
) -> tuple[list[dict], list[dict]]:
    """Generate 7d & 30d forecasts for every (pharmacy_id, medicine_id) with tiered routing.

    Returns:
        forecasts: list of ForecastRecord-compatible dicts
        error_records: list of ForecastErrorRecord-compatible dicts (trailing 4w tracking)
    """
    df = feat_df.sort_values(["pharmacy_id", "medicine_id", "date"]).copy()
    if as_of_date is None:
        cutoff = df["date"].max()
    else:
        cutoff = pd.to_datetime(as_of_date)
        df = df[df["date"] <= cutoff].copy()

    # Precompute pharmacy total volume ratio & area-level medicine daily average for cold start
    recent_28 = df[df["date"] > cutoff - pd.Timedelta(days=28)]
    ph_vol = recent_28.groupby("pharmacy_id")["units_imputed"].mean()
    global_ph_vol = max(float(ph_vol.mean()), 1e-6)
    area_med_mean = recent_28.groupby(["area_cell", "medicine_id"])["units_imputed"].mean().to_dict()
    global_med_mean = recent_28.groupby("medicine_id")["units_imputed"].mean().to_dict()

    # Precompute latest row per pair for fast batch XGBoost inference
    latest_rows = df.groupby(["pharmacy_id", "medicine_id"], as_index=False).tail(1).copy()
    latest_xgb_preds: dict[tuple[str, str, int], tuple[float, float, float]] = {}

    if forecaster is not None and not latest_rows.empty:
        try:
            for h in FORECAST_HORIZONS:
                p10s, p50s, p90s = forecaster.predict_frame(latest_rows, horizon=h)
                for row, a, b, c in zip(latest_rows.itertuples(), p10s, p50s, p90s):
                    latest_xgb_preds[(row.pharmacy_id, row.medicine_id, h)] = _enforce_monotonic(a, b, c)
        except Exception:
            latest_xgb_preds = {}

    forecasts: list[dict] = []
    error_records: list[dict] = []
    as_of_str = cutoff.date().isoformat()
    model_ver = forecaster.version if forecaster is not None else "baseline_ma_v1"

    for (pid, mid), grp in df.groupby(["pharmacy_id", "medicine_id"]):
        arr = grp["units_imputed"].to_numpy(dtype=float)
        raw_units = grp["units"].to_numpy(dtype=float)
        n_days = len(grp)
        zero_ratio = float(np.mean(raw_units == 0)) if n_days > 0 else 1.0
        area_cell = str(grp["area_cell"].iloc[-1])

        # Determine routing tier
        if n_days < COLD_START_DAYS:
            tier = "cold_start"
        elif zero_ratio > INTERMITTENT_ZERO_RATIO:
            tier = "intermittent"
        elif n_days < MID_HISTORY_DAYS:
            tier = "mid_history"
        else:
            tier = "xgb_global"

        # Trailing 4-week WAPE comparison for fallback ladder on xgb_global
        xgb_wape_7, ma_wape_7 = (
            _compute_pair_trailing_4w_wape(grp, forecaster, horizon=7)
            if tier == "xgb_global"
            else (None, None)
        )

        # Record latest completed 7d forecast error entry
        if n_days >= 15 and forecaster is not None:
            eval_idx = n_days - 1 - 7
            if eval_idx >= 14:
                actual_7 = float(arr[eval_idx + 1 : eval_idx + 8].sum())
                try:
                    _, p50_arr, _ = forecaster.predict_frame(grp.iloc[[eval_idx]], horizon=7)
                    pred_7 = float(p50_arr[0])
                except Exception:
                    pred_7 = float(np.mean(arr[max(0, eval_idx - 27) : eval_idx + 1]) * 7)
                error_records.append({
                    "pharmacy_id": pid,
                    "medicine_id": mid,
                    "date": grp["date"].iloc[eval_idx].date().isoformat(),
                    "horizon_days": 7,
                    "predicted_p50": round(pred_7, 3),
                    "actual": round(actual_7, 3),
                    "abs_error": round(abs(actual_7 - pred_7), 3),
                    "wape_4w": round(xgb_wape_7, 4) if xgb_wape_7 is not None else None,
                    "used_fallback": bool(
                        xgb_wape_7 is not None
                        and ma_wape_7 is not None
                        and ma_wape_7 > 0
                        and xgb_wape_7 > FALLBACK_WAPE_MULTIPLIER * ma_wape_7
                    ),
                    "model_version": model_ver,
                })

        for h in FORECAST_HORIZONS:
            fallback_used = False
            fallback_reason = None

            if tier == "cold_start":
                base_daily = area_med_mean.get((area_cell, mid), global_med_mean.get(mid, 1.0))
                vol_ratio = float(ph_vol.get(pid, global_ph_vol)) / global_ph_vol
                mu = max(0.2, base_daily * vol_ratio * h)
                sig = max(0.30 * mu, 0.5)
                p10, p50, p90 = _enforce_monotonic(mu - 1.28 * sig, mu, mu + 1.28 * sig)
                ver = "cold_start_area_scaled_v1"

            elif tier == "mid_history":
                p10, p50, p90 = _ma_baseline_quantiles(arr, h)
                # Mild weekday adjustment based on next day's weekday in recent 28d
                next_wd = (cutoff.weekday() + 1) % 7
                wd_vals = grp.tail(28)
                overall_m = max(float(wd_vals["units_imputed"].mean()), 0.1)
                wd_sub = wd_vals[wd_vals["weekday"] == next_wd]["units_imputed"]
                adj = float(wd_sub.mean() / overall_m) if len(wd_sub) > 0 else 1.0
                adj = max(0.85, min(1.15, adj))
                p10, p50, p90 = _enforce_monotonic(p10 * adj, p50 * adj, p90 * adj)
                ver = "mid_history_ma28_wd_v1"

            elif tier == "intermittent":
                rate = _croston_sba_rate(arr)
                mu = rate * h
                sig = max(math.sqrt(max(mu, 0.1)) * 1.1, 0.25)
                p10, p50, p90 = _enforce_monotonic(mu - 1.28 * sig, mu, mu + 1.28 * sig)
                ver = "intermittent_croston_sba_v1"

            else:  # xgb_global
                if (pid, mid, h) not in latest_xgb_preds:
                    p10, p50, p90 = _ma_baseline_quantiles(arr, h)
                    fallback_used = True
                    fallback_reason = "xgb_inference_unavailable"
                    ver = "fallback_ma28_v1"
                elif (
                    xgb_wape_7 is not None
                    and ma_wape_7 is not None
                    and ma_wape_7 > 0
                    and xgb_wape_7 > FALLBACK_WAPE_MULTIPLIER * ma_wape_7
                ):
                    p10, p50, p90 = _ma_baseline_quantiles(arr, h)
                    fallback_used = True
                    fallback_reason = f"trailing_4w_wape_ratio_{xgb_wape_7 / ma_wape_7:.2f}x_gt_1.30x"
                    ver = "fallback_ma28_v1"
                else:
                    p10, p50, p90 = latest_xgb_preds[(pid, mid, h)]
                    ver = model_ver

            forecasts.append({
                "pharmacy_id": pid,
                "medicine_id": mid,
                "as_of_date": as_of_str,
                "horizon_days": h,
                "p10": p10,
                "p50": p50,
                "p90": p90,
                "tier": tier,
                "model_version": ver,
                "fallback_used": fallback_used,
                "fallback_reason": fallback_reason,
            })

    return forecasts, error_records
