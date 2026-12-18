from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.entities import Pharmacy

# Default Kalyan West reference (matching Pharmora demo region)
DEFAULT_GEO = {
    "label": "Kalyan West, 421301",
    "lat": 19.2403,
    "lng": 73.1305,
}

# Exact gazetteer for Mumbai Metropolitan / Kalyan-Dombivli / Thane / Pune test & demo areas
KNOWN_AREAS: list[tuple[list[str], str, float, float]] = [
    (["421301", "kalyan west", "kalyan w", "gandhare", "shivaji chowk", "kalyan"], "Kalyan West, 421301", 19.2403, 73.1305),
    (["421306", "kalyan east", "kalyan e", "tisgaon", "kolsewadi", "valdhuni"], "Kalyan East, 421306", 19.2318, 73.1421),
    (["khadakpada", "birla", "chikanghar", "adharwadi", "ramdaswadi"], "Khadakpada, Kalyan West", 19.2512, 73.1389),
    (["station road", "agra road", "santoshi mata"], "Station Road, Kalyan West", 19.2385, 73.1282),
    (["421201", "421202", "dombivli"], "Dombivli, 421201", 19.2183, 73.0869),
    (["421001", "421002", "421003", "ulhasnagar"], "Ulhasnagar, 421003", 19.2215, 73.1645),
    (["400601", "400602", "thane"], "Thane West, 400601", 19.2183, 72.9781),
    (["400001", "400050", "mumbai", "dadar", "bandra", "andheri"], "Mumbai, 400001", 19.0760, 72.8777),
    (["400703", "navi mumbai", "vashi", "nerul"], "Navi Mumbai, 400703", 19.0330, 73.0297),
    (["411001", "pune", "shivajinagar"], "Pune, 411001", 18.5204, 73.8567),
]


def resolve_area_query(db: Session, q: str) -> dict:
    """Resolve an area name or 6-digit Indian pincode into coordinates."""
    raw = (q or "").strip()
    if len(raw) < 2:
        raise ValueError("Enter a city, area, or 6-digit pincode.")

    needle = raw.lower()
    for tokens, label, lat, lng in KNOWN_AREAS:
        if any(tok in needle or needle in tok for tok in tokens):
            return {"label": label, "lat": lat, "lng": lng}

    # Check registered pharmacies in DB by pincode / area / city
    like = f"%{needle}%"
    ph = (
        db.query(Pharmacy)
        .filter(
            Pharmacy.is_active.is_(True),
            Pharmacy.lat.is_not(None),
            Pharmacy.lng.is_not(None),
            or_(
                Pharmacy.pincode.ilike(like),
                Pharmacy.area.ilike(like),
                Pharmacy.city.ilike(like),
                Pharmacy.address.ilike(like),
            ),
        )
        .first()
    )
    if ph is not None and ph.lat is not None and ph.lng is not None:
        label_parts = [p for p in [ph.area or ph.city or ph.name, ph.pincode] if p]
        return {
            "label": ", ".join(label_parts),
            "lat": float(ph.lat),
            "lng": float(ph.lng),
        }

    # Graceful fallback for arbitrary demo queries
    if raw.isdigit() and len(raw) != 6:
        raise ValueError("Enter a valid 6-digit pincode or area name.")
    return {
        "label": f"{raw} (Kalyan Region)",
        "lat": DEFAULT_GEO["lat"],
        "lng": DEFAULT_GEO["lng"],
    }


def coords_for_location(db: Session, area: str | None = None, city: str | None = None, pincode: str | None = None) -> tuple[float, float]:
    """Best-effort coordinates when provisioning or registering a pharmacy."""
    for candidate in (pincode, area, city):
        if candidate and candidate.strip():
            try:
                res = resolve_area_query(db, candidate.strip())
                return res["lat"], res["lng"]
            except ValueError:
                continue
    return DEFAULT_GEO["lat"], DEFAULT_GEO["lng"]
