from __future__ import annotations

import csv
from datetime import date, datetime, timezone
import hashlib
import io
from typing import Iterable, Optional

from fastapi import HTTPException

from app.schemas.ingest import DailySaleIn, IngestBatchRequest, IngestRow


def _parse_date_flexible(raw: object) -> Optional[date]:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    s = str(raw).strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    if len(s) == 7 and "/" in s:
        try:
            return datetime.strptime("01/" + s, "%d/%m/%Y").date()
        except ValueError:
            pass
    return None


def _pick_col(col_map: dict[str, str], candidates: tuple[str, ...]) -> Optional[str]:
    for c in candidates:
        if c in col_map:
            return col_map[c]
    return None


def _is_xlsx_upload(data: bytes, source_file: Optional[str]) -> bool:
    name = (source_file or "").lower()
    return name.endswith((".xlsx", ".xlsm")) or data[:4] == b"PK\x03\x04"


def _read_excel_rows(data: bytes) -> tuple[list[str], list[dict[str, object]]]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise HTTPException(status_code=500, detail="Excel parser (openpyxl) is not installed.") from exc

    try:
        wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Could not read Excel (.xlsx) workbook.") from exc

    try:
        ws = wb.active
        if ws is None:
            raise HTTPException(status_code=400, detail="Excel workbook has no active sheet.")
        raw_rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()

    if not raw_rows:
        raise HTTPException(status_code=400, detail="Excel sheet is empty.")

    headers = [str(h or "").strip() for h in raw_rows[0]]
    if not any(headers):
        raise HTTPException(status_code=400, detail="Excel header row is missing.")

    records: list[dict[str, object]] = []
    for vals in raw_rows[1:]:
        if not vals or all(v is None or str(v).strip() == "" for v in vals):
            continue
        rec = {headers[i]: (vals[i] if i < len(vals) else None) for i in range(len(headers)) if headers[i]}
        records.append(rec)
    return [h for h in headers if h], records


def _records_to_ingest_batch(
    fieldnames: Iterable[str],
    records: Iterable[dict[str, object]],
    *,
    file_hash: str,
    source_file: str,
) -> IngestBatchRequest:
    col_map = {c.strip().lower(): c for c in fieldnames if c}
    name_col = _pick_col(
        col_map,
        ("item_desc", "product name", "medicine_name", "medicine", "drug_name", "drug", "brand_name", "name"),
    )
    batch_col = _pick_col(col_map, ("batch_no", "batch", "batch_number"))
    qty_col = _pick_col(col_map, ("bal_qty", "currentstock", "current_stock", "quantity", "qty", "stock"))
    expiry_col = _pick_col(col_map, ("exp_dt", "expiry", "expiry_date", "exp"))
    sales_col = _pick_col(col_map, ("sale_qty", "unitssold", "units_sold", "sales", "daily_units_sold"))
    date_col = _pick_col(col_map, ("bill_dt", "date", "sale_date", "recorded_at"))
    salt_col = _pick_col(col_map, ("salt", "salt_composition"))
    strength_col = _pick_col(col_map, ("strength", "dose"))
    form_col = _pick_col(col_map, ("form", "dosage_form"))
    mrp_col = _pick_col(col_map, ("mrp", "price", "unit_cost"))

    if not name_col or not qty_col:
        raise HTTPException(
            status_code=400,
            detail="File must include medicine name (ITEM_DESC / Product Name / medicine_name) and quantity (BAL_QTY / CurrentStock / quantity) columns.",
        )

    now = datetime.now(timezone.utc)
    rows: list[IngestRow] = []
    for idx, rec in enumerate(records, start=1):
        med_name = str(rec.get(name_col) or "").strip()
        if not med_name:
            continue
        raw_qty = str(rec.get(qty_col) if rec.get(qty_col) is not None else "0").strip()
        try:
            qty = max(0, int(float(raw_qty)))
        except ValueError:
            qty = 0

        batch_no = str(rec.get(batch_col) or f"CSV-{idx}").strip() if batch_col else f"CSV-{idx}"
        expiry_dt = _parse_date_flexible(rec.get(expiry_col)) if expiry_col else None
        bill_dt = _parse_date_flexible(rec.get(date_col)) if date_col else None
        recorded_at = (
            datetime.combine(bill_dt, datetime.min.time(), tzinfo=timezone.utc)
            if bill_dt
            else now
        )

        daily_sales: list[DailySaleIn] = []
        if sales_col:
            raw_sale = str(rec.get(sales_col) if rec.get(sales_col) is not None else "").strip()
            if raw_sale:
                try:
                    units = max(0, int(float(raw_sale)))
                    daily_sales.append(
                        DailySaleIn(
                            date=bill_dt or now.date(),
                            units_sold=units,
                            pharmacy_open=True,
                            stockout=(qty == 0),
                        )
                    )
                except ValueError:
                    pass

        mrp_val: Optional[float] = None
        if mrp_col and rec.get(mrp_col) is not None and str(rec.get(mrp_col)).strip():
            try:
                mrp_val = float(str(rec[mrp_col]).strip())
            except ValueError:
                mrp_val = None

        rows.append(
            IngestRow(
                row_id=str(idx),
                medicine_name=med_name,
                salt=str(rec.get(salt_col) or "").strip() or None if salt_col else None,
                strength=str(rec.get(strength_col) or "").strip() or None if strength_col else None,
                form=str(rec.get(form_col) or "").strip() or None if form_col else None,
                batch_no=batch_no[:100],
                expiry_date=expiry_dt,
                quantity=qty,
                mrp=mrp_val,
                recorded_at=recorded_at,
                daily_sales=daily_sales,
            )
        )

    return IngestBatchRequest(
        file_hash=file_hash,
        source_file=source_file,
        exported_at=now,
        rows=rows,
    )


def parse_inventory_csv(data: bytes, source_file: Optional[str] = None) -> IngestBatchRequest:
    """Adapt BillingA, BillingB, generic CSV, and Excel (.xlsx) POS inventory exports."""
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    file_hash = hashlib.sha256(data).hexdigest()

    if _is_xlsx_upload(data, source_file):
        fieldnames, records = _read_excel_rows(data)
        return _records_to_ingest_batch(
            fieldnames,
            records,
            file_hash=file_hash,
            source_file=source_file or "upload.xlsx",
        )

    text: Optional[str] = None
    for enc in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise HTTPException(status_code=400, detail="Could not decode CSV file.")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV header row is missing.")

    return _records_to_ingest_batch(
        reader.fieldnames,
        reader,
        file_hash=file_hash,
        source_file=source_file or "upload.csv",
    )
