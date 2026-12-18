"""Shared feature engineering: daily panel builder, open-day zero fill, censoring imputation, and area signals."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml.config import MIN_SEARCHES_PRIVACY, MONSOON_MONTHS, WINTER_MONTHS


def build_area_signals(
    erx_df: pd.DataFrame,
    search_df: pd.DataFrame,
    min_searches: int = MIN_SEARCHES_PRIVACY,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute weekly anonymous area signals and privacy-filtered unmet demand insights.

    Returns:
        area_weekly: (week_start, area_cell, medicine_id, erx_items, unmet_searches)
        privacy_filtered_unmet: unmet demand records with searches >= min_searches only
    """
    erx = erx_df.copy()
    erx["week_start"] = pd.to_datetime(erx["week_start"])

    srch = search_df.copy()
    srch["ts"] = pd.to_datetime(srch["ts"])
    srch["date"] = srch["ts"].dt.floor("D")
    # Align to Monday week_start
    srch["week_start"] = srch["date"] - pd.to_timedelta(srch["date"].dt.weekday, unit="D")
    srch["not_found"] = (~srch["found"].astype(bool)).astype(int)

    srch_agg = (
        srch.groupby(["week_start", "area_cell", "medicine_id"], as_index=False)
        .agg(total_searches=("anon_id", "count"), unmet_searches=("not_found", "sum"))
    )

    area_weekly = pd.merge(
        erx,
        srch_agg,
        on=["week_start", "area_cell", "medicine_id"],
        how="outer",
    )
    area_weekly["erx_items"] = area_weekly["erx_items"].fillna(0).astype(int)
    area_weekly["total_searches"] = area_weekly["total_searches"].fillna(0).astype(int)
    area_weekly["unmet_searches"] = area_weekly["unmet_searches"].fillna(0).astype(int)

    # Privacy filter: suppress unmet-demand insights below threshold
    privacy_filtered_unmet = area_weekly[area_weekly["total_searches"] >= min_searches].copy()
    privacy_filtered_unmet = privacy_filtered_unmet[privacy_filtered_unmet["unmet_searches"] > 0]
    return area_weekly, privacy_filtered_unmet


def filter_unmet_demand_privacy(
    search_df: pd.DataFrame,
    min_searches: int = MIN_SEARCHES_PRIVACY,
) -> pd.DataFrame:
    """Return unmet demand summary per (area_cell, medicine_id), suppressing counts < min_searches."""
    srch = search_df.copy()
    srch["not_found"] = (~srch["found"].astype(bool)).astype(int)
    agg = (
        srch.groupby(["area_cell", "medicine_id"], as_index=False)
        .agg(total_searches=("anon_id", "count"), unmet_searches=("not_found", "sum"))
    )
    agg = agg[agg["total_searches"] >= min_searches].copy()
    agg["unmet_rate"] = (agg["unmet_searches"] / agg["total_searches"]).round(4)
    return agg


