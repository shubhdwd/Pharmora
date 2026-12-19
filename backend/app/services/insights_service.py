from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models.base import MedicineMaster, Pharmacy, SearchEvent, StockBatch
from app.schemas.insights import (
    AreaDemandInsight,
    DailyDemandTrendPoint,
    InsightsSummaryResponse,
    MedicineUnmetDemandDetail,
    UnmetDemandItem,
)
from app.services.inventory_service import get_pharmacy_free_stock


def _is_available_in_area(db: Session, *, medicine_id: str, area_cell: str) -> bool:
    today = date.today()
    rows = db.execute(
        select(Pharmacy.id, Pharmacy.lat, Pharmacy.lng, Pharmacy.pincode, Pharmacy.city)
        .join(StockBatch, StockBatch.pharmacy_id == Pharmacy.id)
        .where(
            StockBatch.medicine_id == medicine_id,
            Pharmacy.is_active.is_(True),
            StockBatch.is_quarantined.is_(False),
            or_(StockBatch.expiry_date.is_(None), StockBatch.expiry_date >= today),
            StockBatch.quantity > 0,
        )
        .distinct()
    ).all()
    for ph_id, lat, lng, pincode, city in rows:
        cell = f"{lat:.2f}:{lng:.2f}" if lat is not None and lng is not None else None
        if area_cell in (cell, pincode, city):
            if get_pharmacy_free_stock(db, pharmacy_id=ph_id, medicine_id=medicine_id) > 0:
                return True
    return False


def get_unmet_demand_list(
    db: Session,
    *,
    area_code: Optional[str] = None,
    days: int = 30,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[UnmetDemandItem], int]:
    """Return aggregated unmet-demand metrics meeting the >=3 search privacy threshold."""
    settings = get_settings()
    threshold = settings.insights_min_search_threshold
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)

    unsuccessful_expr = func.sum(
        case((SearchEvent.found.is_(False), 1), else_=0)
    ).label("unsuccessful_searches")
    total_expr = func.count(SearchEvent.id).label("total_searches")

    stmt = (
        select(
            SearchEvent.medicine_id,
            MedicineMaster.brand_name.label("medicine_name"),
            SearchEvent.area_cell,
            unsuccessful_expr,
            total_expr,
        )
        .join(MedicineMaster, SearchEvent.medicine_id == MedicineMaster.id)
        .where(
            SearchEvent.medicine_id.is_not(None),
            SearchEvent.created_at >= since,
        )
    )
    if area_code is not None:
        stmt = stmt.where(SearchEvent.area_cell == area_code)

    stmt = (
        stmt.group_by(SearchEvent.medicine_id, MedicineMaster.brand_name, SearchEvent.area_cell)
        .having(unsuccessful_expr >= threshold)
        .order_by(unsuccessful_expr.desc(), total_expr.desc())
    )

    rows = db.execute(stmt).all()
    total = len(rows)
    paged = rows[offset : offset + limit]

    items: list[UnmetDemandItem] = []
    for row in paged:
        unsuccessful = int(row.unsuccessful_searches or 0)
        tot = int(row.total_searches or 0)
        items.append(
            UnmetDemandItem(
                medicine_id=row.medicine_id,
                medicine_name=row.medicine_name,
                area_code=row.area_cell,
                unsuccessful_searches=unsuccessful,
                total_searches=tot,
                unmet_ratio=round(unsuccessful / tot, 3) if tot > 0 else 0.0,
                currently_available_in_area=_is_available_in_area(
                    db, medicine_id=row.medicine_id, area_cell=row.area_cell
                ),
            )
        )
    return items, total


def get_medicine_unmet_demand(
    db: Session,
    *,
    medicine_id: str,
    area_code: Optional[str] = None,
    days: int = 30,
) -> MedicineUnmetDemandDetail:
    medicine = db.get(MedicineMaster, medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine {medicine_id} not found.")

    settings = get_settings()
    threshold = settings.insights_min_search_threshold
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)

    base_filters = [
        SearchEvent.medicine_id == medicine_id,
        SearchEvent.created_at >= since,
    ]
    if area_code is not None:
        base_filters.append(SearchEvent.area_cell == area_code)

    unsuccessful_expr = func.sum(
        case((SearchEvent.found.is_(False), 1), else_=0)
    ).label("unsuccessful_searches")
    total_expr = func.count(SearchEvent.id).label("total_searches")

    area_rows = db.execute(
        select(SearchEvent.area_cell, unsuccessful_expr, total_expr)
        .where(*base_filters)
        .group_by(SearchEvent.area_cell)
        .having(unsuccessful_expr >= threshold)
        .order_by(unsuccessful_expr.desc())
    ).all()

    day_col = func.date(SearchEvent.created_at).label("search_day")
    trend_rows = db.execute(
        select(day_col, unsuccessful_expr, total_expr)
        .where(*base_filters)
        .group_by(day_col)
        .having(total_expr >= threshold)
        .order_by(day_col.asc())
    ).all()

    totals_row = db.execute(
        select(unsuccessful_expr, total_expr).where(*base_filters)
    ).one()
    raw_unsuccessful = int(totals_row.unsuccessful_searches or 0)
    raw_total = int(totals_row.total_searches or 0)

    if raw_total < threshold:
        raw_unsuccessful = 0
        raw_total = 0

    return MedicineUnmetDemandDetail(
        medicine_id=medicine.id,
        medicine_name=medicine.brand_name,
        privacy_threshold=threshold,
        total_unsuccessful_searches=raw_unsuccessful,
        total_searches=raw_total,
        area_breakdown=[
            AreaDemandInsight(
                area_code=r.area_cell,
                unsuccessful_searches=int(r.unsuccessful_searches or 0),
                total_searches=int(r.total_searches or 0),
            )
            for r in area_rows
        ],
        daily_trend=[
            DailyDemandTrendPoint(
                date=date.fromisoformat(str(r.search_day)),
                unsuccessful_searches=int(r.unsuccessful_searches or 0),
                total_searches=int(r.total_searches or 0),
            )
            for r in trend_rows
        ],
    )


def get_insights_summary(
    db: Session,
    *,
    area_code: str,
    days: int = 30,
) -> InsightsSummaryResponse:
    settings = get_settings()
    items, total = get_unmet_demand_list(
        db, area_code=area_code, days=days, limit=10, offset=0
    )
    total_unsuccessful = sum(i.unsuccessful_searches for i in items)
    return InsightsSummaryResponse(
        area_code=area_code,
        window_days=days,
        privacy_threshold=settings.insights_min_search_threshold,
        qualifying_medicines_count=total,
        total_unsuccessful_searches=total_unsuccessful,
        top_unmet_medicines=items,
    )
