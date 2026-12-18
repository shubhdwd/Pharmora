"""M1 demand forecasting served from the trained global XGBoost quantile model.

This module loads ``m1_xgb_v1.joblib`` (6 boosters: 7d/30d x P10/P50/P90, trained in
``model/ml/forecast.py``) and serves forecasts from live ``sales_daily`` rows. Features
are recomputed exactly as in ``model/ml/features.py`` (23 causal features) and pairs are
routed through the same tier ladder used in training:

* < 28 days of history       -> ``cold_start``   (moving average of what exists)
* > 60% zero-sales days       -> ``intermittent`` (Croston SBA)
* < 56 days (features undefined) -> ``mid_history`` (28-day MA)
* otherwise                   -> ``xgb_global``  (trained model), with automatic fallback to
  the MA baseline when the model's trailing 4-week WAPE is > 1.3x the baseline's.

If the artifact or ``xgboost`` is unavailable the service reports ``available=False`` and
callers keep using their statistical estimator, so the API never breaks.
"""

from __future__ import annotations

import logging
import math
import threading
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import numpy as np

from app.config import settings

logger = logging.getLogger("medisyn.ml")

FEATURE_COLUMNS = [
    "lag_sum_7d", "lag_sum_14d", "lag_sum_28d", "lag_7d", "lag_14d", "lag_28d",
    "roll_mean_7d", "roll_std_7d", "roll_mean_28d", "roll_std_28d", "roll_mean_56d",
    "roll_std_56d", "trend_7_vs_28", "weekday", "month", "is_monsoon", "is_winter",
    "category_code", "area_erx_count", "area_unmet_searches", "pharmacy_size_code",
    "is_chronic", "is_critical",
]

COLD_START_DAYS = 28
XGB_MIN_DAYS = 56  # longest causal window used by the features
INTERMITTENT_ZERO_RATIO = 0.60
FALLBACK_WAPE_MULTIPLIER = 1.30
HORIZONS = (7, 30)
MONSOON_MONTHS = {6, 7, 8, 9}
WINTER_MONTHS = {11, 12, 1, 2}

# Category vocabulary seen in training (sorted, as in attach_xgb_features).
_TRAIN_CATEGORIES = [
    "allergy", "antibiotic", "chronic_bp", "chronic_cardiac", "chronic_diabetes",
    "chronic_lipid", "cold_allergy", "cough", "critical_anticoag", "critical_insulin",
    "critical_neuro", "critical_thyroid", "derma", "fever", "gi", "ophthalmic", "ors",
    "pain_fever", "pain_topical", "respiratory", "supplement",
]
_CATEGORY_ALIASES = {
    "diabetes": "chronic_diabetes", "gastro": "gi", "neuro": "critical_neuro",
    "allergy": "allergy", "cold & flu": "cold_allergy", "skin": "derma",
    "cardiac & bp": "chronic_bp", "fever & pain": "pain_fever", "vitamins": "supplement",
    "respiratory": "respiratory", "antibiotic": "antibiotic", "thyroid": "critical_thyroid",
}
_CHRONIC = {"chronic_bp", "chronic_cardiac", "chronic_diabetes", "chronic_lipid", "critical_thyroid"}


def _category_code(category: Optional[str]) -> tuple[int, int]:
    raw = (category or "").strip().lower()
    canon = _CATEGORY_ALIASES.get(raw, raw)
    code = _TRAIN_CATEGORIES.index(canon) if canon in _TRAIN_CATEGORIES else -1
    return code, int(canon in _CHRONIC)


@dataclass
class PairForecast:
    tier: str
    model_version: str
    q7: tuple[float, float, float]
    q30: tuple[float, float, float]
    xgb_wape_7d: Optional[float] = None
    ma_wape_7d: Optional[float] = None
    fallback_used: bool = False
    history_days: int = 0

    def quantiles(self, horizon: int) -> tuple[float, float, float]:
        if horizon <= 7:
            return self.q7
        if horizon >= 30:
            return self.q30
        w = (horizon - 7) / 23.0
        return tuple(a + w * (b - a) for a, b in zip(self.q7, self.q30))  # type: ignore[return-value]

    def as_dict(self) -> dict:
        return {
            "tier": self.tier,
            "modelVersion": self.model_version,
            "p7": dict(zip(("p10", "p50", "p90"), (round(v, 2) for v in self.q7))),
            "p30": dict(zip(("p10", "p50", "p90"), (round(v, 2) for v in self.q30))),
            "xgbWape7d": self.xgb_wape_7d,
            "maWape7d": self.ma_wape_7d,
            "fallbackUsed": self.fallback_used,
            "historyDays": self.history_days,
        }


@dataclass
class _Model:
    version: str
    models: dict = field(default_factory=dict)


_model: Optional[_Model] = None
_model_error: Optional[str] = None
_lock = threading.Lock()