def build_daily_panel(
    sales_df: pd.DataFrame,
    pharmacies_df: pd.DataFrame,
    drugs_df: pd.DataFrame,
    as_of_date: pd.Timestamp | str | None = None,
) -> pd.DataFrame:
    """Build complete daily panel per (pharmacy_id, medicine_id, date) with censoring imputation.

    Rules:
    - Missing rows inside a pair's active history window are filled with units=0 ONLY when open_flag=True.
    - Closed days (open_flag=False) are flagged and excluded from zero-demand imputation.
    - Zero-stock censored days (stockout_flag=True) have `units_imputed` replaced by trailing
      rolling mean of uncensored open-day sales (strictly backward-looking, no future leakage).
    """
    sales = sales_df.copy()
    sales["date"] = pd.to_datetime(sales["date"])
    if as_of_date is not None:
        cutoff = pd.to_datetime(as_of_date)
        sales = sales[sales["date"] <= cutoff].copy()
    else:
        cutoff = sales["date"].max()

    # Determine closed days per pharmacy from observed rows where open_flag == 0
    closed_days = sales[sales["open_flag"] == 0][["pharmacy_id", "date"]].drop_duplicates()
    closed_days["is_closed"] = 1

    # Active date span per (pharmacy_id, medicine_id) so cold-start & mid-history pairs stay true
    spans = sales.groupby(["pharmacy_id", "medicine_id"], as_index=False)["date"].min().rename(
        columns={"date": "start_date"}
    )

    grid_parts = []
    for _, row in spans.iterrows():
        ds = pd.date_range(row["start_date"], cutoff, freq="D")
        grid_parts.append(
            pd.DataFrame({
                "pharmacy_id": row["pharmacy_id"],
                "medicine_id": row["medicine_id"],
                "date": ds,
            })
        )
    panel = pd.concat(grid_parts, ignore_index=True)

    panel = panel.merge(
        sales[["pharmacy_id", "medicine_id", "date", "units", "open_flag", "stockout_flag"]],
        on=["pharmacy_id", "medicine_id", "date"],
        how="left",
    )
    panel = panel.merge(closed_days, on=["pharmacy_id", "date"], how="left")
    panel["is_closed"] = panel["is_closed"].fillna(0).astype(int)

    # Open-day fill: missing rows are open days with 0 units sold unless pharmacy was closed
    panel["open_flag"] = np.where(panel["is_closed"] == 1, 0, 1).astype(int)
    panel["stockout_flag"] = panel["stockout_flag"].fillna(0).astype(int)
    panel["units"] = panel["units"].fillna(0.0).astype(float)
    panel = panel.drop(columns=["is_closed"])

    panel = panel.sort_values(["pharmacy_id", "medicine_id", "date"]).reset_index(drop=True)

    # Strictly causal stockout censoring imputation using trailing 28-day uncensored open-day mean
    uncensored_units = np.where(
        (panel["open_flag"] == 1) & (panel["stockout_flag"] == 0),
        panel["units"],
        np.nan,
    )
    panel["_uncensored"] = uncensored_units
    trailing_mean = (
        panel.groupby(["pharmacy_id", "medicine_id"])["_uncensored"]
        .transform(lambda s: s.shift(1).rolling(window=28, min_periods=1).mean())
        .fillna(panel["units"])
    )
    panel["units_imputed"] = np.where(
        (panel["open_flag"] == 1) & (panel["stockout_flag"] == 1),
        np.maximum(panel["units"], trailing_mean),
        panel["units"],
    )
    panel = panel.drop(columns=["_uncensored"])

    # Calendar / seasonal features
    panel["weekday"] = panel["date"].dt.weekday.astype(int)
    panel["month"] = panel["date"].dt.month.astype(int)
    panel["is_monsoon"] = panel["month"].isin(MONSOON_MONTHS).astype(int)
    panel["is_winter"] = panel["month"].isin(WINTER_MONTHS).astype(int)

    # Join static pharmacy & drug attributes
    ph_cols = pharmacies_df[["id", "area_cell", "store_size"]].rename(columns={"id": "pharmacy_id"})
    dr_cols = drugs_df[["id", "category", "seasonality_type", "criticality"]].rename(columns={"id": "medicine_id"})
    panel = panel.merge(ph_cols, on="pharmacy_id", how="left")
    panel = panel.merge(dr_cols, on="medicine_id", how="left")

    return panel


