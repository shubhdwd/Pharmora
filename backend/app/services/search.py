from datetime import datetime, timezone
from math import radians, cos, sin, asin, sqrt
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.models.entities import Pharmacy, MedicineMaster, SearchEvent
from app.services.stock import estimate_stock, confidence_for
from app.services.audit import log_audit
from app.config import settings


def haversine_km(lat1, lon1, lat2, lon2):
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    return 6371 * c


def coarse_area_cell(lat: float, lng: float, precision: int = 2) -> str:
    # Coarse rounding to avoid storing exact patient location.
    return f"{round(lat, precision)}:{round(lng, precision)}"


def find_nearby_pharmacies(db: Session, lat: float, lng: float, radius_km: float):
    radius_m = radius_km * 1000
    # Try PostGIS first
    try:
        rows = db.execute(text('''
            SELECT id, name, lat, lng, last_sync_at, sync_mode,
                   ST_Distance(geom, ST_SetSRID(ST_MakePoint(:lng,:lat),4326)::geography) / 1000.0 as distance_km
            FROM pharmacies
            WHERE is_active = true
              AND geom IS NOT NULL
              AND ST_DWithin(geom, ST_SetSRID(ST_MakePoint(:lng,:lat),4326)::geography, :radius_m)
            ORDER BY distance_km ASC
        '''), {"lat": lat, "lng": lng, "radius_m": radius_m}).mappings().all()
        if rows:
            return [dict(r) for r in rows]
    except Exception:
        db.rollback()
    # Fallback: python distance over lat/lng columns (SQLite/tests)
    out = []
    for p in db.query(Pharmacy).filter(Pharmacy.is_active == True).all():  # noqa: E712
        if p.lat is None or p.lng is None:
            continue
        d = haversine_km(lat, lng, p.lat, p.lng)
        if d <= radius_km:
            out.append({"id": p.id, "name": p.name, "lat": p.lat, "lng": p.lng, "last_sync_at": p.last_sync_at, "sync_mode": p.sync_mode, "distance_km": d})
    out.sort(key=lambda x: x["distance_km"])
    return out


def availability_for_item(db: Session, pharmacy: Pharmacy, medicine_id: str) -> dict:
    est = estimate_stock(pharmacy.id, medicine_id, db)
    conf = confidence_for(pharmacy, medicine_id, db, est["status"])
    status = est["status"]
    avail_factor = 1.0 if status == "IN_STOCK" else 0.5 if status == "LOW_STOCK" else 0.0
    availability = conf["confidence"] * avail_factor
    return {
        "status": status,
        "confidence": conf["confidence"],
        "confidence_label": conf["confidence_label"],
        "est_quantity": est["est_quantity"],
        "last_sync_at": conf["last_sync_at"],
        "explanation": est["explanation"] + " | " + conf["explanation"],
        "availability": availability,
    }


def _get(item, key):
    return item[key] if isinstance(item, dict) else getattr(item, key)


def rank_results(results: list[dict], radius_km: float) -> list[dict]:
    for r in results:
        items = r["items"]
        n = len(items) or 1
        r["coverage"] = sum(1 for i in items if _get(i, "status") in ("IN_STOCK", "LOW_STOCK")) / n
        r["mean_confidence"] = sum(_get(i, "confidence") for i in items) / n
        proximity = 1 - (r["distance_km"] / radius_km) if radius_km > 0 else 0
        r["rank_score"] = round(settings.rank_weight_coverage * r["coverage"] + settings.rank_weight_confidence * r["mean_confidence"] + settings.rank_weight_proximity * proximity, 4)
    results.sort(key=lambda x: (-x["rank_score"], x["distance_km"]))
    return results
