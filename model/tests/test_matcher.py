"""Unit tests for MedicineMatcher normalization, extraction, thresholds, and alias learning."""

import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.config import GENERATED_DIR, MASTER_DRUGS_PATH, SAMPLE_EXPORTS_DIR
from ml.matcher import MedicineMatcher, extract_form, extract_strength, normalize_name


def _load_matcher() -> MedicineMatcher:
    drugs = pd.read_csv(MASTER_DRUGS_PATH)
    alias_df = pd.read_csv(GENERATED_DIR / "medicine_alias_seed.csv")
    return MedicineMatcher(drugs, alias_df)


def test_extract_strength_and_form():
    assert extract_strength("DOLO 650MG TAB 15'S") == "650mg"
    assert extract_strength("Augmentin 500/125mg tab") == "500/125mg"
    assert extract_strength("Human Mixtard 40iu/ml inj") == "40iu/ml"
    assert extract_form("PAN 40MG TAB 15S") == "tablet"
    assert extract_form("Pan-D Capsule 15's") == "capsule"
    assert extract_form("Benadryl DR Syrup") == "syrup"
    assert extract_form("Asthalin Inhaler 100mcg") == "inhaler"


def test_normalize_strips_pack_noise():
    n = normalize_name("CALPOL 500MG TAB 15'S")
    assert "calpol" in n
    assert "500" in n
    assert "15" not in n
    assert "tab" not in n


def test_strength_conflict_prevents_false_accept():
    m = _load_matcher()
    # Dolo 650 exists; searching "Dolo 500mg tab" must NOT accept MED001 (650mg)
    res = m.match("Dolo 500mg tab")
    if res["status"] == "accept":
        assert res["candidate_medicine_id"] != "MED001"


def test_sample_exports_match_rate_and_junk_rejection():
    m = _load_matcher()
    ba = pd.read_csv(SAMPLE_EXPORTS_DIR / "billing_a_export.csv")
    bb = pd.read_csv(SAMPLE_EXPORTS_DIR / "billing_b_export.csv")

    # First 20 rows in each export are realistic names -> expect >=90% accept rate
    realistic_a = ba["ITEM_DESC"].iloc[:20].tolist()
    realistic_b = bb["Product Name"].iloc[:20].tolist()
    accepted = sum(1 for x in realistic_a + realistic_b if m.match(x)["status"] == "accept")
    assert accepted / 40.0 >= 0.90, f"Expected >=90% accept rate on realistic names, got {accepted}/40"

    # Last 2 rows in each export are junk -> must reject (<75)
    junk = ba["ITEM_DESC"].iloc[-2:].tolist() + bb["Product Name"].iloc[-2:].tolist()
    for j in junk:
        assert m.match(j)["status"] == "reject", f"Expected reject for junk item: {j}"


def test_alias_learning_improves_score():
    m = _load_matcher()
    raw = "AUGMNTN 625 DUO XYZ"
    before = m.match(raw)["score"]
    m.confirm_review(raw, "MED013")
    after = m.match(raw)
    assert after["candidate_medicine_id"] == "MED013"
    assert after["score"] >= 90.0
    assert after["score"] >= before
