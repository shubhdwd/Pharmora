from typing import Optional

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_pharmacy, get_optional_pharmacy
from app.core.database import get_db
from app.models.base import Pharmacy
from app.schemas.common import PaginatedResponse
from app.schemas.reservation import (
    ReservationActionNote,
    ReservationConfirmRequest,
    ReservationCreate,
    ReservationResponse,
    ReservationStatus,
)
from app.services import reservation_service

router = APIRouter(prefix="/reservations", tags=["Reservations"])


@router.post("", response_model=ReservationResponse, status_code=status.HTTP_201_CREATED)
def create_reservation_endpoint(
    payload: ReservationCreate,
    db: Session = Depends(get_db),
) -> ReservationResponse:
    reservation = reservation_service.create_reservation(db, payload=payload)
    return ReservationResponse.model_validate(reservation)


@router.get("", response_model=PaginatedResponse[ReservationResponse])
def list_reservations_endpoint(
    anonymous_patient_id: Optional[str] = Query(default=None),
    status_filter: Optional[ReservationStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    pharmacy: Optional[Pharmacy] = Depends(get_optional_pharmacy),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ReservationResponse]:
    items, total = reservation_service.list_reservations(
        db,
        pharmacy_id=pharmacy.id if pharmacy else None,
        anonymous_patient_id=anonymous_patient_id,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[ReservationResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{reservation_id}", response_model=ReservationResponse)
def get_reservation_endpoint(
    reservation_id: str,
    anonymous_patient_id: Optional[str] = Query(default=None),
    pharmacy: Optional[Pharmacy] = Depends(get_optional_pharmacy),
    db: Session = Depends(get_db),
) -> ReservationResponse:
    reservation = reservation_service.get_reservation(
        db,
        reservation_id=reservation_id,
        pharmacy_id=pharmacy.id if pharmacy else None,
        anonymous_patient_id=anonymous_patient_id,
    )
    return ReservationResponse.model_validate(reservation)


@router.patch("/{reservation_id}/confirm", response_model=ReservationResponse)
def confirm_reservation_endpoint(
    reservation_id: str,
    body: Optional[ReservationConfirmRequest] = Body(default=None),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> ReservationResponse:
    reservation = reservation_service.confirm_reservation(
        db,
        pharmacy_id=pharmacy.id,
        reservation_id=reservation_id,
        hold_hours=body.hold_hours if body else None,
        notes=body.notes if body else None,
    )
    return ReservationResponse.model_validate(reservation)


@router.patch("/{reservation_id}/ready", response_model=ReservationResponse)
def ready_reservation_endpoint(
    reservation_id: str,
    body: Optional[ReservationActionNote] = Body(default=None),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> ReservationResponse:
    reservation = reservation_service.mark_reservation_ready(
        db,
        pharmacy_id=pharmacy.id,
        reservation_id=reservation_id,
        notes=body.notes if body else None,
    )
    return ReservationResponse.model_validate(reservation)


@router.patch("/{reservation_id}/reject", response_model=ReservationResponse)
def reject_reservation_endpoint(
    reservation_id: str,
    body: Optional[ReservationActionNote] = Body(default=None),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> ReservationResponse:
    reservation = reservation_service.reject_reservation(
        db,
        pharmacy_id=pharmacy.id,
        reservation_id=reservation_id,
        notes=body.notes if body else None,
    )
    return ReservationResponse.model_validate(reservation)


@router.patch("/{reservation_id}/cancel", response_model=ReservationResponse)
def cancel_reservation_endpoint(
    reservation_id: str,
    anonymous_patient_id: Optional[str] = Query(default=None),
    body: Optional[ReservationActionNote] = Body(default=None),
    pharmacy: Optional[Pharmacy] = Depends(get_optional_pharmacy),
    db: Session = Depends(get_db),
) -> ReservationResponse:
    reservation = reservation_service.cancel_reservation(
        db,
        reservation_id=reservation_id,
        pharmacy_id=pharmacy.id if pharmacy else None,
        anonymous_patient_id=anonymous_patient_id,
        notes=body.notes if body else None,
    )
    return ReservationResponse.model_validate(reservation)


@router.patch("/{reservation_id}/fulfill", response_model=ReservationResponse)
def fulfill_reservation_endpoint(
    reservation_id: str,
    body: Optional[ReservationActionNote] = Body(default=None),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> ReservationResponse:
    reservation = reservation_service.fulfill_reservation(
        db,
        pharmacy_id=pharmacy.id,
        reservation_id=reservation_id,
        notes=body.notes if body else None,
    )
    return ReservationResponse.model_validate(reservation)
