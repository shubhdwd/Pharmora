from typing import Optional

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_pharmacy
from app.core.database import get_db
from app.models.base import Pharmacy
from app.schemas.alert import (
    AlertCreate,
    AlertResponse,
    AlertRiskLevel,
    AlertStatus,
    AlertTransitionNote,
    AlertType,
)
from app.schemas.common import PaginatedResponse
from app.services import alert_service

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=PaginatedResponse[AlertResponse])
def list_alerts_endpoint(
    alert_type: Optional[AlertType] = Query(default=None),
    risk_level: Optional[AlertRiskLevel] = Query(default=None),
    status_filter: Optional[AlertStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AlertResponse]:
    items, total = alert_service.list_alerts(
        db,
        pharmacy_id=pharmacy.id,
        alert_type=alert_type,
        risk_level=risk_level,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[AlertResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{alert_id}", response_model=AlertResponse)
def get_alert_endpoint(
    alert_id: str,
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> AlertResponse:
    alert = alert_service.get_alert(db, pharmacy_id=pharmacy.id, alert_id=alert_id)
    return AlertResponse.model_validate(alert)


@router.post("", response_model=AlertResponse, status_code=status.HTTP_201_CREATED)
def create_alert_endpoint(
    payload: AlertCreate,
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> AlertResponse:
    alert = alert_service.create_alert(db, pharmacy_id=pharmacy.id, payload=payload)
    return AlertResponse.model_validate(alert)


@router.patch("/{alert_id}/acknowledge", response_model=AlertResponse)
def acknowledge_alert_endpoint(
    alert_id: str,
    body: Optional[AlertTransitionNote] = Body(default=None),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> AlertResponse:
    note = body.reason if body else None
    alert = alert_service.acknowledge_alert(
        db, pharmacy_id=pharmacy.id, alert_id=alert_id, note=note
    )
    return AlertResponse.model_validate(alert)


@router.patch("/{alert_id}/dismiss", response_model=AlertResponse)
def dismiss_alert_endpoint(
    alert_id: str,
    body: Optional[AlertTransitionNote] = Body(default=None),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> AlertResponse:
    note = body.reason if body else None
    alert = alert_service.dismiss_alert(
        db, pharmacy_id=pharmacy.id, alert_id=alert_id, note=note
    )
    return AlertResponse.model_validate(alert)


@router.patch("/{alert_id}/resolve", response_model=AlertResponse)
def resolve_alert_endpoint(
    alert_id: str,
    body: Optional[AlertTransitionNote] = Body(default=None),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> AlertResponse:
    note = body.reason if body else None
    alert = alert_service.resolve_alert(
        db, pharmacy_id=pharmacy.id, alert_id=alert_id, note=note
    )
    return AlertResponse.model_validate(alert)
