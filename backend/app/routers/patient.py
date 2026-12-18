from datetime import datetime, timezone
import json
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.entities import (
    Feedback,
    MedicineAlias,
    MedicineMaster,
    MockPrescription,
    Pharmacy,
    SearchEvent,
)
from app.schemas.medicine import MedicineOut
from app.schemas.search import (
    DigitalPrescriptionUploadResponse,
    FeedbackRequest,
    FeedbackResponse,
    ParsedItem,
    PharmacySearchResult,
    PrescriptionParseRequest,
    PrescriptionParseResponse,
    SearchItemIn,
    SearchMedicineStatus,
    SearchRequest,
    SearchResponse,
    SubstituteAnalyticsRequest,
    SubstituteOut,
)
from app.services.audit import log_audit
from app.services.geo_service import resolve_area_query
from app.services.matching import match_medicine
from app.services.prescription_parser import (
    extract_prescription_items_from_file,
    parse_clinical_prescription_text,
)
from app.services.search import (
    availability_for_item,
    coarse_area_cell,
    find_nearby_pharmacies,
    rank_results,
)
from app.services.substitution import find_substitutes

router = APIRouter(tags=["patient"])


def _match_extracted_items(db: Session, items_in: list[dict]) -> tuple[list[ParsedItem], list[str]]:
    parsed: list[ParsedItem] = []
    unmatched: list[str] = []

    for it in items_in:
        name = str(it.get("name") or "").strip()
        if not name:
            continue
        strength = it.get("strength")
        form = it.get("form")
        freq = it.get("frequency")
        duration_days = it.get("duration_days")
        qty = max(1, int(it.get("qty") or 1))

        mr = match_medicine(db, name, strength=strength, form=form)
        if mr.status == "AUTO_MATCHED" and mr.medicine:
            parsed.append(
                ParsedItem(
                    input_name=name,
                    medicine_id=mr.medicine.id,
                    matched_brand_name=mr.medicine.brand_name,
                    match_confidence=round(mr.score / 100.0, 4),
                    needs_confirmation=False,
                    extracted_strength=strength or mr.medicine.strength,
                    extracted_form=form or mr.medicine.dosage_form,
                    extracted_frequency=freq,
                    duration_days=duration_days,
                    requested_qty=qty,
                    candidates=mr.candidates,
                )
            )
        elif mr.status == "NEEDS_REVIEW":
            parsed.append(
                ParsedItem(
                    input_name=name,
                    medicine_id=None,
                    matched_brand_name=None,
                    match_confidence=round(mr.score / 100.0, 4),
                    needs_confirmation=True,
                    extracted_strength=strength,
                    extracted_form=form,
                    extracted_frequency=freq,
                    duration_days=duration_days,
                    requested_qty=qty,
                    candidates=mr.candidates,
                )
            )
        else:
            unmatched.append(name)
            parsed.append(
                ParsedItem(
                    input_name=name,
                    medicine_id=None,
                    matched_brand_name=None,
                    match_confidence=round(mr.score / 100.0, 4),
                    needs_confirmation=True,
                    extracted_strength=strength,
                    extracted_form=form,
                    extracted_frequency=freq,
                    duration_days=duration_days,
                    requested_qty=qty,
                    candidates=mr.candidates,
                )
            )
    return parsed, unmatched


