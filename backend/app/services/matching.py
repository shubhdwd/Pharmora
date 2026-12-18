from dataclasses import dataclass
import re
from rapidfuzz import fuzz
from sqlalchemy.orm import Session, joinedload

from app.models.entities import MedicineAlias, MedicineMaster
from app.utils.normalize import extract_form, extract_strength, normalize_salt, normalize_text


@dataclass
class MatchResult:
    status: str  # AUTO_MATCHED | NEEDS_REVIEW | UNMATCHED
    medicine: MedicineMaster | None
    score: float
    candidates: list[dict]


def _candidate_dict(m: MedicineMaster, score: float) -> dict:
    return {
        "medicine_id": m.id,
        "brand_name": m.brand_name,
        "generic_name": m.generic_name,
        "salt_composition": m.salt_composition,
        "strength": m.strength,
        "dosage_form": m.dosage_form,
        "restricted_substitution": m.restricted_substitution,
        "score": round(score, 2),
    }


def _compact_strength(s: str | None) -> str:
    return (s or "").lower().replace(" ", "")


def _leading_number(s: str | None) -> str | None:
    if not s:
        return None
    m = re.match(r"^\s*(\d+(?:\.\d+)?)", s)
    return m.group(1) if m else None


def match_medicine(
    db: Session,
    raw_name: str,
    salt: str | None = None,
    strength: str | None = None,
    form: str | None = None,
    limit: int = 5,
) -> MatchResult:
    norm = normalize_text(raw_name)
    if not norm:
        return MatchResult("UNMATCHED", None, 0.0, [])
    strength = strength or extract_strength(raw_name)
    form = form or extract_form(raw_name)
    salt_norm = normalize_salt(salt) if salt else None

    # Bare numbers in raw_name when unit was omitted (e.g. "Dolo 650", "Augmentin 625")
    bare_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", raw_name)) if not strength else set()

    # Exact alias normalized match (only auto-accept if strength/form do not conflict)
    aliases = (
        db.query(MedicineAlias)
        .filter(MedicineAlias.alias_normalized == norm)
        .all()
    )
    for alias in aliases:
        med = db.get(MedicineMaster, alias.medicine_id)
        if not med:
            continue
        if strength and med.strength and _compact_strength(strength) != _compact_strength(med.strength):
            continue
        if form and med.dosage_form and form.lower() != med.dosage_form.lower():
            continue
        return MatchResult("AUTO_MATCHED", med, 100.0, [_candidate_dict(med, 100.0)])

    meds = db.query(MedicineMaster).options(joinedload(MedicineMaster.aliases)).all()
    scored = []
    norm_tokens = set(norm.split())
    compact_input_strength = _compact_strength(strength)

    for m in meds:
        names = [m.brand_name, m.generic_name or "", m.salt_composition]
        names += [a.alias_text for a in m.aliases]
        best = 0.0
        compact_med_strength = _compact_strength(m.strength)
        med_num = _leading_number(m.strength)

        for n in names:
            n_norm = normalize_text(n)
            if not n_norm:
                continue
            n_tokens = set(n_norm.split())
            ts = fuzz.token_set_ratio(norm, n_norm)
            pr = fuzz.partial_ratio(norm, n_norm)
            score = (0.7 * ts) + (0.3 * pr)
            if norm_tokens and n_tokens:
                overlap = len(norm_tokens & n_tokens) / max(len(norm_tokens | n_tokens), 1)
                score = (0.75 * score) + (25 * overlap)
            if compact_input_strength and compact_med_strength and compact_input_strength == compact_med_strength:
                score += 6
            if form and m.dosage_form and form.lower() == m.dosage_form.lower():
                score += 3
            if salt_norm and m.salt_composition_canonical and salt_norm == m.salt_composition_canonical:
                score += 4
            best = max(best, score)

        if compact_input_strength and compact_med_strength and compact_input_strength != compact_med_strength:
            best -= 12
        if form and m.dosage_form and form.lower() != m.dosage_form.lower():
            best -= 8
        if not strength and m.strength:
            if bare_numbers and med_num:
                if med_num in bare_numbers:
                    best += 5
                else:
                    best -= 8
            else:
                best -= 3

        scored.append((max(0.0, min(best, 100.0)), m))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:limit]
    candidates = [_candidate_dict(m, s) for s, m in top if s > 0]
    if not top:
        return MatchResult("UNMATCHED", None, 0.0, [])
    best_score, best_med = top[0]
    second_score = top[1][0] if len(top) > 1 else 0.0
    if len(top) > 1 and (best_score - second_score) < 5 and best_score >= 75:
        return MatchResult("NEEDS_REVIEW", None, best_score, candidates)
    if best_score >= 90:
        return MatchResult("AUTO_MATCHED", best_med, best_score, candidates)
    if best_score >= 75:
        return MatchResult("NEEDS_REVIEW", None, best_score, candidates)
    return MatchResult("UNMATCHED", None, best_score, candidates)
