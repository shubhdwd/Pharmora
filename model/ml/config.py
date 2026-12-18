"""Central configuration for Pharmora AI/ML modules, paths, thresholds, and parameters."""

from pathlib import Path
from datetime import date

# Root paths (cross-platform pathlib)
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
GENERATED_DIR = DATA_DIR / "generated"
SAMPLE_EXPORTS_DIR = DATA_DIR / "sample_exports"
MODELS_DIR = ROOT_DIR / "models" / "m1_xgb"
OUTPUTS_DIR = ROOT_DIR / "outputs"
REPORTS_DIR = ROOT_DIR / "reports"

MASTER_DRUGS_PATH = DATA_DIR / "master_drugs.csv"
PHARMACIES_PATH = DATA_DIR / "pharmacies.csv"
SUPPLIERS_PATH = DATA_DIR / "suppliers.csv"
DEMO_MANIFEST_PATH = GENERATED_DIR / "demo_manifest.json"

# Reproducibility & reference date
RANDOM_SEED = 42
AS_OF_DATE = date(2026, 12, 18)
HISTORY_DAYS = 540  # 18 months ending AS_OF_DATE

# Seasonality months (India)
MONSOON_MONTHS = (6, 7, 8, 9)
WINTER_MONTHS = (11, 12, 1, 2)

# Privacy threshold for anonymous area unmet-demand signals
MIN_SEARCHES_PRIVACY = 3

# Medicine matcher thresholds (0-100 scale)
MATCH_ACCEPT_THRESHOLD = 90.0
MATCH_REVIEW_THRESHOLD = 75.0
MATCH_TOP_K_CANDIDATES = 5

# M1: Demand forecasting parameters
COLD_START_DAYS = 28
MID_HISTORY_DAYS = 90
INTERMITTENT_ZERO_RATIO = 0.60
FORECAST_HORIZONS = (7, 30)
QUANTILES = (0.1, 0.5, 0.9)
FALLBACK_WAPE_MULTIPLIER = 1.30
MODEL_VERSION_PREFIX = "m1_xgb"

# M2: Shortage prediction parameters
CRITICAL_BUFFER_DAYS = 2
SHORTAGE_MEDIUM_EXTRA_DAYS = 2
SHORTAGE_ZERO_DEMAND_CAP_DAYS = 999.0
SHORTAGE_HIGH_PROB_THRESHOLD = 0.50
SHORTAGE_MEDIUM_PROB_THRESHOLD = 0.25

# M3: Expiry risk parameters
EXPIRY_MAX_DAYS = 90
EXPIRY_MIN_AT_RISK_UNITS = 5
EXPIRY_MIN_AT_RISK_FRACTION = 0.20
EXPIRY_URGENT_DAYS = 15
EXPIRY_SURPLUS_DAYS = 45

# M4: Reorder optimiser parameters
SERVICE_LEVEL_Z_STANDARD = 1.65  # 95%
SERVICE_LEVEL_Z_CRITICAL = 2.33  # 99%
SHELF_LIFE_CAP_FRACTION = 0.80

# M5: Substitute recommender parameters
SUBSTITUTE_DISCLAIMER = "confirm with pharmacist"
SUBSTITUTE_MAX_RADIUS_KM = 5.0

# Shared parity helpers (stock_estimator.py)
CONFIDENCE_TAU_CONNECTOR_HOURS = 48.0
CONFIDENCE_TAU_MANUAL_HOURS = 120.0
CONFIDENCE_NEG_FEEDBACK_MULTIPLIER = 0.40
CONFIDENCE_POS_FEEDBACK_FLOOR = 0.90
CONFIDENCE_BAND_HIGH = 0.75
CONFIDENCE_BAND_MEDIUM = 0.40

RANK_WEIGHT_COVERAGE = 0.50
RANK_WEIGHT_CONFIDENCE = 0.30
RANK_WEIGHT_DISTANCE = 0.20

SURPLUS_MAX_KM = 5.0
SURPLUS_URGENCY_HIGH = 3.0
SURPLUS_URGENCY_MEDIUM = 2.0

# Backtest configuration
BACKTEST_FOLDS = 10  # 8-12 weekly rolling-origin folds
BACKTEST_MAPE_FLOOR = 1.0  # floored denominator max(actual, 1.0)
SIMULATION_DAYS = 365  # 12-month policy simulation