def _execute_medicine_search(db: Session, payload: SearchRequest) -> SearchResponse:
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
                item_statuses.append(
                    SearchMedicineStatus(
                        medicine_id=item.medicine_id,
                        status="OUT_OF_STOCK",
                        confidence=0.0,
                        confidence_label="LOW",
                        est_quantity=0.0,
                        last_sync_at=None,
                        explanation="Medicine not found",
                        substitutes=[],
                    )
                )
                continue
            avail = availability_for_item(db, pharmacy, med.id)
            subs = []
            if avail["status"] != "IN_STOCK":
                subs = [SubstituteOut(**s) for s in find_substitutes(db, med, pharmacy)]
                if subs:
                    log_audit(
                        db,
                        actor_type="SYSTEM",
                        actor_id=None,
                        action="SUBSTITUTE_SUGGESTED",
                        entity_type="medicine",
                        entity_id=med.id,
                        pharmacy_id=pharmacy.id,
                        payload={
                            "original_medicine_id": med.id,
                            "substitutes": [s.medicine_id for s in subs],
                            "anon_id": payload.anon_id,
                        },
                    )
            item_statuses.append(
                SearchMedicineStatus(
                    medicine_id=med.id,
                    status=avail["status"],
                    confidence=avail["confidence"],
                    confidence_label=avail["confidence_label"],
                    est_quantity=avail["est_quantity"],
                    last_sync_at=avail["last_sync_at"],
                    explanation=avail["explanation"],
                    substitutes=subs,
                )
            )
        results.append(
            {
                "pharmacy_id": pharmacy.id,
                "name": pharmacy.name,
                "address": pharmacy.address,
                "area": pharmacy.area,
                "city": pharmacy.city,
                "pincode": pharmacy.pincode,
                "lat": pharmacy.lat,
                "lng": pharmacy.lng,
                "phone": pharmacy.phone,
                "opening_hours": pharmacy.opening_hours,
                "distance_km": round(float(p["distance_km"]), 3),
                "last_sync_at": pharmacy.last_sync_at,
                "coverage": 0.0,
                "mean_confidence": 0.0,
                "rank_score": 0.0,
                "items": item_statuses,
            }
        )

    ranked = rank_results(results, radius)
    out_results = [
        PharmacySearchResult(
            pharmacy_id=r["pharmacy_id"],
            name=r["name"],
            address=r.get("address"),
            area=r.get("area"),
            city=r.get("city"),
            pincode=r.get("pincode"),
            lat=r.get("lat"),
            lng=r.get("lng"),
            phone=r.get("phone"),
            opening_hours=r.get("opening_hours"),
            distance_km=r["distance_km"],
            last_sync_at=r["last_sync_at"],
            coverage=round(r["coverage"], 4),
            mean_confidence=round(r["mean_confidence"], 4),
            rank_score=r["rank_score"],
            items=r["items"],
        )
        for r in ranked
    ]

    # Log search events per medicine (coarse area cell only)
    area = coarse_area_cell(payload.lat, payload.lng)
    for item in payload.items:
        found_item = any(
            any(
                i.medicine_id == item.medicine_id and i.status in ("IN_STOCK", "LOW_STOCK")
                for i in r.items
            )
            for r in out_results
        )
        db.add(
            SearchEvent(
                anon_id=payload.anon_id,
                medicine_id=item.medicine_id,
                medicine_query=None,
                area_cell=area,
                radius_km=radius,
                source="PATIENT_APP",
                found=found_item,
            )
        )
    db.commit()

    best = next((r for r in out_results if r.coverage == 1.0), None)
    if not best and out_results:
        best = out_results[0]
    return SearchResponse(best_single_pharmacy=best, results=out_results)


