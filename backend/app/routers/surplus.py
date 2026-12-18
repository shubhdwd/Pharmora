from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_pharmacy
from app.core.database import get_db
from app.models.base import Pharmacy
from app.schemas.common import PaginatedResponse
from app.schemas.surplus import (
    SurplusListingCreate,
    SurplusListingResponse,
    SurplusListingStatus,
    SurplusListingUpdate,
    SurplusRequestCreate,
    SurplusRequestResponse,
    SurplusRequestStatus,
    SurplusRequestUpdate,
    SurplusShortageMatch,
)
from app.services import surplus_service

router = APIRouter(prefix="/surplus", tags=["Surplus Sharing"])


@router.post("", response_model=SurplusListingResponse, status_code=status.HTTP_201_CREATED)
def create_surplus_endpoint(
    payload: SurplusListingCreate,
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> SurplusListingResponse:
    listing = surplus_service.create_surplus_listing(
        db, pharmacy_id=pharmacy.id, payload=payload
    )
    return SurplusListingResponse.model_validate(listing)


@router.get("", response_model=PaginatedResponse[SurplusListingResponse])
def list_own_surplus_endpoint(
    status_filter: Optional[SurplusListingStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SurplusListingResponse]:
    items, total = surplus_service.list_own_surplus(
        db,
        pharmacy_id=pharmacy.id,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[SurplusListingResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/nearby", response_model=PaginatedResponse[SurplusListingResponse])
def list_nearby_surplus_endpoint(
    medicine_id: Optional[str] = Query(default=None, min_length=1, max_length=36),
    radius_km: Optional[float] = Query(default=None, gt=0.0, le=100.0),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SurplusListingResponse]:
    items, total = surplus_service.list_nearby_surplus(
        db,
        pharmacy=pharmacy,
        medicine_id=medicine_id,
        radius_km=radius_km,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/requests", response_model=PaginatedResponse[SurplusRequestResponse])
def list_surplus_requests_endpoint(
    status_filter: Optional[SurplusRequestStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SurplusRequestResponse]:
    items, total = surplus_service.list_surplus_requests(
        db,
        pharmacy_id=pharmacy.id,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[SurplusRequestResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch("/requests/{request_id}", response_model=SurplusRequestResponse)
def update_surplus_request_endpoint(
    request_id: str,
    payload: SurplusRequestUpdate,
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> SurplusRequestResponse:
    req = surplus_service.update_surplus_request(
        db, pharmacy_id=pharmacy.id, request_id=request_id, payload=payload
    )
    return SurplusRequestResponse.model_validate(req)


@router.get("/{listing_id}/matches", response_model=list[SurplusShortageMatch])
def get_surplus_matches_endpoint(
    listing_id: str,
    radius_km: Optional[float] = Query(default=None, gt=0.0, le=100.0),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> list[SurplusShortageMatch]:
    return surplus_service.find_shortage_matches(
        db, pharmacy=pharmacy, listing_id=listing_id, radius_km=radius_km
    )


@router.get("/{listing_id}", response_model=SurplusListingResponse)
def get_surplus_listing_endpoint(
    listing_id: str,
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> SurplusListingResponse:
    listing = surplus_service.get_surplus_listing(
        db, listing_id=listing_id, viewer_pharmacy_id=pharmacy.id
    )
    return SurplusListingResponse.model_validate(listing)


@router.patch("/{listing_id}", response_model=SurplusListingResponse)
def update_surplus_listing_endpoint(
    listing_id: str,
    payload: SurplusListingUpdate,
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> SurplusListingResponse:
    listing = surplus_service.update_surplus_listing(
        db, pharmacy_id=pharmacy.id, listing_id=listing_id, payload=payload
    )
    return SurplusListingResponse.model_validate(listing)


@router.post(
    "/{listing_id}/request",
    response_model=SurplusRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_surplus_listing_endpoint(
    listing_id: str,
    payload: SurplusRequestCreate,
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> SurplusRequestResponse:
    req = surplus_service.request_surplus_listing(
        db, pharmacy_id=pharmacy.id, listing_id=listing_id, payload=payload
    )
    return SurplusRequestResponse.model_validate(req)
