from datetime import date
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.models.alert import Alert
from app.models.base import MedicineMaster, Pharmacy, StockBatch, utcnow
from app.models.surplus import SurplusListing, SurplusRequest
from app.schemas.surplus import (
    SurplusListingCreate,
    SurplusListingResponse,
    SurplusListingStatus,
    SurplusListingUpdate,
    SurplusRequestCreate,
    SurplusRequestStatus,
    SurplusRequestUpdate,
    SurplusShortageMatch,
)
from app.services.audit_service import record_audit_log
from app.services.search import find_nearby_pharmacies


def create_surplus_listing(
    db: Session, *, pharmacy_id: str, payload: SurplusListingCreate
) -> SurplusListing:
    medicine = db.get(MedicineMaster, payload.medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine {payload.medicine_id} not found.")

    batch = db.get(StockBatch, payload.batch_id)
    if batch is None or batch.pharmacy_id != pharmacy_id:
        raise NotFoundError(f"Stock batch {payload.batch_id} not found for pharmacy.")
    if batch.medicine_id != payload.medicine_id:
        raise AppError("Batch does not belong to the specified medicine.")
    if batch.is_quarantined:
        raise AppError("Quarantined batch cannot be listed as surplus.")
    if payload.available_quantity > batch.quantity:
        raise AppError("Surplus quantity cannot exceed batch available quantity.")

    already_listed = int(
        db.scalar(
            select(func.coalesce(func.sum(SurplusListing.available_quantity), 0)).where(
                SurplusListing.batch_id == payload.batch_id,
                SurplusListing.status.in_(
                    [
                        SurplusListingStatus.available.value,
                        SurplusListingStatus.partially_claimed.value,
                    ]
                ),
            )
        )
        or 0
    )
    if already_listed + payload.available_quantity > batch.quantity:
        raise AppError(
            f"Total listed surplus ({already_listed + payload.available_quantity}) exceeds batch quantity ({batch.quantity})."
        )

    expiry_date = payload.expiry_date or batch.expiry_date
    if expiry_date is None:
        raise AppError("Expiry date is required when the stock batch has no expiry_date.")
    if expiry_date < date.today():
        raise AppError("Expired stock batch cannot be listed as surplus.")

    listing = SurplusListing(
        pharmacy_id=pharmacy_id,
        medicine_id=payload.medicine_id,
        batch_id=payload.batch_id,
        available_quantity=payload.available_quantity,
        expiry_date=expiry_date,
        status=SurplusListingStatus.available.value,
        price_mode=payload.price_mode or "at_cost",
        notes=payload.notes,
    )
    db.add(listing)
    db.flush()

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action="surplus.listing_created",
        entity_type="surplus_listing",
        entity_id=listing.id,
        details={
            "medicine_id": listing.medicine_id,
            "batch_id": listing.batch_id,
            "available_quantity": listing.available_quantity,
        },
    )
    db.commit()
    db.refresh(listing)
    return listing


