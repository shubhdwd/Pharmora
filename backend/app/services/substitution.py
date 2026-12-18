
from sqlalchemy.orm import Session
from app.models.entities import MedicineMaster, Pharmacy
from app.services.stock import estimate_stock, confidence_for

def find_substitutes(db: Session, medicine: MedicineMaster, pharmacy: Pharmacy, limit: int = 3) -> list[dict]:
    if medicine.restricted_substitution:
        return []
    # identical salt composition canonical + strength + dosage form, different medicine
    candidates = db.query(MedicineMaster).filter(
        MedicineMaster.id != medicine.id,
        MedicineMaster.salt_composition_canonical == medicine.salt_composition_canonical,
        MedicineMaster.strength == medicine.strength,
        MedicineMaster.dosage_form == medicine.dosage_form,
        MedicineMaster.restricted_substitution == False,  # noqa
    ).all()
    out = []
    for c in candidates:
        est = estimate_stock(pharmacy.id, c.id, db)
        if est["status"] == "OUT_OF_STOCK":
            continue
        conf = confidence_for(pharmacy, c.id, db, est["status"])
        out.append({
            "medicine_id": c.id,
            "brand_name": c.brand_name,
            "salt_composition": c.salt_composition,
            "strength": c.strength,
            "dosage_form": c.dosage_form,
            "confidence": conf["confidence"],
            "distance_km": None,
            "confirm_with_pharmacist": True,
            "reason": "Identical salt/strength/form; original unavailable or low confidence",
        })
    out.sort(key=lambda x: (-x["confidence"], x["brand_name"]))
    return out[:limit]
