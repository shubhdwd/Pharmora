"""Medicine name normalization, regex extraction, trigram + RapidFuzz matching, and alias learning."""

from __future__ import annotations

import re
from typing import Optional

import pandas as pd
from rapidfuzz import fuzz

from ml.config import (
    MATCH_ACCEPT_THRESHOLD,
    MATCH_REVIEW_THRESHOLD,
    MATCH_TOP_K_CANDIDATES,
)

# Pack noise words stripped during normalization
_NOISE_WORDS = {
    "strip", "strips", "tab", "tabs", "tablet", "tablets", "cap", "caps",
    "capsule", "capsules", "bottle", "btl", "pack", "pk", "box", "sachet",
    "sachets", "syrup", "syp", "susp", "suspension", "inj", "injection",
    "inh", "inhaler", "drops", "drop", "cream", "gel", "ointment", "oint",
    "mg", "mcg", "ml", "gm", "g", "iu",
}

_FORM_PATTERNS: list[tuple[str, str]] = [
    (r"\b(tablet|tablets|tabs|tab)\b", "tablet"),
    (r"\b(capsule|capsules|caps|cap)\b", "capsule"),
    (r"\b(syrup|syp|suspension|susp)\b", "syrup"),
    (r"\b(injection|inj|vial|pen)\b", "injection"),
    (r"\b(inhaler|inh|rotacap)\b", "inhaler"),
    (r"\b(sachet|sachets|powder)\b", "sachet"),
    (r"\b(drops|drop)\b", "drops"),
    (r"\b(cream|crm)\b", "cream"),
    (r"\b(gel)\b", "gel"),
]

_STRENGTH_RE = re.compile(
    r"(\d+(?:\.\d+)?\s*/\s*\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?\s*(?:mg|mcg|iu|ml|g|%)?|"
    r"\d+(?:\.\d+)?\s*(?:mg|mcg|iu/ml|iu|ml|g|%))",
    re.IGNORECASE,
)

_PACK_RE = re.compile(r"\b\d+\s*['`’]?s\b|\(\s*\d+\s*['`’]?s\s*\)", re.IGNORECASE)


def extract_strength(text: str) -> Optional[str]:
    """Extract normalized strength token (e.g. '500mg', '500/125mg', '40iu/ml')."""
    if not isinstance(text, str):
        return None
    m = _STRENGTH_RE.search(text)
    if not m:
        return None
    return re.sub(r"\s+", "", m.group(1).lower())


def extract_form(text: str) -> Optional[str]:
    """Extract canonical dosage form from raw medicine string."""
    if not isinstance(text, str):
        return None
    low = text.lower()
    for pat, form in _FORM_PATTERNS:
        if re.search(pat, low):
            return form
    return None


def normalize_name(text: str) -> str:
    """Lowercase, strip pack suffixes & punctuation, remove form/noise tokens."""
    if not isinstance(text, str):
        return ""
    s = text.lower()
    s = _PACK_RE.sub(" ", s)
    s = re.sub(r"[^a-z0-9/.\s%+]", " ", s)
    tokens = []
    for tok in s.split():
        # Strip trailing unit glued to number for clean matching? Keep numbers+brand distinct
        if tok in _NOISE_WORDS:
            continue
        # Strip unit suffix glued to number (e.g. '500mg' -> '500', '40mcg' -> '40')
        tok = re.sub(r"^(\d+(?:\.\d+)?)(?:mg|mcg|gm|g|ml|iu)$", r"\1", tok)
        tokens.append(tok)
    return " ".join(tokens).strip()


def _trigrams(text: str) -> set[str]:
    padded = f"  {text}  "
    if len(padded) < 3:
        return {padded}
    return {padded[i : i + 3] for i in range(len(padded) - 2)}


def trigram_similarity(a: str, b: str) -> float:
    """Character-trigram Jaccard similarity (0-100 scale, mimicking pg_trgm)."""
    ta, tb = _trigrams(a), _trigrams(b)
    if not ta or not tb:
        return 0.0
    return 100.0 * (len(ta & tb) / len(ta | tb))


def _strength_compatible(raw_strength: Optional[str], cand_strength: str) -> Optional[bool]:
    """Return True if compatible, False if explicitly conflicting, None if absent."""
    if not raw_strength:
        return None
    rs = re.sub(r"[^0-9a-z./%]", "", raw_strength.lower())
    cs = re.sub(r"[^0-9a-z./%]", "", str(cand_strength).lower())
    if rs == cs:
        return True
    # Extract numeric components for comparison (e.g. 500mg vs 500, 650mg vs 500mg)
    rnums = re.findall(r"\d+(?:\.\d+)?", rs)
    cnums = re.findall(r"\d+(?:\.\d+)?", cs)
    if not rnums or not cnums:
        return None
    # Strip units comparison: exact numeric tuple match
    if rnums == cnums:
        return True
    # Handle combo total shorthand like Augmentin "625" matching "500/125"
    if len(rnums) == 1 and len(cnums) == 2:
        try:
            if abs(float(rnums[0]) - (float(cnums[0]) + float(cnums[1]))) < 1e-3:
                return True
        except ValueError:
            pass
    return False


