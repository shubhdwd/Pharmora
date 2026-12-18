from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.auth import get_current_pharmacy
from app.core.database import get_db
from app.models.base import MedicineMaster, Pharmacy
from app.services.forecast_service import (
    compute_area_map,
    compute_dashboard_overview,
    compute_forecast_list,
    compute_medicine_forecast_detail,
)

router = APIRouter(tags=["Dashboard & Forecasts"])


@router.get("/forecasts")
def list_forecasts_endpoint(
    horizon: int = Query(default=7, ge=1, le=90),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
):
    return compute_forecast_list(db, pharmacy=pharmacy, horizon=30 if horizon >= 30 else 7)


@router.get("/forecasts/{medicine_id}")
def get_forecast_detail_endpoint(
    medicine_id: str,
    horizon: int = Query(default=7, ge=1, le=90),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
):
    medicine = db.get(MedicineMaster, medicine_id)
    if not medicine:
        raise HTTPException(status_code=404, detail=f"Medicine {medicine_id} not found.")
    return compute_medicine_forecast_detail(
        db, pharmacy=pharmacy, medicine=medicine, horizon=30 if horizon >= 30 else 7
    )


@router.get("/dashboard/overview")
def get_dashboard_overview_endpoint(
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
):
    return compute_dashboard_overview(db, pharmacy=pharmacy)


@router.get("/dashboard/area-map")
def get_area_map_endpoint(
    medicine_id: Optional[str] = Query(default=None),
    radius_km: float = Query(default=8.0, gt=0.0, le=50.0),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
):
    return compute_area_map(
        db,
        pharmacy=pharmacy,
        medicine_id=medicine_id,
        radius_km=radius_km,
    )