def attach_xgb_features(
    panel: pd.DataFrame,
    area_weekly: pd.DataFrame,
) -> pd.DataFrame:
    """Attach strictly causal lags, rolling stats, area signals, and encoded categoricals."""
    df = panel.sort_values(["pharmacy_id", "medicine_id", "date"]).copy()
    g = df.groupby(["pharmacy_id", "medicine_id"])["units_imputed"]

    # Causal lag sums (ending on day t, so no leakage for forward targets t+1..t+H)
    df["lag_sum_7d"] = g.transform(lambda s: s.rolling(7, min_periods=1).sum())
    df["lag_sum_14d"] = g.transform(lambda s: s.rolling(14, min_periods=1).sum())
    df["lag_sum_28d"] = g.transform(lambda s: s.rolling(28, min_periods=1).sum())

    # Shifted point lags
    df["lag_7d"] = g.shift(7).fillna(0.0)
    df["lag_14d"] = g.shift(14).fillna(0.0)
    df["lag_28d"] = g.shift(28).fillna(0.0)

    # Rolling means & stds (causal ending at t)
    df["roll_mean_7d"] = g.transform(lambda s: s.rolling(7, min_periods=1).mean())
    df["roll_std_7d"] = g.transform(lambda s: s.rolling(7, min_periods=2).std()).fillna(0.0)
    df["roll_mean_28d"] = g.transform(lambda s: s.rolling(28, min_periods=1).mean())
    df["roll_std_28d"] = g.transform(lambda s: s.rolling(28, min_periods=2).std()).fillna(0.0)
    df["roll_mean_56d"] = g.transform(lambda s: s.rolling(56, min_periods=1).mean())
    df["roll_std_56d"] = g.transform(lambda s: s.rolling(56, min_periods=2).std()).fillna(0.0)

    # Momentum ratio
    df["trend_7_vs_28"] = df["roll_mean_7d"] / np.maximum(df["roll_mean_28d"], 0.25)

    # Join lagged weekly area signals (previous completed week to guarantee zero leakage)
    aw = area_weekly.copy()
    aw["week_start"] = pd.to_datetime(aw["week_start"])
    df["prev_week_start"] = (
        df["date"] - pd.to_timedelta(df["date"].dt.weekday, unit="D") - pd.Timedelta(days=7)
    )
    aw_slim = aw[["week_start", "area_cell", "medicine_id", "erx_items", "unmet_searches"]].rename(
        columns={
            "week_start": "prev_week_start",
            "erx_items": "area_erx_count",
            "unmet_searches": "area_unmet_searches",
        }
    )
    df = df.merge(aw_slim, on=["prev_week_start", "area_cell", "medicine_id"], how="left")
    df["area_erx_count"] = df["area_erx_count"].fillna(0.0)
    df["area_unmet_searches"] = df["area_unmet_searches"].fillna(0.0)
    df = df.drop(columns=["prev_week_start"])

    # Static encodings
    size_map = {"small": 0, "medium": 1, "large": 2}
    df["pharmacy_size_code"] = df["store_size"].map(size_map).fillna(1).astype(int)
    df["is_chronic"] = (df["seasonality_type"] == "chronic_flat").astype(int)
    df["is_critical"] = df["criticality"].astype(int)

    # Stable deterministic category code
    categories = sorted(df["category"].dropna().unique().tolist())
    cat_map = {c: i for i, c in enumerate(categories)}
    df["category_code"] = df["category"].map(cat_map).fillna(-1).astype(int)

    return df


FEATURE_COLUMNS = [
    "lag_sum_7d",
    "lag_sum_14d",
    "lag_sum_28d",
    "lag_7d",
    "lag_14d",
    "lag_28d",
    "roll_mean_7d",
    "roll_std_7d",
    "roll_mean_28d",
    "roll_std_28d",
    "roll_mean_56d",
    "roll_std_56d",
    "trend_7_vs_28",
    "weekday",
    "month",
    "is_monsoon",
    "is_winter",
    "category_code",
    "area_erx_count",
    "area_unmet_searches",
    "pharmacy_size_code",
    "is_chronic",
    "is_critical",
]


def add_forward_targets(df: pd.DataFrame, horizons: tuple[int, ...] = (7, 30)) -> pd.DataFrame:
    """Compute strictly forward sums y_7d = sum(t+1..t+7) and y_30d = sum(t+1..t+30) for training."""
    out = df.sort_values(["pharmacy_id", "medicine_id", "date"]).copy()
    g = out.groupby(["pharmacy_id", "medicine_id"])["units_imputed"]
    for h in horizons:
        # Reverse rolling sum shifted by 1 forward
        out[f"target_{h}d"] = g.transform(
            lambda s, hh=h: s.iloc[::-1].rolling(hh, min_periods=hh).sum().iloc[::-1].shift(-1)
        )
    return out
