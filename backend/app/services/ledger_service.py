from typing import Optional
from sqlalchemy.orm import Session

from app.models.base import StockTransaction


def record_stock_transaction(
    db: Session,
    *,
    pharmacy_id: str,
    medicine_id: str,
    stock_batch_id: Optional[str],
    transaction_type: str,
    quantity_delta: int,
    balance_after: int,
    reference_id: Optional[str] = None,
    notes: Optional[str] = None,
) -> StockTransaction:
    """Append an auditable inventory movement record inside the caller's transaction."""
    tx = StockTransaction(
        pharmacy_id=pharmacy_id,
        medicine_id=medicine_id,
        stock_batch_id=stock_batch_id,
        transaction_type=transaction_type,
        quantity_delta=quantity_delta,
        balance_after=balance_after,
        reference_id=reference_id,
        notes=notes,
    )
    db.add(tx)
    return tx