@router.post("/prescriptions/parse", response_model=PrescriptionParseResponse)
def parse_prescription(payload: PrescriptionParseRequest, db: Session = Depends(get_db)):
    items_in: list[dict] = []
    rx_id: str | None = payload.prescription_id
    issued_by: str | None = None
    clinic: str | None = None
    issued_on: str | None = None

    if payload.input_type == "MOCK_ID":
        if not payload.prescription_id:
            raise HTTPException(status_code=400, detail="prescription_id required for MOCK_ID")
        mock = (
            db.query(MockPrescription)
            .filter(MockPrescription.prescription_code.ilike(payload.prescription_id.strip()))
            .first()
        )
        if not mock:
            raise HTTPException(status_code=404, detail="Mock prescription not found")
        items_in = list(mock.payload.get("items", []))
        rx_id = mock.prescription_code
        issued_by = mock.payload.get("issuedBy") or "Digital Prescription"
        clinic = mock.payload.get("clinic") or "Verified Clinic"
        issued_on = mock.payload.get("issuedOn") or datetime.now(timezone.utc).date().isoformat()
    elif payload.input_type == "QR_PAYLOAD":
        if not payload.payload:
            raise HTTPException(status_code=400, detail="payload required for QR_PAYLOAD")
        try:
            data = json.loads(payload.payload)
            items_in = list(data.get("items", []))
            rx_id = data.get("id") or data.get("prescription_id") or "RX-QR-SCAN"
            issued_by = data.get("issuedBy") or "Digital QR Prescription"
            clinic = data.get("clinic") or "Verified Clinic"
            issued_on = data.get("issuedOn") or datetime.now(timezone.utc).date().isoformat()
        except Exception as exc:
            raise HTTPException(
                status_code=400, detail="QR payload must be JSON string with items"
            ) from exc
    elif payload.input_type == "RAW_TEXT":
        if not payload.payload:
            raise HTTPException(status_code=400, detail="payload required for RAW_TEXT")
        extracted = parse_clinical_prescription_text(payload.payload)
        items_in = [
            {
                "name": e.name,
                "strength": e.strength,
                "form": e.form,
                "frequency": e.frequency,
                "duration_days": e.duration_days,
                "qty": e.qty,
            }
            for e in extracted
        ]
        rx_id = rx_id or "RX-TEXT-SCAN"
        issued_by = "Parsed Clinical Text"
        clinic = "Patient Upload"
        issued_on = datetime.now(timezone.utc).date().isoformat()
    else:
        items_in = [i.model_dump() if hasattr(i, "model_dump") else i for i in payload.items]

    parsed, unmatched = _match_extracted_items(db, items_in)
    return PrescriptionParseResponse(
        prescription_id=rx_id,
        issued_by=issued_by,
        clinic=clinic,
        issued_on=issued_on,
        parsed_items=parsed,
        unmatched_items=unmatched,
    )


@router.post("/prescriptions/upload", response_model=DigitalPrescriptionUploadResponse)
async def upload_digital_prescription(
    file: UploadFile = File(...),
    lat: Optional[float] = Form(default=None, ge=-90, le=90),
    lng: Optional[float] = Form(default=None, ge=-180, le=180),
    radius_km: float = Form(default=5.0, gt=0, le=50),
    anon_id: str = Form(default="anon-rx-upload", min_length=4),
    db: Session = Depends(get_db),
):
    """Upload a digital prescription (PDF/JSON/FHIR/CSV/HTML/TXT), match medicines, and find nearby stock."""
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded file exceeds maximum allowed size ({settings.max_upload_bytes} bytes).",
        )
    filename = file.filename or "prescription.txt"
    known_brands = [b for (b,) in db.query(MedicineMaster.brand_name).all() if b]
    known_aliases = [a for (a,) in db.query(MedicineAlias.alias_text).all() if a]
    detected_format, extracted_lines, warnings = extract_prescription_items_from_file(
        filename=filename,
        content_type=file.content_type,
        data=data,
        known_names=known_brands + known_aliases,
    )

    items_in = [
        {
            "name": e.name,
            "strength": e.strength,
            "form": e.form,
            "frequency": e.frequency,
            "duration_days": e.duration_days,
            "qty": e.qty,
        }
        for e in extracted_lines
    ]
    parsed, unmatched = _match_extracted_items(db, items_in)

    availability: SearchResponse | None = None
    if lat is not None and lng is not None:
        search_items = [
            SearchItemIn(medicine_id=p.medicine_id, requested_qty=p.requested_qty)
            for p in parsed
            if p.medicine_id is not None
        ]
        if search_items:
            availability = _execute_medicine_search(
                db,
                SearchRequest(
                    anon_id=anon_id,
                    lat=lat,
                    lng=lng,
                    radius_km=radius_km,
                    items=search_items,
                ),
            )
        else:
            warnings.append(
                "No medicines were auto-matched with high confidence; confirm candidates before searching."
            )

    return DigitalPrescriptionUploadResponse(
        filename=filename,
        detected_format=detected_format,
        prescription_id=f"RX-UP-{filename[:8].upper()}",
        issued_by="Uploaded Digital Prescription",
        clinic=filename,
        issued_on=datetime.now(timezone.utc).date().isoformat(),
        parsed_items=parsed,
        unmatched_items=unmatched,
        warnings=warnings,
        availability=availability,
    )