def _artifact_path() -> Path:
    if settings.ml_model_path:
        return Path(settings.ml_model_path)
    local = Path(__file__).resolve().parents[1] / "ml_artifacts" / "m1_xgb_v1.joblib"
    if local.exists():
        return local
    return Path(__file__).resolve().parents[3] / "model" / "models" / "m1_xgb" / "m1_xgb_v1.joblib"


def get_model() -> Optional[_Model]:
    global _model, _model_error
    if not settings.ml_model_enabled:
        return None
    if _model is not None or _model_error is not None:
        return _model
    with _lock:
        if _model is None and _model_error is None:
            try:
                import joblib  # noqa: WPS433

                payload = joblib.load(_artifact_path())
                _model = _Model(version=payload["version"], models=payload["models"])
                logger.info("Loaded M1 model %s", _model.version)
            except Exception as exc:  # pragma: no cover - depends on environment
                _model_error = f"{type(exc).__name__}: {exc}"
                logger.warning("M1 model unavailable, using statistical fallback: %s", _model_error)
    return _model


def model_status() -> dict:
    m = get_model()
    return {
        "available": m is not None,
        "version": m.version if m else None,
        "error": _model_error,
        "artifact": str(_artifact_path()),
    }


def _monotonic(a: float, b: float, c: float) -> tuple[float, float, float]:
    v = sorted(max(0.0, float(x)) for x in (a, b, c))
    return v[0], v[1], v[2]


def _ma_quantiles(arr: np.ndarray, horizon: int) -> tuple[float, float, float]:
    window = arr[-28:] if len(arr) >= 28 else arr
    if len(window) == 0:
        return 0.0, 0.0, 0.0
    mu_d = float(np.mean(window))
    sd_d = float(np.std(window)) if len(window) > 1 else max(0.25 * mu_d, 0.1)
    mu = mu_d * horizon
    sig = max(sd_d * math.sqrt(horizon), 0.15 * mu, 0.25)
    return _monotonic(mu - 1.28 * sig, mu, mu + 1.28 * sig)


def _croston_rate(arr: np.ndarray, alpha: float = 0.2) -> float:
    nz = np.where(arr > 0)[0]
    if len(nz) == 0:
        return 0.0
    if len(nz) == 1:
        return float(arr[nz[0]] / max(len(arr), 1))
    z = float(arr[nz[0]])
    p = float(max(1, nz[0] + 1))
    prev = int(nz[0])
    for idx in nz[1:]:
        z = alpha * float(arr[idx]) + (1 - alpha) * z
        p = alpha * float(idx - prev) + (1 - alpha) * p
        prev = int(idx)
    return max(0.0, (1 - alpha / 2) * (z / max(p, 1.0)))


def _impute_censored(units: np.ndarray, stockout: np.ndarray) -> np.ndarray:
    """Replace stockout-censored days with trailing 28-day uncensored mean (causal)."""
    out = units.astype(float).copy()
    for t in np.where(stockout)[0]:
        lo = max(0, t - 28)
        hist = units[lo:t][~stockout[lo:t]]
        if len(hist):
            out[t] = max(out[t], float(np.mean(hist)))
    return out


def _std(x: np.ndarray) -> float:
    return float(np.std(x, ddof=1)) if len(x) >= 2 else 0.0


def _feature_row(arr: np.ndarray, t: int, day: date, static: dict) -> list[float]:
    def tail(k: int) -> np.ndarray:
        return arr[max(0, t - k + 1): t + 1]

    rm7, rm28 = float(np.mean(tail(7))), float(np.mean(tail(28)))
    feats = {
        "lag_sum_7d": float(tail(7).sum()),
        "lag_sum_14d": float(tail(14).sum()),
        "lag_sum_28d": float(tail(28).sum()),
        "lag_7d": float(arr[t - 7]) if t >= 7 else 0.0,
        "lag_14d": float(arr[t - 14]) if t >= 14 else 0.0,
        "lag_28d": float(arr[t - 28]) if t >= 28 else 0.0,
        "roll_mean_7d": rm7,
        "roll_std_7d": _std(tail(7)),
        "roll_mean_28d": rm28,
        "roll_std_28d": _std(tail(28)),
        "roll_mean_56d": float(np.mean(tail(56))),
        "roll_std_56d": _std(tail(56)),
        "trend_7_vs_28": rm7 / max(rm28, 0.25),
        "weekday": float(day.weekday()),
        "month": float(day.month),
        "is_monsoon": float(day.month in MONSOON_MONTHS),
        "is_winter": float(day.month in WINTER_MONTHS),
        **static,
    }
    return [feats[c] for c in FEATURE_COLUMNS]