class MedicineMatcher:
    """Matches messy billing strings to master_drugs using alias + trigram + RapidFuzz."""

    def __init__(self, master_drugs: pd.DataFrame, alias_df: Optional[pd.DataFrame] = None):
        self.master = master_drugs.copy()
        self.master_map = self.master.set_index("id").to_dict("index")
        self.alias_df = (
            alias_df.copy()
            if alias_df is not None and not alias_df.empty
            else pd.DataFrame(columns=["medicine_id", "alias_name"])
        )
        self._build_index()

    def _build_index(self) -> None:
        self._entries: list[dict] = []
        for _, row in self.master.iterrows():
            mid = row["id"]
            brand = str(row["brand_name"])
            norm = normalize_name(brand)
            self._entries.append({
                "medicine_id": mid,
                "display_name": brand,
                "norm_name": norm,
                "strength": str(row["strength"]).lower(),
                "form": str(row["form"]).lower(),
                "brand_nums": re.findall(r"\d+(?:\.\d+)?", brand),
                "is_alias": False,
            })
        for _, row in self.alias_df.iterrows():
            mid = str(row["medicine_id"])
            if mid not in self.master_map:
                continue
            mrow = self.master_map[mid]
            aname = str(row["alias_name"])
            self._entries.append({
                "medicine_id": mid,
                "display_name": aname,
                "norm_name": normalize_name(aname),
                "strength": str(mrow["strength"]).lower(),
                "form": str(mrow["form"]).lower(),
                "brand_nums": re.findall(r"\d+(?:\.\d+)?", str(mrow["brand_name"])),
                "is_alias": True,
            })

    def confirm_review(self, raw_name: str, medicine_id: str) -> None:
        """Append confirmed raw_name -> medicine_id mapping to alias table for learning."""
        if medicine_id not in self.master_map:
            raise ValueError(f"Unknown medicine_id: {medicine_id}")
        new_row = pd.DataFrame([{"medicine_id": medicine_id, "alias_name": raw_name}])
        self.alias_df = pd.concat([self.alias_df, new_row], ignore_index=True).drop_duplicates()
        self._build_index()

    def match(self, raw_name: str, source_file: str = "unknown") -> dict:
        """Score a raw medicine string and route to accept / review / reject."""
        norm_raw = normalize_name(raw_name)
        raw_strength = extract_strength(raw_name)
        raw_form = extract_form(raw_name)
        raw_nums = re.findall(r"\d+(?:\.\d+)?", norm_raw)

        if not norm_raw:
            return {
                "raw_name": raw_name,
                "normalized": "",
                "extracted_strength": raw_strength,
                "extracted_form": raw_form,
                "candidate_medicine_id": None,
                "score": 0.0,
                "status": "reject",
                "source_file": source_file,
                "top_candidates": [],
            }

        best_per_med: dict[str, tuple[float, str]] = {}
        for entry in self._entries:
            norm_cand = entry["norm_name"]
            trgm = trigram_similarity(norm_raw, norm_cand)
            tok_set = fuzz.token_set_ratio(norm_raw, norm_cand)
            ratio = fuzz.ratio(norm_raw, norm_cand)
            score = 0.25 * trgm + 0.50 * tok_set + 0.25 * ratio

            # Exact normalized match boost
            if norm_raw == norm_cand:
                score = 99.0

            # Strength compatibility check: prevent e.g. 500mg matching 650mg
            compat = _strength_compatible(raw_strength, entry["strength"])
            if compat is False:
                # Check if raw strength matches brand number (e.g. Augmentin 625)
                if raw_strength and any(
                    n == re.sub(r"[^0-9.]", "", raw_strength) for n in entry["brand_nums"]
                ):
                    compat = True
            if compat is False:
                score -= 35.0
            elif compat is True:
                score += 4.0

            # Numeric conflict check when no unit suffix (e.g. "Dolo 65" vs "Dolo 650")
            if raw_nums and entry["brand_nums"] and raw_nums != entry["brand_nums"]:
                if compat is not True:
                    # Penalize partial numeric mismatch so typos like "Dolo 65" go to review
                    score -= 9.0

            # Form conflict check
            if raw_form and entry["form"] and raw_form != entry["form"]:
                score -= 15.0
            elif raw_form and entry["form"] == raw_form:
                score += 2.0

            # Tiny preference for learned alias exact hits
            if entry["is_alias"] and fuzz.token_set_ratio(norm_raw, norm_cand) >= 95:
                score += 1.5

            score = max(0.0, min(100.0, score))
            mid = entry["medicine_id"]
            if mid not in best_per_med or score > best_per_med[mid][0]:
                best_per_med[mid] = (score, entry["display_name"])

        ranked = sorted(best_per_med.items(), key=lambda x: x[1][0], reverse=True)
        top_k = [
            {"medicine_id": mid, "name": info[1], "score": round(info[0], 2)}
            for mid, info in ranked[:MATCH_TOP_K_CANDIDATES]
        ]

        best_mid = ranked[0][0]
        best_score = round(ranked[0][1][0], 2)

        if best_score >= MATCH_ACCEPT_THRESHOLD:
            status = "accept"
        elif best_score >= MATCH_REVIEW_THRESHOLD:
            status = "review"
        else:
            status = "reject"

        return {
            "raw_name": raw_name,
            "normalized": norm_raw,
            "extracted_strength": raw_strength,
            "extracted_form": raw_form,
            "candidate_medicine_id": best_mid if status != "reject" else best_mid,
            "score": best_score,
            "status": status,
            "source_file": source_file,
            "top_candidates": top_k,
        }

    def match_batch(self, raw_names: list[str], source_file: str = "unknown") -> list[dict]:
        return [self.match(name, source_file=source_file) for name in raw_names]