@router.get("/geo/resolve")
def resolve_area(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    try:
        return resolve_area_query(db, q)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/medicines/{medicine_id}/substitutes")
def get_medicine_substitutes(
    medicine_id: str,
    lat: float = Query(default=19.2403, ge=-90, le=90),
    lng: float = Query(default=73.1305, ge=-180, le=180),
    radius_km: float = Query(default=8.0, gt=0, le=50),
    db: Session = Depends(get_db),
):
    original = db.get(MedicineMaster, medicine_id)
    if not original:
        raise HTTPException(status_code=404, detail="Medicine not found")
    orig_out = MedicineOut.model_validate(original).model_dump()
    if original.restricted_substitution:
        return {"original": orig_out, "restricted": True, "options": []}

    candidates = (
        db.query(MedicineMaster)
        .filter(
            MedicineMaster.id != original.id,
            MedicineMaster.salt_composition_canonical == original.salt_composition_canonical,
            MedicineMaster.strength == original.strength,
            MedicineMaster.dosage_form == original.dosage_form,
            MedicineMaster.restricted_substitution == False,  # noqa: E712
        )
        .all()
    )
    nearby = find_nearby_pharmacies(db, lat, lng, radius_km)
    options = []
    for cand in candidates:
        in_stock_count = 0
        nearest_km: float | None = None
        for row in nearby:
            ph = db.get(Pharmacy, row["id"])
            if not ph:
                continue
            avail = availability_for_item(db, ph, cand.id)
            if avail["status"] in ("IN_STOCK", "LOW_STOCK"):
                in_stock_count += 1
                dkm = round(float(row["distance_km"]), 2)
                if nearest_km is None or dkm < nearest_km:
                    nearest_km = dkm
        options.append(
            {
                "medicine": MedicineOut.model_validate(cand).model_dump(),
                "nearby_in_stock": in_stock_count,
                "nearest_km": nearest_km,
            }
        )
    options.sort(key=lambda o: (-o["nearby_in_stock"], o["nearest_km"] if o["nearest_km"] is not None else 9999.0))
    return {"original": orig_out, "restricted": False, "options": options}


@router.post("/analytics/substitutes")
def log_substitute_analytics(payload: SubstituteAnalyticsRequest, db: Session = Depends(get_db)):
    log_audit(
        db,
        actor_type="PATIENT",
        actor_id=payload.anon_id,
        action=f"SUBSTITUTE_{payload.action.upper()}",
        entity_type="medicine",
        entity_id=payload.medicine_id,
        payload={"action": payload.action},
    )
    db.commit()
    return {"ok": True}


@router.post("/search", response_model=SearchResponse)
def search_medicines(payload: SearchRequest, db: Session = Depends(get_db)):
    return _execute_medicine_search(db, payload)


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
    log_audit(
        db,
        actor_type="PATIENT",
        actor_id=payload.anon_id,
        action="FEEDBACK_SUBMITTED",
        entity_type="feedback",
        entity_id=fb.id,
        pharmacy_id=payload.pharmacy_id,
        payload={"medicine_id": payload.medicine_id, "available": payload.available},
    )
    db.commit()
    db.refresh(fb)
    return FeedbackResponse(id=fb.id, accepted=True)