def _predict(model: _Model, rows: list[list[float]], horizon: int) -> np.ndarray:
    X = np.asarray(rows, dtype=float)
    preds = [np.clip(model.models[(horizon, q)].predict(X), 0.0, None) for q in (0.1, 0.5, 0.9)]
    return np.sort(np.vstack(preds), axis=0)  # shape (3, n)


def forecast_series(
    series_by_med: dict[str, list[tuple[date, float, bool]]],
    static_by_med: dict[str, dict],
    *,
    as_of: Optional[date] = None,
) -> dict[str, PairForecast]:
    """Forecast every medicine series. ``series`` is (date, units, stockout) per day,
    contiguous and ending on the as-of day. Returns tiered P10/P50/P90 for 7d & 30d."""
    model = get_model()
    if model is None:
        return {}
    as_of = as_of or (date.today() - timedelta(days=1))
    out: dict[str, PairForecast] = {}
    xgb_jobs: list[tuple[str, np.ndarray, list[int]]] = []
    rows: list[list[float]] = []

    for mid, series in series_by_med.items():
        first = next((i for i, (_, u, _) in enumerate(series) if u > 0), None)
        if first is None:
            out[mid] = PairForecast("no_sales", model.version, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
            continue
        hist = series[first:]
        units = np.array([u for _, u, _ in hist], dtype=float)
        stock = np.array([bool(s) for _, _, s in hist])
        arr = _impute_censored(units, stock)
        n = len(arr)
        zero_ratio = float(np.mean(units == 0))
        ma7, ma30 = _ma_quantiles(arr, 7), _ma_quantiles(arr, 30)

        if n < COLD_START_DAYS:
            out[mid] = PairForecast("cold_start", "baseline_ma_v1", ma7, ma30, history_days=n)
        elif zero_ratio > INTERMITTENT_ZERO_RATIO:
            rate = _croston_rate(arr)
            q = []
            for h in HORIZONS:
                mu = rate * h
                sig = max(math.sqrt(max(mu, 0.1)) * 1.1, 0.25)
                q.append(_monotonic(mu - 1.28 * sig, mu, mu + 1.28 * sig))
            out[mid] = PairForecast("intermittent", "croston_sba_v1", q[0], q[1], history_days=n)
        elif n < XGB_MIN_DAYS:
            out[mid] = PairForecast("mid_history", "baseline_ma_v1", ma7, ma30, history_days=n)
        else:
            static = static_by_med.get(mid, {})
            # latest row + 4 weekly checkpoints whose 7d actuals are known (WAPE ladder)
            eval_idx = [n - 1 - 7 - 7 * k for k in range(4)]
            eval_idx = [i for i in eval_idx if i >= 28]
            idxs = [n - 1] + eval_idx
            for i in idxs:
                day = as_of - timedelta(days=(n - 1 - i))
                rows.append(_feature_row(arr, i, day, static))
            xgb_jobs.append((mid, arr, idxs))
            out[mid] = PairForecast("xgb_global", model.version, ma7, ma30, history_days=n)

    if rows:
        p7 = _predict(model, rows, 7)
        p30 = _predict(model, rows, 30)
        cursor = 0
        for mid, arr, idxs in xgb_jobs:
            pf = out[mid]
            latest = cursor
            pf.q7 = _monotonic(*p7[:, latest])
            pf.q30 = _monotonic(*p30[:, latest])
            evals = idxs[1:]
            if evals:
                actual = np.array([arr[i + 1: i + 8].sum() for i in evals])
                denom = float(np.abs(actual).sum())
                if denom > 1e-6:
                    xgb_p50 = p7[1, cursor + 1: cursor + 1 + len(evals)]
                    ma_p50 = np.array([np.mean(arr[max(0, i - 27): i + 1]) * 7 for i in evals])
                    pf.xgb_wape_7d = round(float(np.abs(actual - xgb_p50).sum() / denom), 4)
                    pf.ma_wape_7d = round(float(np.abs(actual - ma_p50).sum() / denom), 4)
                    if pf.xgb_wape_7d > FALLBACK_WAPE_MULTIPLIER * pf.ma_wape_7d:
                        pf.q7, pf.q30 = _ma_quantiles(arr, 7), _ma_quantiles(arr, 30)
                        pf.tier, pf.model_version, pf.fallback_used = "xgb_fallback_ma", "baseline_ma_v1", True
            cursor += len(idxs)
    return out


def static_features(*, category: Optional[str], criticality: Optional[str], area_unmet_week: float) -> dict:
    code, chronic = _category_code(category)
    return {
        "category_code": float(code),
        "area_erx_count": 0.0,  # e-Rx feed not connected yet; training default for unseen weeks
        "area_unmet_searches": float(area_unmet_week),
        "pharmacy_size_code": 1.0,
        "is_chronic": float(chronic),
        "is_critical": float((criticality or "").upper() == "CRITICAL"),
    }
