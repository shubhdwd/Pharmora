from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import get_current_pharmacy
from app.core.database import get_db
from app.models.base import Feedback, Pharmacy
from app.schemas.common import PaginatedResponse
from app.schemas.insights import (
    InsightsSummaryResponse,
    MedicineUnmetDemandDetail,
    UnmetDemandItem,
)
from app.services import insights_service

router = APIRouter(prefix="/insights", tags=["Unmet-Demand Insights"])


@router.get("/unmet-demand", response_model=PaginatedResponse[UnmetDemandItem])
def list_unmet_demand_endpoint(
    area_code: Optional[str] = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UnmetDemandItem]:
    target_area = area_code if area_code is not None else pharmacy.area_cell
    items, total = insights_service.get_unmet_demand_list(
        db,
        area_code=target_area,
        days=days,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/unmet-demand/{medicine_id}", response_model=MedicineUnmetDemandDetail)
def medicine_unmet_demand_endpoint(
    medicine_id: str,
    area_code: Optional[str] = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    _pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> MedicineUnmetDemandDetail:
    return insights_service.get_medicine_unmet_demand(
        db,
        medicine_id=medicine_id,
        area_code=area_code,
        days=days,
    )


@router.get("/summary", response_model=InsightsSummaryResponse)
def insights_summary_endpoint(
    area_code: Optional[str] = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> InsightsSummaryResponse:
    target_area = area_code if area_code is not None else pharmacy.area_cell
    return insights_service.get_insights_summary(
        db,
        area_code=target_area,
        days=days,
    )


@router.get("/feedback-stats")
def feedback_stats_endpoint(
    days: int = Query(default=30, ge=1, le=365),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Return aggregated patient availability feedback counts for this pharmacy."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.execute(
        select(Feedback.available, func.count())
        .where(Feedback.pharmacy_id == pharmacy.id, Feedback.reported_at >= since)
        .group_by(Feedback.available)
    ).all()
    counts = {bool(avail): int(cnt or 0) for avail, cnt in rows}
    return {"yes": counts.get(True, 0), "no": counts.get(False, 0), "partly": 0}
