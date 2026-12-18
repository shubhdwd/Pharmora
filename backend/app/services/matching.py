
from dataclasses import dataclass
from rapidfuzz import fuzz, process
from sqlalchemy.orm import Session
from app.models.entities import MedicineMaster, MedicineAlias
from app.utils.normalize import normalize_text, normalize_salt, extract_strength, extract_form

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

def match_medicine(db: Session, raw_name: str, salt: str | None = None, strength: str | None = None, form: str | None = None, limit: int = 5) -> MatchResult:
    norm = normalize_text(raw_name)
    if not norm:
        return MatchResult("UNMATCHED", None, 0.0, [])
    strength = strength or extract_strength(raw_name)
    form = form or extract_form(raw_name)
    salt_norm = normalize_salt(salt) if salt else None

    # exact alias normalized match
    alias = db.query(MedicineAlias).filter(MedicineAlias.alias_normalized == norm).first()
    if alias:
        med = db.get(MedicineMaster, alias.medicine_id)
        if med:
            return MatchResult("AUTO_MATCHED", med, 100.0, [_candidate_dict(med, 100.0)])

    meds = db.query(MedicineMaster).all()
    scored = []
    norm_tokens = set(norm.split())
    for m in meds:
        names = [m.brand_name, m.generic_name or "", m.salt_composition]
        names += [a.alias_text for a in m.aliases]
        best = 0.0
        for n in names:
            n_norm = normalize_text(n)
            if not n_norm:
                continue
            n_tokens = set(n_norm.split())
            ts = fuzz.token_set_ratio(norm, n_norm)
            pr = fuzz.partial_ratio(norm, n_norm)
            # blend to avoid perfect score when important tokens are missing
            score = (0.7 * ts) + (0.3 * pr)
            # penalize missing/extra token mismatch
            if norm_tokens and n_tokens:
                overlap = len(norm_tokens & n_tokens) / max(len(norm_tokens | n_tokens), 1)
                score = (0.75 * score) + (25 * overlap)
            # bonus for matching strength/form/salt
            if strength and m.strength and strength.lower().replace(" ", "") == m.strength.lower().replace(" ", ""):
                score += 6
            if form and m.dosage_form and form.lower() == m.dosage_form.lower():
                score += 3
            if salt_norm and m.salt_composition_canonical and salt_norm == m.salt_composition_canonical:
                score += 4
            best = max(best, score)
        # penalize conflicting strength/form if both provided
        if strength and m.strength and strength.lower().replace(" ", "") != m.strength.lower().replace(" ", ""):
            best -= 12
        if form and m.dosage_form and form.lower() != m.dosage_form.lower():
            best -= 8
        # if query missing strength but candidates have different strengths, avoid overconfident auto-match
        if not strength and m.strength:
            best -= 3
        scored.append((max(0.0, min(best, 100.0)), m))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:limit]
    candidates = [_candidate_dict(m, s) for s, m in top if s > 0]
    if not top:
        return MatchResult("UNMATCHED", None, 0.0, [])
    best_score, best_med = top[0]
    second_score = top[1][0] if len(top) > 1 else 0.0
    # ambiguous close top candidates -> review
    if len(top) > 1 and (best_score - second_score) < 5 and best_score >= 75:
        return MatchResult("NEEDS_REVIEW", None, best_score, candidates)
    if best_score >= 90:
        return MatchResult("AUTO_MATCHED", best_med, best_score, candidates)
    if best_score >= 75:
        return MatchResult("NEEDS_REVIEW", None, best_score, candidates)
    return MatchResult("UNMATCHED", None, best_score, candidates)
