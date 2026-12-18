"""32 hand-checked M5 substitute recommender cases (brands, combos, mismatches, restricted drugs)."""

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.config import MASTER_DRUGS_PATH
from ml.substitutes import recommend_substitutes

DRUGS = pd.read_csv(MASTER_DRUGS_PATH)

# (source_id, expected_ids_set, expect_restricted_blocked, description)
CASES = [
    # --- Single-salt brand equivalents ---
    ("MED001", {"MED002"}, False, "Dolo 650 -> Calpol 650"),
    ("MED002", {"MED001"}, False, "Calpol 650 -> Dolo 650"),
    ("MED003", {"MED004", "MED005"}, False, "Crocin Advance 500 -> Calpol/Pacimol 500"),
    ("MED004", {"MED003", "MED005"}, False, "Calpol 500 -> Crocin/Pacimol 500"),
    ("MED005", {"MED003", "MED004"}, False, "Pacimol 500 -> Crocin/Calpol 500"),
    ("MED010", {"MED011", "MED012"}, False, "Electral ORS -> Enerzal/Orsl"),
    ("MED016", {"MED017"}, False, "Azithral 500 -> Azee 500"),
    ("MED018", {"MED019"}, False, "Taxim-O 200 -> Zifi 200"),
    ("MED028", {"MED029"}, False, "Cetzine 10 -> Okacet 10"),
    ("MED030", {"MED031"}, False, "Allegra 120 -> Fexova 120"),
    ("MED037", {"MED038"}, False, "Otrivin Oxy Fast -> Nasivion Adult"),
    ("MED042", {"MED043"}, False, "Glycomet 500 -> Glucophage 500"),
    ("MED047", {"MED048"}, False, "Telma 40 -> Telsartan 40"),
    ("MED049", {"MED050"}, False, "Amlokind 5 -> Amlopres 5"),
    ("MED051", {"MED052", "MED053"}, False, "Atorva 10 -> Lipitor/Storvas 10"),
    ("MED054", {"MED055"}, False, "Pan 40 -> Pantocid 40"),
    ("MED058", {"MED059"}, False, "Ecosprin 75 -> Loprin 75"),
    # --- Combination salt exact matches ---
    ("MED006", {"MED007"}, False, "Combiflam -> Ibugesic Plus (ibuprofen+paracetamol)"),
    ("MED008", {"MED009"}, False, "Metacin Plus -> Saridon Advance (caffeine+paracetamol)"),
    ("MED013", {"MED014", "MED015"}, False, "Augmentin 625 Duo -> Moxikind-CV / Clavam 625"),
    ("MED020", {"MED021"}, False, "O2 Tablet -> Ornof Tablet (ofloxacin+ornidazole)"),
    ("MED026", {"MED027"}, False, "Montair LC -> Montek LC (levocetirizine+montelukast)"),
    ("MED035", {"MED036"}, False, "Ascoril D Plus -> Alex Cough Syrup (3-salt combo)"),
    ("MED044", {"MED045"}, False, "Glycomet GP 1 -> Amaryl M 1 (glimepiride+metformin)"),
    ("MED056", {"MED057"}, False, "Pan-D -> Pantocid DSR (domperidone+pantoprazole)"),
    # --- Strength / form / unique salt non-matches ---
    ("MED022", set(), False, "Calpol 250 Suspension (no matching syrup strength)"),
    ("MED032", set(), False, "Sinarest New (unique 3-salt cold combo)"),
    ("MED033", set(), False, "Cheston Cold (different salt set than Sinarest)"),
    # --- Restricted drugs MUST return empty & restricted_blocked=True ---
    ("MED062", set(), True, "Human Mixtard 30/70 (insulin restricted)"),
    ("MED064", set(), True, "Lantus SoloStar (insulin glargine restricted)"),
    ("MED065", set(), True, "Eptoin 100 (phenytoin anti-epileptic restricted)"),
    ("MED067", set(), True, "Levera 500 (levetiracetam restricted even though Levipil exists)"),
    ("MED069", set(), True, "Thyronorm 50 (levothyroxine NTI restricted even though Eltroxin exists)"),
    ("MED071", set(), True, "Warf 5 (warfarin NTI restricted)"),
]


@pytest.mark.parametrize("source_id,expected_ids,expect_blocked,desc", CASES)
def test_substitute_case(source_id: str, expected_ids: set[str], expect_blocked: bool, desc: str):
    res = recommend_substitutes(source_id, DRUGS)
    assert res["label"] == "confirm with pharmacist", desc
    assert res["restricted_blocked"] is expect_blocked, desc
    assert set(res["suggested_ids"]) == expected_ids, f"Failed: {desc} -> got {res['suggested_ids']}"
