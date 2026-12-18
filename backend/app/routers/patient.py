
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import json
from app.database import get_db
from app.models.entities import MedicineMaster, Pharmacy, SearchEvent, Feedback, MockPrescription
from app.schemas.search import (
    PrescriptionParseRequest, PrescriptionParseResponse, ParsedItem,
    SearchRequest, SearchResponse, PharmacySearchResult, SearchMedicineStatus, SubstituteOut,
    FeedbackRequest, FeedbackResponse,
)
from app.services.matching import match_medicine
from app.services.search import find_nearby_pharmacies, availability_for_item, rank_results, coarse_area_cell
from app.services.substitution import find_substitutes
from app.services.audit import log_audit
from app.config import settings

router = APIRouter(tags=["patient"])

@router.post("/prescriptions/parse", response_model=PrescriptionParseResponse)
def parse_prescription(payload: PrescriptionParseRequest, db: Session = Depends(get_db)):
    items_in = list(payload.items)
    if payload.input_type == "MOCK_ID":
        if not payload.prescription_id:
            raise HTTPException(status_code=400, detail="prescription_id required for MOCK_ID")
        mock = db.query(MockPrescription).filter_by(prescription_code=payload.prescription_id).first()
        if not mock:
            raise HTTPException(status_code=404, detail="Mock prescription not found")
        for it in mock.payload.get("items", []):
            items_in.append(type("X", (), it))
            # normalize dicts
        # rebuild as dicts
        items_in = []
        for it in mock.payload.get("items", []):
            items_in.append(it)
    elif payload.input_type == "QR_PAYLOAD":
        if not payload.payload:
            raise HTTPException(status_code=400, detail="payload required for QR_PAYLOAD")
        try:
            data = json.loads(payload.payload)
            items_in = data.get("items", [])
        except Exception:
            raise HTTPException(status_code=400, detail="QR payload must be JSON string with items")
    else:
        # STRUCTURED_JSON
        items_in = [i.model_dump() if hasattr(i, "model_dump") else i for i in items_in]

    parsed = []
    unmatched = []
    for it in items_in:
        name = (it.get("name") or "").strip()
        if not name:
            continue
        mr = match_medicine(db, name, strength=it.get("strength"), form=it.get("form"))
        if mr.status == "AUTO_MATCHED" and mr.medicine:
            parsed.append(ParsedItem(input_name=name, medicine_id=mr.medicine.id, match_confidence=round(mr.score/100,4), needs_confirmation=False, candidates=[]))
        elif mr.status == "NEEDS_REVIEW":
            parsed.append(ParsedItem(input_name=name, medicine_id=None, match_confidence=round(mr.score/100,4), needs_confirmation=True, candidates=mr.candidates))
        else:
            unmatched.append(name)
            parsed.append(ParsedItem(input_name=name, medicine_id=None, match_confidence=round(mr.score/100,4), needs_confirmation=True, candidates=mr.candidates))
    return PrescriptionParseResponse(parsed_items=parsed, unmatched_items=unmatched)

@router.post("/search", response_model=SearchResponse)
def search_medicines(payload: SearchRequest, db: Session = Depends(get_db)):
    if not payload.items:
        raise HTTPException(status_code=400, detail="At least one medicine item required")
    radius = payload.radius_km or settings.default_search_radius_km
    nearby = find_nearby_pharmacies(db, payload.lat, payload.lng, radius)
    results = []
    for p in nearby:
        pharmacy = db.get(Pharmacy, p["id"])
        if not pharmacy:
            continue
        item_statuses = []
        for item in payload.items:
            med = db.get(MedicineMaster, item.medicine_id)
            if not med:
                item_statuses.append(SearchMedicineStatus(medicine_id=item.medicine_id, status="OUT_OF_STOCK", confidence=0.0, confidence_label="LOW", est_quantity=0.0, last_sync_at=None, explanation="Medicine not found", substitutes=[]))
                continue
            avail = availability_for_item(db, pharmacy, med.id)
            subs = []
            if avail["status"] != "IN_STOCK":
                subs = [SubstituteOut(**s) for s in find_substitutes(db, med, pharmacy)]
                if subs:
                    log_audit(db, actor_type="SYSTEM", actor_id=None, action="SUBSTITUTE_SUGGESTED", entity_type="medicine", entity_id=med.id, pharmacy_id=pharmacy.id, payload={"original_medicine_id": med.id, "substitutes": [s.medicine_id for s in subs], "anon_id": payload.anon_id})
            item_statuses.append(SearchMedicineStatus(
                medicine_id=med.id,
                status=avail["status"],
                confidence=avail["confidence"],
                confidence_label=avail["confidence_label"],
                est_quantity=avail["est_quantity"],
                last_sync_at=avail["last_sync_at"],
                explanation=avail["explanation"],
                substitutes=subs,
            ))
        results.append({
            "pharmacy_id": pharmacy.id,
            "name": pharmacy.name,
            "distance_km": round(float(p["distance_km"]), 3),
            "last_sync_at": pharmacy.last_sync_at,
            "coverage": 0.0,
            "mean_confidence": 0.0,
            "rank_score": 0.0,
            "items": item_statuses,
        })
    ranked = rank_results(results, radius)
    # convert to schema objects
    out_results = []
    for r in ranked:
        out_results.append(PharmacySearchResult(
            pharmacy_id=r["pharmacy_id"], name=r["name"], distance_km=r["distance_km"], last_sync_at=r["last_sync_at"],
            coverage=round(r["coverage"],4), mean_confidence=round(r["mean_confidence"],4), rank_score=r["rank_score"], items=r["items"]
        ))

    # log search events (coarse area cell only)
    area = coarse_area_cell(payload.lat, payload.lng)
    found_any = any(any(i.status in ("IN_STOCK","LOW_STOCK") for i in r.items) for r in out_results)
    for item in payload.items:
        db.add(SearchEvent(anon_id=payload.anon_id, medicine_id=item.medicine_id, medicine_query=None, area_cell=area, radius_km=radius, source="PATIENT_APP", found=found_any))
    db.commit()

    best = None
    for r in out_results:
        if r.coverage == 1.0:
            best = r
            break
    if not best and out_results:
        best = out_results[0]
    return SearchResponse(best_single_pharmacy=best, results=out_results)

@router.post("/feedback", response_model=FeedbackResponse, status_code=201)
def submit_feedback(payload: FeedbackRequest, db: Session = Depends(get_db)):
    pharmacy = db.get(Pharmacy, payload.pharmacy_id)
    med = db.get(MedicineMaster, payload.medicine_id)
    if not pharmacy or not med:
        raise HTTPException(status_code=404, detail="Pharmacy or medicine not found")
    fb = Feedback(
        anon_id=payload.anon_id,
        pharmacy_id=payload.pharmacy_id,
        medicine_id=payload.medicine_id,
        available=payload.available,
        reported_at=payload.reported_at or datetime.now(timezone.utc),
        source=payload.source,
    )
    db.add(fb)
    log_audit(db, actor_type="PATIENT", actor_id=payload.anon_id, action="FEEDBACK_SUBMITTED", entity_type="feedback", entity_id=fb.id, pharmacy_id=payload.pharmacy_id, payload={"medicine_id": payload.medicine_id, "available": payload.available})
    db.commit()
    db.refresh(fb)
    return FeedbackResponse(id=fb.id, accepted=True)
