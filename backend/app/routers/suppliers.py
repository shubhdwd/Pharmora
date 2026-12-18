from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.auth import get_current_pharmacy
from app.core.database import get_db
from app.models.base import Pharmacy, Supplier
from app.schemas.common import PaginatedResponse
from app.schemas.supplier import SupplierCreate, SupplierResponse
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
def create_supplier_endpoint(
    payload: SupplierCreate,
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    supplier = Supplier(
        pharmacy_id=pharmacy.id,
        name=payload.name.strip(),
        contact_email=payload.contact_email,
        phone=payload.phone,
        lead_time_days=payload.lead_time_days,
        min_order_quantity=payload.min_order_quantity,
        is_active=True,
    )
    db.add(supplier)
    db.flush()
    record_audit_log(
        db,
        pharmacy_id=pharmacy.id,
        action="supplier.created",
        entity_type="supplier",
        entity_id=supplier.id,
        details={"name": supplier.name, "lead_time_days": supplier.lead_time_days},
    )
    db.commit()
    db.refresh(supplier)
    return SupplierResponse.model_validate(supplier)


@router.get("", response_model=PaginatedResponse[SupplierResponse])
def list_suppliers_endpoint(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SupplierResponse]:
    stmt = select(Supplier).where(
        Supplier.is_active.is_(True),
        or_(Supplier.pharmacy_id == pharmacy.id, Supplier.pharmacy_id.is_(None)),
    )
    count_stmt = (
        select(func.count())
        .select_from(Supplier)
        .where(
            Supplier.is_active.is_(True),
            or_(Supplier.pharmacy_id == pharmacy.id, Supplier.pharmacy_id.is_(None)),
        )
    )
    total = int(db.scalar(count_stmt) or 0)
    items = list(
        db.scalars(
            stmt.order_by(Supplier.name.asc()).offset(offset).limit(limit)
        ).all()
    )
    return PaginatedResponse(
        items=[SupplierResponse.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )
