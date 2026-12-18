from typing import Optional

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_pharmacy
from app.core.database import get_db
from app.models.base import Pharmacy
from app.schemas.common import PaginatedResponse
from app.schemas.reorder import (
    ReorderDecisionRequest,
    ReorderGenerateRequest,
    ReorderStatus,
    ReorderSuggestionResponse,
)
from app.services import reorder_service

router = APIRouter(prefix="/reorder", tags=["Reorder"])


@router.get("", response_model=PaginatedResponse[ReorderSuggestionResponse])
def list_reorder_endpoint(
    status_filter: Optional[ReorderStatus] = Query(default=None, alias="status"),
    medicine_id: Optional[str] = Query(default=None, min_length=1, max_length=36),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ReorderSuggestionResponse]:
    items, total = reorder_service.list_reorder_suggestions(
        db,
        pharmacy_id=pharmacy.id,
        status_filter=status_filter,
        medicine_id=medicine_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[ReorderSuggestionResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{suggestion_id}", response_model=ReorderSuggestionResponse)
def get_reorder_endpoint(
    suggestion_id: str,
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> ReorderSuggestionResponse:
    suggestion = reorder_service.get_reorder_suggestion(
        db, pharmacy_id=pharmacy.id, suggestion_id=suggestion_id
    )
    return ReorderSuggestionResponse.model_validate(suggestion)


@router.post("/generate", response_model=ReorderSuggestionResponse, status_code=status.HTTP_201_CREATED)
def generate_reorder_endpoint(
    payload: ReorderGenerateRequest,
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> ReorderSuggestionResponse:
    suggestion = reorder_service.generate_reorder_suggestion(
        db, pharmacy_id=pharmacy.id, payload=payload
    )
    return ReorderSuggestionResponse.model_validate(suggestion)


@router.patch("/{suggestion_id}/accept", response_model=ReorderSuggestionResponse)
def accept_reorder_endpoint(
    suggestion_id: str,
    body: Optional[ReorderDecisionRequest] = Body(default=None),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> ReorderSuggestionResponse:
    note = body.note if body else None
    suggestion = reorder_service.accept_reorder_suggestion(
        db, pharmacy_id=pharmacy.id, suggestion_id=suggestion_id, note=note
    )
    return ReorderSuggestionResponse.model_validate(suggestion)


@router.patch("/{suggestion_id}/reject", response_model=ReorderSuggestionResponse)
def reject_reorder_endpoint(
    suggestion_id: str,
    body: Optional[ReorderDecisionRequest] = Body(default=None),
    pharmacy: Pharmacy = Depends(get_current_pharmacy),
    db: Session = Depends(get_db),
) -> ReorderSuggestionResponse:
    note = body.note if body else None
    suggestion = reorder_service.reject_reorder_suggestion(
        db, pharmacy_id=pharmacy.id, suggestion_id=suggestion_id, note=note
    )
    return ReorderSuggestionResponse.model_validate(suggestion)