def list_own_surplus(
    db: Session,
    *,
    pharmacy_id: str,
    status_filter: Optional[SurplusListingStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[SurplusListing], int]:
    stmt = select(SurplusListing).where(SurplusListing.pharmacy_id == pharmacy_id)
    count_stmt = (
        select(func.count())
        .select_from(SurplusListing)
        .where(SurplusListing.pharmacy_id == pharmacy_id)
    )
    if status_filter is not None:
        stmt = stmt.where(SurplusListing.status == status_filter.value)
        count_stmt = count_stmt.where(SurplusListing.status == status_filter.value)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(SurplusListing.created_at.desc(), SurplusListing.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return items, total


def list_nearby_surplus(
    db: Session,
    *,
    pharmacy: Pharmacy,
    medicine_id: Optional[str] = None,
    radius_km: Optional[float] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[SurplusListingResponse], int]:
    """Find nearby surplus listings from other pharmacies using Dev 1 PostGIS/Haversine search."""
    settings = get_settings()
    radius = radius_km if radius_km is not None else settings.default_surplus_radius_km

    active_statuses = [
        SurplusListingStatus.available.value,
        SurplusListingStatus.partially_claimed.value,
    ]

    if pharmacy.lat is not None and pharmacy.lng is not None:
        nearby_rows = find_nearby_pharmacies(db, pharmacy.lat, pharmacy.lng, radius)
        dist_by_pid = {
            row["id"]: round(float(row["distance_km"]), 2)
            for row in nearby_rows
            if row["id"] != pharmacy.id
        }
        if not dist_by_pid:
            return [], 0

        stmt = select(SurplusListing).where(
            SurplusListing.pharmacy_id.in_(list(dist_by_pid.keys())),
            SurplusListing.status.in_(active_statuses),
            SurplusListing.available_quantity > 0,
            SurplusListing.expiry_date >= date.today(),
        )
        if medicine_id is not None:
            stmt = stmt.where(SurplusListing.medicine_id == medicine_id)

        own_shortages = {
            a.medicine_id: a.risk_level
            for a in db.scalars(
                select(Alert).where(
                    Alert.pharmacy_id == pharmacy.id,
                    Alert.alert_type == "shortage",
                    Alert.status.in_(["open", "acknowledged"]),
                )
            ).all()
        }
        urgency_map = {"high": 3.0, "medium": 2.0, "low": 1.2}

        matched: list[SurplusListingResponse] = []
        for listing in db.scalars(stmt).all():
            item = SurplusListingResponse.model_validate(listing)
            dist = dist_by_pid.get(listing.pharmacy_id)
            item.distance_km = dist
            urg = urgency_map.get(own_shortages.get(listing.medicine_id, ""), 1.0)
            item.match_score = round(urg / (1.0 + (dist if dist is not None else 10.0)), 4)
            matched.append(item)

        matched.sort(
            key=lambda x: (
                -(x.match_score or 0.0),
                x.distance_km if x.distance_km is not None else 9999.0,
                x.id,
            )
        )
        return matched[offset : offset + limit], len(matched)

    # Fallback when coordinates are absent: match by area_cell
    stmt = (
        select(SurplusListing, Pharmacy)
        .join(Pharmacy, SurplusListing.pharmacy_id == Pharmacy.id)
        .where(
            SurplusListing.pharmacy_id != pharmacy.id,
            SurplusListing.status.in_(active_statuses),
            SurplusListing.available_quantity > 0,
            SurplusListing.expiry_date >= date.today(),
            Pharmacy.is_active.is_(True),
        )
    )
    if medicine_id is not None:
        stmt = stmt.where(SurplusListing.medicine_id == medicine_id)

    matched_fallback: list[SurplusListingResponse] = []
    for listing, owner in db.execute(stmt).all():
        if owner.area_cell != pharmacy.area_cell:
            continue
        item = SurplusListingResponse.model_validate(listing)
        item.distance_km = None
        matched_fallback.append(item)

    matched_fallback.sort(key=lambda x: x.id)
    return matched_fallback[offset : offset + limit], len(matched_fallback)


def get_surplus_listing(
    db: Session, *, listing_id: str, viewer_pharmacy_id: Optional[str] = None
) -> SurplusListing:
    listing = db.get(SurplusListing, listing_id)
    if listing is None:
        raise NotFoundError(f"Surplus listing {listing_id} not found.")
    if (
        viewer_pharmacy_id is not None
        and listing.status == SurplusListingStatus.cancelled.value
        and listing.pharmacy_id != viewer_pharmacy_id
    ):
        raise NotFoundError(f"Surplus listing {listing_id} not found.")
    return listing


def update_surplus_listing(
    db: Session,
    *,
    pharmacy_id: str,
    listing_id: str,
    payload: SurplusListingUpdate,
) -> SurplusListing:
    listing = get_surplus_listing(db, listing_id=listing_id)
    if listing.pharmacy_id != pharmacy_id:
        raise ForbiddenError("Only the owning pharmacy can update this surplus listing.")

    if listing.status == SurplusListingStatus.cancelled.value:
        raise ConflictError("Cancelled surplus listing cannot be updated.")

    if payload.available_quantity is not None:
        listing.available_quantity = payload.available_quantity
        if payload.available_quantity == 0 and payload.status is None:
            listing.status = SurplusListingStatus.claimed.value
    if payload.status is not None:
        listing.status = payload.status.value
    if payload.notes is not None:
        listing.notes = payload.notes

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action="surplus.listing_updated",
        entity_type="surplus_listing",
        entity_id=listing.id,
        details={
            "available_quantity": listing.available_quantity,
            "status": listing.status,
        },
    )
    db.commit()
    db.refresh(listing)
    return listing


def request_surplus_listing(
    db: Session,
    *,
    pharmacy_id: str,
    listing_id: str,
    payload: SurplusRequestCreate,
) -> SurplusRequest:
    """Create a surplus request inside a transaction, preventing overselling."""
    stmt = select(SurplusListing).where(SurplusListing.id == listing_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    listing = db.scalar(stmt)
    if listing is None:
        raise NotFoundError(f"Surplus listing {listing_id} not found.")
    if listing.pharmacy_id == pharmacy_id:
        raise AppError("A pharmacy cannot request its own surplus listing.")
    if listing.status not in (
        SurplusListingStatus.available.value,
        SurplusListingStatus.partially_claimed.value,
    ):
        raise ConflictError(f"Surplus listing {listing_id} is not available ({listing.status}).")

    pending_or_accepted = db.scalar(
        select(func.coalesce(func.sum(SurplusRequest.requested_quantity), 0)).where(
            SurplusRequest.listing_id == listing_id,
            SurplusRequest.status.in_(
                [SurplusRequestStatus.requested.value, SurplusRequestStatus.accepted.value]
            ),
        )
    ) or 0

    remaining_unclaimed = listing.available_quantity - int(pending_or_accepted)
    if payload.requested_quantity > remaining_unclaimed:
        raise ConflictError(
            f"Requested quantity ({payload.requested_quantity}) exceeds remaining available quantity ({max(0, remaining_unclaimed)})."
        )

    req = SurplusRequest(
        listing_id=listing_id,
        requesting_pharmacy_id=pharmacy_id,
        requested_quantity=payload.requested_quantity,
        status=SurplusRequestStatus.requested.value,
        note=payload.note,
    )
    db.add(req)
    db.flush()

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action="surplus.request_created",
        entity_type="surplus_request",
        entity_id=req.id,
        details={
            "listing_id": listing_id,
            "requested_quantity": payload.requested_quantity,
        },
    )
    db.commit()
    db.refresh(req)
    return req


def find_shortage_matches(
    db: Session,
    *,
    pharmacy: Pharmacy,
    listing_id: str,
    radius_km: Optional[float] = None,
) -> list[SurplusShortageMatch]:
    """Discover nearby pharmacies with active shortage alerts for a surplus listing's medicine."""
    listing = get_surplus_listing(db, listing_id=listing_id, viewer_pharmacy_id=pharmacy.id)
    if listing.pharmacy_id != pharmacy.id:
        raise ForbiddenError("Only the listing owner can view shortage matches.")

    settings = get_settings()
    radius = radius_km if radius_km is not None else settings.default_surplus_radius_km
    urgency_map = {"high": 3.0, "medium": 2.0, "low": 1.2}

    dist_by_pid: dict[str, float] = {}
    name_by_pid: dict[str, str] = {}
    if pharmacy.lat is not None and pharmacy.lng is not None:
        for row in find_nearby_pharmacies(db, pharmacy.lat, pharmacy.lng, radius):
            if row["id"] != pharmacy.id:
                dist_by_pid[row["id"]] = round(float(row["distance_km"]), 2)
                name_by_pid[row["id"]] = str(row["name"])
    else:
        for p in db.scalars(select(Pharmacy).where(Pharmacy.is_active.is_(True), Pharmacy.id != pharmacy.id)).all():
            if p.area_cell == pharmacy.area_cell:
                dist_by_pid[p.id] = 0.0
                name_by_pid[p.id] = p.name

    if not dist_by_pid:
        return []

    alerts = list(
        db.scalars(
            select(Alert).where(
                Alert.pharmacy_id.in_(list(dist_by_pid.keys())),
                Alert.medicine_id == listing.medicine_id,
                Alert.alert_type == "shortage",
                Alert.status.in_(["open", "acknowledged"]),
            )
        ).all()
    )

    matches: list[SurplusShortageMatch] = []
    for a in alerts:
        dist = dist_by_pid.get(a.pharmacy_id)
        urg = urgency_map.get(a.risk_level, 1.0)
        score = round(urg / (1.0 + (dist if dist is not None else 5.0)), 4)
        matches.append(
            SurplusShortageMatch(
                pharmacy_id=a.pharmacy_id,
                pharmacy_name=name_by_pid.get(a.pharmacy_id, a.pharmacy_id),
                distance_km=dist,
                shortage_risk=a.risk_level,
                match_score=score,
                reason=a.reason,
            )
        )
    matches.sort(key=lambda m: (-m.match_score, m.distance_km if m.distance_km is not None else 9999.0))
    return matches


def list_surplus_requests(
    db: Session,
    *,
    pharmacy_id: str,
    status_filter: Optional[SurplusRequestStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[SurplusRequest], int]:
    """List surplus requests where the pharmacy is either the requester or listing owner."""
    stmt = (
        select(SurplusRequest)
        .join(SurplusListing, SurplusRequest.listing_id == SurplusListing.id)
        .where(
            or_(
                SurplusRequest.requesting_pharmacy_id == pharmacy_id,
                SurplusListing.pharmacy_id == pharmacy_id,
            )
        )
    )
    count_stmt = (
        select(func.count())
        .select_from(SurplusRequest)
        .join(SurplusListing, SurplusRequest.listing_id == SurplusListing.id)
        .where(
            or_(
                SurplusRequest.requesting_pharmacy_id == pharmacy_id,
                SurplusListing.pharmacy_id == pharmacy_id,
            )
        )
    )
    if status_filter is not None:
        stmt = stmt.where(SurplusRequest.status == status_filter.value)
        count_stmt = count_stmt.where(SurplusRequest.status == status_filter.value)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(SurplusRequest.created_at.desc(), SurplusRequest.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return items, total


def update_surplus_request(
    db: Session,
    *,
    pharmacy_id: str,
    request_id: str,
    payload: SurplusRequestUpdate,
) -> SurplusRequest:
    req_stmt = select(SurplusRequest).where(SurplusRequest.id == request_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        req_stmt = req_stmt.with_for_update()

    req = db.scalar(req_stmt)
    if req is None:
        raise NotFoundError(f"Surplus request {request_id} not found.")

    listing_stmt = select(SurplusListing).where(SurplusListing.id == req.listing_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        listing_stmt = listing_stmt.with_for_update()
    listing = db.scalar(listing_stmt)
    if listing is None:
        raise NotFoundError("Associated surplus listing not found.")

    is_owner = listing.pharmacy_id == pharmacy_id
    is_requester = req.requesting_pharmacy_id == pharmacy_id
    if not (is_owner or is_requester):
        raise ForbiddenError("Not authorized to update this surplus request.")

    target = payload.status
    current = req.status
    now = utcnow()

    if target in (SurplusRequestStatus.accepted, SurplusRequestStatus.declined):
        if not is_owner:
            raise ForbiddenError("Only the listing owner can accept or decline a request.")
        if current != SurplusRequestStatus.requested.value:
            raise ConflictError(f"Request is already {current}.")
        if target == SurplusRequestStatus.accepted and req.requested_quantity > listing.available_quantity:
            raise ConflictError("Insufficient remaining surplus quantity to accept.")
        req.status = target.value
        req.responded_at = now
    elif target == SurplusRequestStatus.completed:
        if not is_owner:
            raise ForbiddenError("Only the listing owner can mark a request completed.")
        if current != SurplusRequestStatus.accepted.value:
            raise ConflictError("Only accepted requests can be marked completed.")
        if req.requested_quantity > listing.available_quantity:
            raise ConflictError("Insufficient surplus quantity to complete.")
        listing.available_quantity -= req.requested_quantity
        listing.status = (
            SurplusListingStatus.claimed.value
            if listing.available_quantity == 0
            else SurplusListingStatus.partially_claimed.value
        )
        req.status = SurplusRequestStatus.completed.value
        req.completed_at = now
    elif target == SurplusRequestStatus.cancelled:
        if not is_requester:
            raise ForbiddenError("Only the requesting pharmacy can cancel its request.")
        if current not in (
            SurplusRequestStatus.requested.value,
            SurplusRequestStatus.accepted.value,
        ):
            raise ConflictError(f"Cannot cancel request in status {current}.")
        req.status = SurplusRequestStatus.cancelled.value
    else:
        raise AppError(f"Invalid target status {target.value}.")

    if payload.note is not None:
        req.note = payload.note

    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        action=f"surplus.request_{req.status}",
        entity_type="surplus_request",
        entity_id=req.id,
        details={
            "listing_id": listing.id,
            "previous_status": current,
            "new_status": req.status,
            "requested_quantity": req.requested_quantity,
            "listing_remaining_quantity": listing.available_quantity,
        },
    )
    db.commit()
    db.refresh(req)
    return req


def find_shortage_matches(
    db: Session,
    *,
    pharmacy: Pharmacy,
    listing_id: str,
    radius_km: Optional[float] = None,
) -> list[SurplusShortageMatch]:
    """Discover nearby pharmacies with active shortage alerts for a surplus listing's medicine."""
    listing = get_surplus_listing(db, listing_id=listing_id, viewer_pharmacy_id=pharmacy.id)
    if listing.pharmacy_id != pharmacy.id:
        raise ForbiddenError("Only the listing owner can view shortage matches.")

    settings = get_settings()
    radius = radius_km if radius_km is not None else settings.default_surplus_radius_km
    urgency_map = {"high": 3.0, "medium": 2.0, "low": 1.2}

    dist_by_pid: dict[str, float] = {}
    name_by_pid: dict[str, str] = {}
    if pharmacy.lat is not None and pharmacy.lng is not None:
        for row in find_nearby_pharmacies(db, pharmacy.lat, pharmacy.lng, radius):
            if row["id"] != pharmacy.id:
                dist_by_pid[row["id"]] = round(float(row["distance_km"]), 2)
                name_by_pid[row["id"]] = str(row["name"])
    else:
        for p in db.scalars(select(Pharmacy).where(Pharmacy.is_active.is_(True), Pharmacy.id != pharmacy.id)).all():
            if p.area_cell == pharmacy.area_cell:
                dist_by_pid[p.id] = 0.0
                name_by_pid[p.id] = p.name

    if not dist_by_pid:
        return []

    alerts = list(
        db.scalars(
            select(Alert).where(
                Alert.pharmacy_id.in_(list(dist_by_pid.keys())),
                Alert.medicine_id == listing.medicine_id,
                Alert.alert_type == "shortage",
                Alert.status.in_(["open", "acknowledged"]),
            )
        ).all()
    )

    matches: list[SurplusShortageMatch] = []
    for a in alerts:
        dist = dist_by_pid.get(a.pharmacy_id)
        urg = urgency_map.get(a.risk_level, 1.0)
        score = round(urg / (1.0 + (dist if dist is not None else 5.0)), 4)
        matches.append(
            SurplusShortageMatch(
                pharmacy_id=a.pharmacy_id,
                pharmacy_name=name_by_pid.get(a.pharmacy_id, a.pharmacy_id),
                distance_km=dist,
                shortage_risk=a.risk_level,
                match_score=score,
                reason=a.reason,
            )
        )
    matches.sort(key=lambda m: (-m.match_score, m.distance_km if m.distance_km is not None else 9999.0))
    return matches
