"""Synthetic 18-month data generator for Pharmora (seed=42).

Generates:
- data/pharmacies.csv
- data/suppliers.csv
- data/generated/sales_daily.csv
- data/generated/stock_batch.csv
- data/generated/pending_orders.csv
- data/generated/search_events.csv
- data/generated/erx_events.csv
- data/generated/medicine_alias_seed.csv
- data/generated/demo_manifest.json
- data/sample_exports/billing_a_export.csv
- data/sample_exports/billing_b_export.csv
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# Allow running directly as a script
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.config import (
    AS_OF_DATE,
    DATA_DIR,
    DEMO_MANIFEST_PATH,
    GENERATED_DIR,
    HISTORY_DAYS,
    MASTER_DRUGS_PATH,
    MONSOON_MONTHS,
    PHARMACIES_PATH,
    RANDOM_SEED,
    SAMPLE_EXPORTS_DIR,
    SUPPLIERS_PATH,
    WINTER_MONTHS,
)


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = np.radians(lat2 - lat1)
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return float(2 * r * np.arcsin(np.sqrt(a)))


def generate_pharmacies() -> pd.DataFrame:
    """8 pharmacies clustered inside ~5 km radius around Kalyan West."""
    rows = [
        ("PH001", "Shree Sai Medical & General", "CELL_A", 19.2403, 73.1305, "large", "connector", "BillingA", "08:00", "23:00", True, "2026-12-18T13:30:00"),
        ("PH002", "Apollo Care Kalyan West", "CELL_A", 19.2485, 73.1362, "large", "connector", "BillingB", "07:30", "23:30", True, "2026-12-18T13:45:00"),
        ("PH003", "MedPlus Khadakpada", "CELL_B", 19.2542, 73.1418, "medium", "connector", "BillingA", "08:30", "22:30", True, "2026-12-18T12:15:00"),
        ("PH004", "Mahalaxmi Chemist", "CELL_B", 19.2335, 73.1241, "medium", "manual", "BillingB", "09:00", "22:00", True, "2026-12-18T09:00:00"),
        ("PH005", "Noble Pharmacy Shivaji Chowk", "CELL_A", 19.2391, 73.1292, "medium", "connector", "BillingA", "08:00", "23:00", True, "2026-12-18T13:10:00"),
        ("PH006", "Arogya Kendra Medicals", "CELL_C", 19.2610, 73.1480, "small", "manual", "BillingB", "09:30", "21:30", True, "2026-12-17T20:00:00"),
        ("PH007", "Janseva Generic Pharmacy", "CELL_C", 19.2290, 73.1195, "small", "connector", "BillingA", "08:30", "22:00", True, "2026-12-18T11:40:00"),
        ("PH008", "LifeCare 24x7 Pharmacy", "CELL_B", 19.2460, 73.1220, "large", "connector", "BillingB", "00:00", "23:59", True, "2026-12-18T14:00:00"),
    ]
    df = pd.DataFrame(
        rows,
        columns=[
            "id", "name", "area_cell", "lat", "lng", "store_size",
            "sync_mode", "billing_software", "open_time", "close_time",
            "consent", "last_sync_at",
        ],
    )
    return df


def generate_suppliers(pharmacies: pd.DataFrame, drugs: pd.DataFrame) -> pd.DataFrame:
    """Default supplier per pharmacy plus nullable medicine_id overrides."""
    rows = []
    default_configs = {
        "PH001": ("Metro Pharma Distributors", 4, 20, 7),
        "PH002": ("Kalyan Medico Agency", 3, 25, 7),
        "PH003": ("Thane Healthcare Supply", 5, 15, 7),
        "PH004": ("Om Sai Wholesalers", 4, 15, 7),
        "PH005": ("Metro Pharma Distributors", 3, 20, 7),
        "PH006": ("Bhiwandi Pharma Hub", 6, 10, 7),
        "PH007": ("Sahyadri Generic Dist.", 5, 15, 7),
        "PH008": ("Apollo Central Depot", 2, 30, 7),
    }
    for i, ph in pharmacies.iterrows():
        name, lt, moq, rev = default_configs[ph["id"]]
        rows.append({
            "id": f"SUP{i+1:03d}",
            "pharmacy_id": ph["id"],
            "medicine_id": None,
            "supplier_name": name,
            "lead_time_days": lt,
            "moq": moq,
            "review_period_days": rev,
        })

    # Medicine-specific overrides (cold-chain insulin & fast-moving antibiotics)
    overrides = [
        ("SUP101", "PH001", "MED062", "ColdChain BioCare", 5, 5, 7),
        ("SUP102", "PH001", "MED013", "DirectRx Antibiotics", 5, 20, 7),
        ("SUP103", "PH002", "MED064", "ColdChain BioCare", 4, 4, 7),
        ("SUP104", "PH003", "MED069", "ThyroCare Wholesale", 4, 10, 7),
        ("SUP105", "PH005", "MED001", "FastMove Pharma", 2, 30, 7),
        ("SUP106", "PH008", "MED062", "ColdChain BioCare", 3, 5, 7),
    ]
    for sid, pid, mid, sname, lt, moq, rev in overrides:
        rows.append({
            "id": sid,
            "pharmacy_id": pid,
            "medicine_id": mid,
            "supplier_name": sname,
            "lead_time_days": lt,
            "moq": moq,
            "review_period_days": rev,
        })
    return pd.DataFrame(rows)


def _base_rate(row: pd.Series, store_size: str, rng: np.random.Generator) -> float:
    size_mult = {"small": 0.55, "medium": 1.0, "large": 1.65}[store_size]
    stype = row["seasonality_type"]
    if stype == "monsoon_peak":
        base = rng.uniform(5.0, 14.0)
    elif stype == "winter_peak":
        base = rng.uniform(4.0, 11.0)
    elif stype == "chronic_flat":
        if row["restricted_substitution"]:
            base = rng.uniform(2.0, 6.0)
        else:
            base = rng.uniform(4.5, 11.5)
    else:  # intermittent slow-mover (>60% zero-sales days)
        base = rng.uniform(0.18, 0.36)
    return float(base * size_mult)


def _sample_negbin(mu: float, dispersion: float, rng: np.random.Generator) -> int:
    if mu <= 1e-6:
        return 0
    # Parameterize NB by mean mu and size r=dispersion
    r = dispersion
    p = r / (r + mu)
    return int(rng.negative_binomial(r, p))


def generate_sales_and_inventory(
    pharmacies: pd.DataFrame,
    drugs: pd.DataFrame,
    suppliers: pd.DataFrame,
    rng: np.random.Generator,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Simulate 540 days of sales with censoring, closed days, batches, and planted demo scenarios."""
    start_date = AS_OF_DATE - timedelta(days=HISTORY_DAYS - 1)
    dates = [start_date + timedelta(days=i) for i in range(HISTORY_DAYS)]

    # Cold-start (<28 days) and mid-history (28-90 days) pairs for M1 tier verification
    cold_start_pair = ("PH007", "MED046")  # 18 days of history
    mid_history_pair = ("PH006", "MED053")  # 62 days of history

    # Planted surge pair
    surge_pair = ("PH001", "MED010")  # Electral ORS 10-day surge ending AS_OF_DATE

    # Planted 3 shortages (triggering High shortage risk before lead time)
    planted_shortages = [
        ("PH001", "MED013"),  # Augmentin 625 Duo (critical, also surplus-to-shortage target!)
        ("PH001", "MED062"),  # Human Mixtard 30/70 (critical, restricted insulin)
        ("PH005", "MED001"),  # Dolo 650 (high-volume fever medicine)
    ]

    # Planted 4 near-expiry batches across all 3 M3 action buckets
    planted_expiry = [
        {"pharmacy_id": "PH002", "medicine_id": "MED013", "batch_no": "EXP-SURP-01", "qty": 950, "days_left": 28, "bucket": "15_to_45_days"},
        {"pharmacy_id": "PH003", "medicine_id": "MED026", "batch_no": "EXP-URG-02", "qty": 320, "days_left": 11, "bucket": "lt_15_days"},
        {"pharmacy_id": "PH004", "medicine_id": "MED054", "batch_no": "EXP-PUSH-03", "qty": 900, "days_left": 62, "bucket": "45_to_90_days"},
        {"pharmacy_id": "PH008", "medicine_id": "MED030", "batch_no": "EXP-PUSH-04", "qty": 2200, "days_left": 78, "bucket": "45_to_90_days"},
    ]

    # Supplier lead time lookup
    default_lt = suppliers[suppliers["medicine_id"].isna()].set_index("pharmacy_id")["lead_time_days"].to_dict()
    override_lt = (
        suppliers[suppliers["medicine_id"].notna()]
        .set_index(["pharmacy_id", "medicine_id"])["lead_time_days"]
        .to_dict()
    )

    sales_rows = []
    batch_rows = []
    po_rows = []
    po_counter = 1

    # Weekday multipliers (Mon=0..Sun=6)
    weekday_mult = {0: 1.08, 1: 1.02, 2: 0.98, 3: 1.00, 4: 1.06, 5: 1.12, 6: 0.74}

    for _, ph in pharmacies.iterrows():
        pid = ph["id"]
        # Occasional closed days (24x7 PH008 never closes)
        closed_indices = set()
        if pid != "PH008":
            n_closed = int(rng.integers(4, 11))
            closed_indices = set(rng.choice(range(0, HISTORY_DAYS - 10), size=n_closed, replace=False).tolist())

        for _, dr in drugs.iterrows():
            mid = dr["id"]
            base = _base_rate(dr, ph["store_size"], rng)
            lt = override_lt.get((pid, mid), default_lt[pid])
            stype = dr["seasonality_type"]
            shelf_life = int(dr["default_shelf_life_days"])

            # History start offset for cold-start / mid-history
            pair = (pid, mid)
            if pair == cold_start_pair:
                hist_start_idx = HISTORY_DAYS - 18
                base = max(base, 4.0)
            elif pair == mid_history_pair:
                hist_start_idx = HISTORY_DAYS - 62
                base = max(base, 4.5)
            else:
                hist_start_idx = 0

            # Force healthy non-zero base on planted demo items
            if pair in planted_shortages or pair == surge_pair:
                base = max(base, 12.0)
            if any(e["pharmacy_id"] == pid and e["medicine_id"] == mid for e in planted_expiry):
                base = max(base, 1.5)

            stock = int(max(10, round(base * (lt + 10))))
            in_transit_arrivals: dict[int, int] = {}

            for i in range(hist_start_idx, HISTORY_DAYS):
                d = dates[i]
                open_flag = i not in closed_indices

                # Receive pending stock
                if i in in_transit_arrivals:
                    stock += in_transit_arrivals.pop(i)

                # Seasonal factor
                m = d.month
                seas = 1.0
                if stype == "monsoon_peak":
                    seas = 1.75 if m in MONSOON_MONTHS else (0.90 if m in WINTER_MONTHS else 1.0)
                elif stype == "winter_peak":
                    seas = 1.65 if m in WINTER_MONTHS else (0.85 if m in MONSOON_MONTHS else 1.0)

                # Mild random outlier spikes (2% chance)
                spike = float(rng.uniform(1.5, 2.3)) if rng.random() < 0.02 else 1.0

                # Planted demand surge (last 10 days for PH001/MED010)
                if pair == surge_pair and i >= HISTORY_DAYS - 10:
                    spike = 2.6

                # Planted spike in same area cell for Electral ORS
                if mid == "MED010" and ph["area_cell"] == "CELL_A" and i >= HISTORY_DAYS - 7:
                    spike = max(spike, 1.9)

                wmult = weekday_mult[d.weekday()]
                mu = base * wmult * seas * spike
                dispersion = 2.5 if stype != "intermittent" else 0.7

                if not open_flag:
                    demand = 0
                    units_sold = 0
                    stockout_flag = False
                else:
                    demand = _sample_negbin(mu, dispersion, rng)
                    if stock <= 0:
                        units_sold = 0
                        stockout_flag = True
                    elif demand >= stock:
                        units_sold = stock
                        stock = 0
                        stockout_flag = True
                    else:
                        units_sold = demand
                        stock -= demand
                        stockout_flag = False

                # Store sparse rows for intermittent zero days? Keep full open-day zeros minimal
                # to exercise open-day zero handling in features.py (drop ~25% of open-day zeros randomly)
                skip_zero = (units_sold == 0 and open_flag and not stockout_flag and rng.random() < 0.25)
                if not skip_zero:
                    sales_rows.append((pid, mid, d.isoformat(), units_sold, int(open_flag), int(stockout_flag)))

                # Naive reorder simulation (creates realistic periodic stockouts)
                reorder_thresh = base * (lt + 3.0)
                if stock + sum(in_transit_arrivals.values()) <= reorder_thresh and rng.random() < 0.78:
                    order_qty = int(max(10, round(base * rng.uniform(12.0, 22.0))))
                    arrive_idx = i + lt + int(rng.integers(0, 2))
                    if arrive_idx < HISTORY_DAYS:
                        in_transit_arrivals[arrive_idx] = in_transit_arrivals.get(arrive_idx, 0) + order_qty
                    else:
                        po_rows.append({
                            "id": f"PO{po_counter:05d}",
                            "pharmacy_id": pid,
                            "medicine_id": mid,
                            "qty": order_qty,
                            "expected_date": (start_date + timedelta(days=arrive_idx)).isoformat(),
                            "status": "in_transit",
                        })
                        po_counter += 1

            # Finalize current batches as of AS_OF_DATE
            final_stock = max(0, stock)

            # Override final stock for planted scenarios
            if pair in planted_shortages:
                # Ensure stock is low enough to trigger High shortage within lead time
                final_stock = max(4, int(round(base * 1.4)))
                # Remove pending POs for planted shortages so alert is definitely High
                po_rows = [p for p in po_rows if not (p["pharmacy_id"] == pid and p["medicine_id"] == mid)]
            elif pair == ("PH002", "MED014"):
                # Guarantee exact same-salt substitute in stock nearby for demo Rx
                final_stock = max(final_stock, 180)
            elif pair == ("PH005", "MED015"):
                final_stock = max(final_stock, 120)
            elif pair == ("PH002", "MED069"):
                # Restricted drug in stock at nearby pharmacy, still must return 0 substitutes
                final_stock = max(final_stock, 90)
            elif pair == ("PH001", "MED069"):
                final_stock = 0

            # Check if this pair has a planted expiry batch
            pe = next((e for e in planted_expiry if e["pharmacy_id"] == pid and e["medicine_id"] == mid), None)
            if pe:
                exp_date = AS_OF_DATE + timedelta(days=pe["days_left"])
                batch_rows.append({
                    "pharmacy_id": pid,
                    "medicine_id": mid,
                    "batch_no": pe["batch_no"],
                    "qty": pe["qty"],
                    "expiry_date": exp_date.isoformat(),
                    "as_of": AS_OF_DATE.isoformat(),
                })
                # Keep a small secondary healthy batch for realism
                batch_rows.append({
                    "pharmacy_id": pid,
                    "medicine_id": mid,
                    "batch_no": f"B-{pid}-{mid}-OK",
                    "qty": max(15, int(final_stock * 0.4)),
                    "expiry_date": (AS_OF_DATE + timedelta(days=int(rng.integers(240, 480)))).isoformat(),
                    "as_of": AS_OF_DATE.isoformat(),
                })
            elif final_stock > 0:
                n_batches = 2 if final_stock >= 40 and rng.random() < 0.6 else 1
                if n_batches == 1:
                    days_exp = int(rng.integers(180, min(720, shelf_life)))
                    batch_rows.append({
                        "pharmacy_id": pid,
                        "medicine_id": mid,
                        "batch_no": f"B-{pid}-{mid}-1",
                        "qty": final_stock,
                        "expiry_date": (AS_OF_DATE + timedelta(days=days_exp)).isoformat(),
                        "as_of": AS_OF_DATE.isoformat(),
                    })
                else:
                    q1 = int(final_stock * rng.uniform(0.3, 0.5))
                    q2 = final_stock - q1
                    high_cap = min(730, shelf_life)
                    d1 = int(rng.integers(140, max(141, min(320, high_cap - 40))))
                    low_d2 = min(max(d1 + 30, 200), high_cap - 1)
                    d2 = int(rng.integers(low_d2, high_cap + 1))
                    batch_rows.append({
                        "pharmacy_id": pid,
                        "medicine_id": mid,
                        "batch_no": f"B-{pid}-{mid}-1",
                        "qty": q1,
                        "expiry_date": (AS_OF_DATE + timedelta(days=d1)).isoformat(),
                        "as_of": AS_OF_DATE.isoformat(),
                    })
                    batch_rows.append({
                        "pharmacy_id": pid,
                        "medicine_id": mid,
                        "batch_no": f"B-{pid}-{mid}-2",
                        "qty": q2,
                        "expiry_date": (AS_OF_DATE + timedelta(days=d2)).isoformat(),
                        "as_of": AS_OF_DATE.isoformat(),
                    })

    sales_df = pd.DataFrame(
        sales_rows,
        columns=["pharmacy_id", "medicine_id", "date", "units", "open_flag", "stockout_flag"],
    )
    batch_df = pd.DataFrame(batch_rows)
    po_df = pd.DataFrame(po_rows) if po_rows else pd.DataFrame(
        columns=["id", "pharmacy_id", "medicine_id", "qty", "expected_date", "status"]
    )

    # Calculate distance between PH002 and PH001 for manifest
    p1 = pharmacies[pharmacies["id"] == "PH001"].iloc[0]
    p2 = pharmacies[pharmacies["id"] == "PH002"].iloc[0]
    dist_12 = round(_haversine_km(p1["lat"], p1["lng"], p2["lat"], p2["lng"]), 2)

    demo_manifest = {
        "as_of_date": AS_OF_DATE.isoformat(),
        "seed": RANDOM_SEED,
        "cold_start_pair": {"pharmacy_id": cold_start_pair[0], "medicine_id": cold_start_pair[1], "history_days": 18},
        "mid_history_pair": {"pharmacy_id": mid_history_pair[0], "medicine_id": mid_history_pair[1], "history_days": 62},
        "planted_shortages": [
            {"pharmacy_id": pid, "medicine_id": mid, "expected_severity": "High"}
            for pid, mid in planted_shortages
        ],
        "planted_expiry_batches": planted_expiry,
        "planted_demand_surge": {
            "pharmacy_id": surge_pair[0],
            "medicine_id": surge_pair[1],
            "area_cell": "CELL_A",
            "brand_name": "Electral ORS",
            "surge_days": 10,
            "multiplier": 2.6,
        },
        "surplus_to_shortage_pair": {
            "listing_pharmacy_id": "PH002",
            "target_pharmacy_id": "PH001",
            "medicine_id": "MED013",
            "batch_no": "EXP-SURP-01",
            "listed_qty": 350,
            "distance_km": dist_12,
        },
        "demo_prescription": {
            "source_pharmacy_id": "PH001",
            "items": [
                {
                    "medicine_id": "MED013",
                    "brand_name": "Augmentin 625 Duo",
                    "expected_behavior": "returns_same_salt_substitutes",
                    "expected_substitutes": ["MED014", "MED015"],
                },
                {
                    "medicine_id": "MED069",
                    "brand_name": "Thyronorm 50",
                    "expected_behavior": "restricted_zero_substitutes",
                    "expected_substitutes": [],
                },
            ],
        },
    }
    return sales_df, batch_df, po_df, demo_manifest


def generate_anonymous_signals(
    pharmacies: pd.DataFrame,
    drugs: pd.DataFrame,
    rng: np.random.Generator,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate anonymous search_events and weekly erx_events per area_cell (no PII)."""
    area_cells = sorted(pharmacies["area_cell"].unique().tolist())
    start_date = AS_OF_DATE - timedelta(days=HISTORY_DAYS - 1)
    n_weeks = HISTORY_DAYS // 7

    erx_rows = []
    for w in range(n_weeks):
        week_start = start_date + timedelta(days=w * 7)
        m = week_start.month
        for cell in area_cells:
            for _, dr in drugs.iterrows():
                mid = dr["id"]
                stype = dr["seasonality_type"]
                if stype == "monsoon_peak":
                    base = 18 if m in MONSOON_MONTHS else 9
                elif stype == "winter_peak":
                    base = 16 if m in WINTER_MONTHS else 8
                elif stype == "chronic_flat":
                    base = 12
                else:
                    base = 2
                # Planted surge in CELL_A for MED010 in last 2 weeks
                if cell == "CELL_A" and mid == "MED010" and w >= n_weeks - 2:
                    base = int(base * 2.8)
                cnt = int(rng.poisson(base))
                if cnt > 0:
                    erx_rows.append((week_start.isoformat(), cell, mid, cnt))

    erx_df = pd.DataFrame(erx_rows, columns=["week_start", "area_cell", "medicine_id", "erx_items"])

    # Anonymous search events (last 60 days — heavy enough for area signals & patient fulfillment sim)
    search_rows = []
    med_ids = drugs["id"].tolist()
    med_weights = np.where(drugs["seasonality_type"] == "intermittent", 0.3, 1.5)
    med_weights = med_weights / med_weights.sum()

    search_start = AS_OF_DATE - timedelta(days=59)
    for i in range(60):
        d = search_start + timedelta(days=i)
        n_events = int(rng.integers(55, 85))
        for j in range(n_events):
            cell = area_cells[int(rng.integers(0, len(area_cells)))]
            mid = str(rng.choice(med_ids, p=med_weights))
            source = "e-rx" if rng.random() < 0.35 else "typed"
            found = bool(rng.random() > 0.16)
            ts = datetime(d.year, d.month, d.day, int(rng.integers(8, 22)), int(rng.integers(0, 60))).isoformat()
            search_rows.append((f"ANON-{i:02d}-{j:03d}", mid, cell, source, found, ts))

    # Add planted unmet searches for MED010 & MED013 in CELL_A
    for k in range(14):
        ts = datetime(2026, 12, 16, 10 + (k % 10), (k * 4) % 60).isoformat()
        search_rows.append((f"ANON-SRG-{k:02d}", "MED010", "CELL_A", "typed", False, ts))
    for k in range(8):
        ts = datetime(2026, 12, 17, 9 + (k % 10), (k * 5) % 60).isoformat()
        search_rows.append((f"ANON-SHRT-{k:02d}", "MED013", "CELL_A", "e-rx", False, ts))

    search_df = pd.DataFrame(
        search_rows,
        columns=["anon_id", "medicine_id", "area_cell", "source", "found", "ts"],
    )
    return search_df, erx_df


def generate_alias_seed(drugs: pd.DataFrame) -> pd.DataFrame:
    """Seed alias table for common Indian pharmacy abbreviations."""
    aliases = [
        ("MED001", "DOLO-650 TAB"),
        ("MED001", "DOLO 650MG STRIP"),
        ("MED003", "CROCIN ADV 500"),
        ("MED006", "COMBIFLAM TAB 20S"),
        ("MED010", "ELECTRAL POWDER SACHET"),
        ("MED013", "AUGMENTIN 625 DUO TAB"),
        ("MED013", "AUGMENTIN 500/125"),
        ("MED014", "MOXIKIND CV 625"),
        ("MED016", "AZITHRAL 500MG TAB"),
        ("MED026", "MONTAIR LC TAB"),
        ("MED028", "CETZINE 10MG TAB"),
        ("MED030", "ALLEGRA 120MG"),
        ("MED039", "ASTHALIN INH 100MCG"),
        ("MED042", "GLYCOMET 500 TAB"),
        ("MED047", "TELMA 40MG TAB"),
        ("MED051", "ATORVA 10 TAB"),
        ("MED054", "PAN 40MG TAB"),
        ("MED056", "PAN D CAP"),
        ("MED058", "ECOSPRIN 75MG TAB"),
        ("MED062", "MIXTARD 30/70 INJ"),
        ("MED069", "THYRONORM 50MCG"),
        ("MED076", "VOLINI GEL 1%"),
    ]
    return pd.DataFrame(aliases, columns=["medicine_id", "alias_name"])


def generate_sample_exports() -> None:
    """Create two distinct messy billing CSV layouts for matcher & connector testing."""
    SAMPLE_EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # Layout A: Marg-style uppercase abbreviated layout (DD-MM-YY)
    billing_a = [
        ("DOLO 650 TAB 15'S", "DL2601", 84, "12-10-27", 14, "18-12-26"),
        ("AUGMENTIN 625 DUO TAB 10S", "AG2608", 18, "25-08-27", 9, "18-12-26"),
        ("PAN 40MG STRIP 15'S", "PN2611", 55, "19-06-27", 7, "18-12-26"),
        ("COMBIFLAM 20S TAB", "CB2602", 42, "10-09-27", 6, "18-12-26"),
        ("AZITHRAL 500 TAB 5S", "AZ2604", 30, "05-11-27", 5, "18-12-26"),
        ("MONTAIR LC 10'S TAB", "ML2609", 40, "14-07-27", 4, "18-12-26"),
        ("ELECTRAL ORS SACHET 21.8G", "EL2612", 110, "30-05-27", 22, "18-12-26"),
        ("GLYCOMET 500MG TAB 20S", "GM2605", 65, "21-12-27", 8, "18-12-26"),
        ("TELMA 40 TAB 15'S", "TL2603", 50, "15-10-27", 6, "18-12-26"),
        ("CETZINE 10MG TAB", "CZ2607", 90, "20-08-27", 10, "18-12-26"),
        ("CALPOL 500MG TAB 15S", "CP2604", 70, "18-09-27", 9, "18-12-26"),
        ("ECOSPRIN 75 TAB 14'S", "EC2601", 120, "01-12-27", 15, "18-12-26"),
        ("ALLEGRA 120MG TAB 10S", "AL2610", 35, "22-07-27", 5, "18-12-26"),
        ("ATORVA 10MG STRIP", "AT2606", 44, "11-11-27", 4, "18-12-26"),
        ("THYRONORM 50MCG 100S TAB", "TH2608", 22, "30-09-27", 2, "18-12-26"),
        ("ASTHALIN INHALER 100MCG", "AS2603", 16, "12-06-27", 3, "18-12-26"),
        ("TAXIM-O 200 TAB 10S", "TX2609", 28, "04-10-27", 4, "18-12-26"),
        ("CROCIN ADV 500MG TAB", "CR2602", 60, "09-10-27", 8, "18-12-26"),
        ("AMLOKIND 5MG TAB 10S", "AK2605", 72, "17-12-27", 6, "18-12-26"),
        ("VOLINI GEL 1% 30G", "VL2604", 25, "28-08-27", 2, "18-12-26"),
        # Ambiguous / typo cases (aimed at 75-90 review queue)
        ("Dolo 65 tab", "DL2699", 10, "01-09-27", 1, "18-12-26"),
        ("Augmentn 625", "AG2699", 5, "01-09-27", 1, "18-12-26"),
        ("Pan D caps", "PD2699", 12, "01-09-27", 2, "18-12-26"),
        # Junk / unmatched strings (must score <75 reject)
        ("MISC SURGICAL ITEM XYZ", "XX0001", 3, "01-01-28", 1, "18-12-26"),
        ("BABY DIAPER LARGE PACK", "XX0002", 14, "01-01-28", 2, "18-12-26"),
    ]
    pd.DataFrame(
        billing_a,
        columns=["ITEM_DESC", "BATCH_NO", "BAL_QTY", "EXP_DT", "SALE_QTY", "BILL_DT"],
    ).to_csv(SAMPLE_EXPORTS_DIR / "billing_a_export.csv", index=False)

    # Layout B: Mixed-case modern CSV layout (YYYY/MM/DD)
    billing_b = [
        ("Calpol 650 mg Tablet (15s)", "C650-26A", 64, "2027/11/10", 11, "2026/12/18"),
        ("Moxikind-CV 625 Tablet", "MCV-26B", 180, "2027/09/15", 8, "2026/12/18"),
        ("Pantocid 40mg strip 15s", "PT40-26", 45, "2027/10/01", 6, "2026/12/18"),
        ("Pan-D Capsule 15's", "PD-26C", 52, "2027/08/20", 9, "2026/12/18"),
        ("Azee 500 tablet", "AZ5-26", 34, "2027/12/05", 4, "2026/12/18"),
        ("Montek LC Tablet 10s", "MKLC-26", 38, "2027/07/30", 5, "2026/12/18"),
        ("Okacet 10mg tablet", "OK10-26", 75, "2027/11/18", 7, "2026/12/18"),
        ("Fexova 120 mg Tab", "FX120-26", 29, "2027/06/28", 3, "2026/12/18"),
        ("Glucophage 500mg Tablet", "GL500-26", 42, "2027/10/22", 6, "2026/12/18"),
        ("Amaryl M 1 Tablet 15s", "AM1-26", 31, "2027/09/05", 4, "2026/12/18"),
        ("Telsartan 40 Tablet", "TS40-26", 46, "2027/12/12", 5, "2026/12/18"),
        ("Amlopres 5mg strip", "AP5-26", 62, "2027/11/02", 7, "2026/12/18"),
        ("Lipitor 10mg Tablet", "LP10-26", 28, "2027/08/14", 3, "2026/12/18"),
        ("Loprin 75mg Tablet 14s", "LR75-26", 95, "2027/10/29", 10, "2026/12/18"),
        ("Shelcal 500mg Tablet", "SH500-26", 55, "2027/09/19", 6, "2026/12/18"),
        ("Becosules Capsule 20s", "BC20-26", 88, "2027/07/12", 9, "2026/12/18"),
        ("Levera 500mg Tablet", "LV500-26", 24, "2027/10/08", 3, "2026/12/18"),
        ("Otrivin Oxy Fast Drops", "OTR-26", 20, "2027/06/15", 2, "2026/12/18"),
        ("Benadryl DR Syrup", "BDR-26", 32, "2027/05/25", 4, "2026/12/18"),
        ("Zifi 200mg Tablet 10s", "ZF200-26", 36, "2027/08/09", 5, "2026/12/18"),
        # Ambiguous / typo
        ("Telma 4 tab", "TL-X1", 12, "2027/09/01", 1, "2026/12/18"),
        ("Montek tab", "MK-X2", 8, "2027/09/01", 1, "2026/12/18"),
        # Unmatched junk
        ("Hand Sanitizer Generic Lemon", "ZZ-01", 20, "2028/01/01", 2, "2026/12/18"),
        ("Thermometer Digital Tip", "ZZ-02", 9, "2029/01/01", 1, "2026/12/18"),
    ]
    pd.DataFrame(
        billing_b,
        columns=["Product Name", "Batch", "CurrentStock", "Expiry", "UnitsSold", "Date"],
    ).to_csv(SAMPLE_EXPORTS_DIR / "billing_b_export.csv", index=False)


def main() -> None:
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLE_EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(RANDOM_SEED)
    drugs = pd.read_csv(MASTER_DRUGS_PATH)
    assert len(drugs) == 80, f"Expected 80 master drugs, got {len(drugs)}"
    assert drugs.duplicated(subset=["salt_set", "strength", "form", "brand_name"]).sum() == 0

    pharmacies = generate_pharmacies()
    suppliers = generate_suppliers(pharmacies, drugs)
    sales_df, batch_df, po_df, demo_manifest = generate_sales_and_inventory(pharmacies, drugs, suppliers, rng)
    search_df, erx_df = generate_anonymous_signals(pharmacies, drugs, rng)
    alias_df = generate_alias_seed(drugs)
    generate_sample_exports()

    pharmacies.to_csv(PHARMACIES_PATH, index=False)
    suppliers.to_csv(SUPPLIERS_PATH, index=False)
    sales_df.to_csv(GENERATED_DIR / "sales_daily.csv", index=False)
    batch_df.to_csv(GENERATED_DIR / "stock_batch.csv", index=False)
    po_df.to_csv(GENERATED_DIR / "pending_orders.csv", index=False)
    search_df.to_csv(GENERATED_DIR / "search_events.csv", index=False)
    erx_df.to_csv(GENERATED_DIR / "erx_events.csv", index=False)
    alias_df.to_csv(GENERATED_DIR / "medicine_alias_seed.csv", index=False)

    with open(DEMO_MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(demo_manifest, f, indent=2)

    print(f"[synth_generator] Master drugs: {len(drugs)}")
    print(f"[synth_generator] Pharmacies: {len(pharmacies)} | Suppliers: {len(suppliers)}")
    print(f"[synth_generator] sales_daily rows: {len(sales_df):,}")
    print(f"[synth_generator] stock_batch rows: {len(batch_df):,}")
    print(f"[synth_generator] pending_orders rows: {len(po_df):,}")
    print(f"[synth_generator] search_events rows: {len(search_df):,}")
    print(f"[synth_generator] erx_events rows: {len(erx_df):,}")
    print(f"[synth_generator] alias_seed rows: {len(alias_df):,}")
    print(f"[synth_generator] Demo manifest saved to {DEMO_MANIFEST_PATH}")


if __name__ == "__main__":
    main()
