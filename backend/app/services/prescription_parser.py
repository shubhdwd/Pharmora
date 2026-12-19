from __future__ import annotations

import base64
import csv
from dataclasses import dataclass
import html
import io
import json
import re
from typing import Any, Iterable, Optional
import xml.etree.ElementTree as ET
import zipfile

from fastapi import HTTPException
import httpx
from pypdf import PdfReader

from app.config import settings
from app.utils.normalize import extract_form, extract_strength

MAX_UPLOAD_BYTES = 5 * 1024 * 1024

_HEADER_NOISE_RE = re.compile(
    r"(?:"
    r"^dr\.?\s|"
    r"\b(?:mbbs|md|ms|bds|frcs|reg\.?\s*no|license|clinic|hospital|medical\s+centre|pharmacy)\b|"
    r"^(?:patient|name|age|sex|gender|dob|date|address|phone|mobile|email|uhid|opd|ipd|ref(?:erred)?\s*by)\s*[:\-]|"
    r"\b(?:bp|pulse|spo2|temp(?:erature)?|weight|height|bmi|mmhg|bpm)\s*[:\-]?|"
    r"^(?:diagnosis|chief\s+complaints?|complaints?|history|symptoms?|investigations?|lab|tests?|advice|instructions?|notes?|follow[\s\-]*up|signature|thank\s+you)\b|"
    r"^(?:drink|avoid|take\s+rest|warm\s+water|gargle|walk|diet|review\s+after)\b"
    r")",
    re.IGNORECASE,
)

_LEADING_BULLET_RE = re.compile(r"^\s*(?:\d{1,2}[\.\)\:\-]\s*|[-•*]\s*|rx\s*[:\.\-]?\s*)+", re.IGNORECASE)

_LEADING_FORM_RE = re.compile(
    r"^\s*(?:tab(?:let)?s?|cap(?:sule)?s?|syp|syrup|susp(?:ension)?|inj(?:ection)?|"
    r"inh(?:aler)?|drops?|oint(?:ment)?|crm|cream|gel|sachets?|powder|rotacaps?)\.?\s+",
    re.IGNORECASE,
)

_DOSAGE_CODE_RE = re.compile(
    r"\b(1-0-1|1-1-1|1-0-0|0-1-0|0-0-1|1-1-1-1|od|hs|bd|bid|tds|tid|qid|sos|prn|"
    r"once\s+daily|twice\s+daily|thrice\s+daily)\b",
    re.IGNORECASE,
)

_DURATION_RE = re.compile(
    r"(?:x|for)?\s*(\d{1,3})\s*(days?|d|weeks?|wks?|months?|mos?)\b",
    re.IGNORECASE,
)

_EXPLICIT_QTY_RE = re.compile(
    r"(?:(?:qty|quantity|disp(?:ense)?)\s*[:\-=]?\s*(\d{1,4})|#\s*(\d{1,4})|\((\d{1,4})\s*(?:tabs?|caps?|strips?|units?)\))",
    re.IGNORECASE,
)

_TRAILING_CLAUSE_RE = re.compile(
    r"\s*(?:"
    r"\s+[-—–]+\s+.*$|"
    r"[—–]+\s*.*$|"
    r"\b(?:1-0-1|1-1-1|1-0-0|0-1-0|0-0-1|1-1-1-1|od|hs|bd|bid|tds|tid|qid|sos|prn)\b.*$|"
    r"\b(?:once|twice|thrice)\s+daily\b.*$|"
    r"\b(?:x|for)\s*\d+\s*(?:days?|d|weeks?|wks?|months?|mos?)\b.*$|"
    r"\b(?:after\s+food|before\s+food|after\s+meals?|before\s+meals?|empty\s+stomach|at\s+bedtime|with\s+water)\b.*$|"
    r"\b(?:qty|quantity|disp(?:ense)?)\s*[:\-=]?\s*\d+.*$|"
    r"#\s*\d+.*$"
    r")",
    re.IGNORECASE,
)

_FREQ_DOSES_PER_DAY: dict[str, int] = {
    "1-0-0": 1,
    "0-1-0": 1,
    "0-0-1": 1,
    "od": 1,
    "hs": 1,
    "once daily": 1,
    "sos": 1,
    "prn": 1,
    "1-0-1": 2,
    "bd": 2,
    "bid": 2,
    "twice daily": 2,
    "1-1-1": 3,
    "tds": 3,
    "tid": 3,
    "thrice daily": 3,
    "1-1-1-1": 4,
    "qid": 4,
}

_SOLID_UNIT_FORMS = {"tablet", "capsule", "powder"}


@dataclass
class ExtractedPrescriptionLine:
    raw_line: str
    name: str
    strength: Optional[str] = None
    form: Optional[str] = None
    frequency: Optional[str] = None
    duration_days: Optional[int] = None
    qty: int = 1


def _extract_frequency(text: str) -> tuple[Optional[str], Optional[int]]:
    m = _DOSAGE_CODE_RE.search(text)
    if not m:
        return None, None
    token = re.sub(r"\s+", " ", m.group(1).lower()).strip()
    return m.group(1).upper(), _FREQ_DOSES_PER_DAY.get(token, 1)


def _extract_duration_days(text: str) -> Optional[int]:
    m = _DURATION_RE.search(text)
    if not m:
        return None
    val = int(m.group(1))
    unit = m.group(2).lower()
    if unit.startswith("w"):
        return val * 7
    if unit.startswith("m"):
        return val * 30
    return val


def _extract_explicit_qty(text: str) -> Optional[int]:
    m = _EXPLICIT_QTY_RE.search(text)
    if not m:
        return None
    for grp in m.groups():
        if grp is not None:
            return max(1, int(grp))
    return None


def _compute_quantity(
    *,
    form: Optional[str],
    doses_per_day: Optional[int],
    duration_days: Optional[int],
    explicit_qty: Optional[int],
) -> int:
    if explicit_qty is not None:
        return max(1, explicit_qty)
    if doses_per_day and duration_days and (form in _SOLID_UNIT_FORMS or form is None):
        return max(1, doses_per_day * duration_days)
    return 1


def _clean_medicine_name(line: str) -> str:
    cleaned = _LEADING_BULLET_RE.sub("", line).strip()
    cleaned = _LEADING_FORM_RE.sub("", cleaned).strip()
    cleaned = _TRAILING_CLAUSE_RE.sub("", cleaned).strip(" ,;:-")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _parse_single_line(
    raw_line: str,
    *,
    explicit_name: Optional[str] = None,
    explicit_strength: Optional[str] = None,
    explicit_form: Optional[str] = None,
    explicit_qty: Optional[int] = None,
    explicit_freq: Optional[str] = None,
    explicit_duration: Optional[int] = None,
) -> ExtractedPrescriptionLine:
    form = explicit_form or extract_form(raw_line)
    strength = explicit_strength or extract_strength(raw_line)
    freq_label, doses_per_day = _extract_frequency(raw_line)
    freq = explicit_freq or freq_label
    duration_days = explicit_duration if explicit_duration is not None else _extract_duration_days(raw_line)
    qty_explicit = explicit_qty if explicit_qty is not None else _extract_explicit_qty(raw_line)
    qty = _compute_quantity(
        form=form,
        doses_per_day=doses_per_day,
        duration_days=duration_days,
        explicit_qty=qty_explicit,
    )
    cleaned = _clean_medicine_name(raw_line)
    name = (explicit_name or cleaned).strip()
    return ExtractedPrescriptionLine(
        raw_line=raw_line.strip(),
        name=name,
        strength=strength,
        form=form,
        frequency=freq,
        duration_days=duration_days,
        qty=qty,
    )


_MED_SUFFIX_OR_NUM_RE = re.compile(
    r"(?:^[A-Z][A-Za-z0-9\-/]{2,}(?:\s+[A-Za-z0-9\-/]+){0,4}\s+(?:\d{1,4}(?:\.\d+)?(?:\s*(?:mg|mcg|g|ml|iu|%))?|plus|duo|dsr|sr|xr|cr|lc|cv|forte|advance|extra)\b)",
)

_DOSAGE_CONTINUATION_RE = re.compile(
    r"^\s*(?:1-0-1|1-1-1|1-0-0|0-1-0|0-0-1|1-1-1-1|od|hs|bd|bid|tds|tid|qid|sos|prn|"
    r"(?:once|twice|thrice)\s+daily|(?:x|for)\s*\d+\s*(?:days?|d|weeks?|wks?)|"
    r"after\s+(?:food|meals?)|before\s+(?:food|meals?)|qty\s*[:\-=])",
    re.IGNORECASE,
)


def _matches_known_catalog(cleaned: str, known_names: Optional[set[str]]) -> bool:
    if not known_names or not cleaned:
        return False
    low = re.sub(r"[^a-z0-9\s]+", " ", cleaned.lower()).strip()
    low = re.sub(r"\s+", " ", low)
    if len(low) < 3:
        return False
    if low in known_names:
        return True
    first_tok = low.split(" ", 1)[0]
    if len(first_tok) >= 4 and any(k == first_tok or k.startswith(first_tok + " ") for k in known_names):
        return True
    return False


def parse_clinical_prescription_text(
    text: str,
    *,
    known_names: Optional[Iterable[str]] = None,
) -> list[ExtractedPrescriptionLine]:
    """Extract medicine lines from raw digital prescription text while filtering clinical noise."""
    known_set: Optional[set[str]] = None
    if known_names is not None:
        known_set = {
            re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]+", " ", n.lower())).strip()
            for n in known_names
            if n and len(n.strip()) >= 3
        }

    # Pre-merge PDF table line wraps where dosage/duration appears on the line right after a medicine
    raw_lines = [re.sub(r"\s+", " ", r).strip() for r in text.splitlines()]
    merged_lines: list[str] = []
    for line in raw_lines:
        if len(line) < 2:
            continue
        if merged_lines and _DOSAGE_CONTINUATION_RE.match(line) and not _HEADER_NOISE_RE.search(merged_lines[-1]):
            merged_lines[-1] = f"{merged_lines[-1]} {line}"
        else:
            merged_lines.append(line)

    items: list[ExtractedPrescriptionLine] = []
    for line in merged_lines:
        if line.lower().rstrip(":.- ") == "rx":
            continue
        if _HEADER_NOISE_RE.search(line):
            continue

        has_bullet = bool(_LEADING_BULLET_RE.match(line))
        has_form = extract_form(line) is not None
        has_strength = extract_strength(line) is not None
        has_dosage = bool(_DOSAGE_CODE_RE.search(line))
        has_med_pattern = bool(_MED_SUFFIX_OR_NUM_RE.match(line))
        cleaned_preview = _clean_medicine_name(line)
        in_catalog = _matches_known_catalog(cleaned_preview, known_set)

        if not (has_bullet or has_form or has_strength or has_dosage or has_med_pattern or in_catalog):
            continue

        parsed = _parse_single_line(line)
        if len(parsed.name) < 2:
            continue
        items.append(parsed)
    return items


def _decode_text_bytes(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _safe_int(val: Any) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return int(val)
    m = re.search(r"\d+", str(val))
    return int(m.group(0)) if m else None


def _extract_from_json(data: bytes) -> tuple[list[ExtractedPrescriptionLine], list[str]]:
    warnings: list[str] = []
    try:
        payload = json.loads(_decode_text_bytes(data))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON prescription: {exc}") from exc

    raw_items: list[dict[str, Any]] = []
    if isinstance(payload, list):
        raw_items = [x for x in payload if isinstance(x, dict)]
    elif isinstance(payload, dict):
        res_type = payload.get("resourceType")
        if res_type == "Bundle":
            for entry in payload.get("entry") or []:
                res = (entry or {}).get("resource") or {}
                if res.get("resourceType") == "MedicationRequest":
                    raw_items.append(res)
        elif res_type == "MedicationRequest":
            raw_items = [payload]
        else:
            for key in ("items", "medicines", "medications", "prescriptions"):
                val = payload.get(key)
                if isinstance(val, list):
                    raw_items = [x for x in val if isinstance(x, dict)]
                    break

    extracted: list[ExtractedPrescriptionLine] = []
    for obj in raw_items:
        if obj.get("resourceType") == "MedicationRequest":
            med_concept = obj.get("medicationCodeableConcept") or {}
            text_name = med_concept.get("text")
            if not text_name:
                codings = med_concept.get("coding") or []
                if codings and isinstance(codings[0], dict):
                    text_name = codings[0].get("display")
            if not text_name:
                warnings.append("Skipped FHIR MedicationRequest without medication text/display.")
                continue
            dosages = obj.get("dosageInstruction") or []
            dosage_text = dosages[0].get("text", "") if dosages and isinstance(dosages[0], dict) else ""
            disp = (obj.get("dispenseRequest") or {}).get("quantity") or {}
            disp_qty = disp.get("value")
            combined = f"{text_name} {dosage_text}".strip()
            extracted.append(
                _parse_single_line(
                    combined,
                    explicit_name=_clean_medicine_name(str(text_name)),
                    explicit_qty=_safe_int(disp_qty),
                )
            )
            continue

        name = (
            obj.get("name")
            or obj.get("medicine_name")
            or obj.get("drug")
            or obj.get("brand_name")
            or obj.get("medicine")
            or ""
        )
        name_str = str(name).strip()
        if not name_str:
            continue
        qty_val = obj.get("qty") if obj.get("qty") is not None else obj.get("quantity")
        extracted.append(
            _parse_single_line(
                f"{name_str} {obj.get('dosage') or ''}".strip(),
                explicit_name=name_str,
                explicit_strength=str(obj["strength"]).strip() if obj.get("strength") is not None else None,
                explicit_form=str(obj.get("form") or obj.get("dosage_form")).strip()
                if (obj.get("form") or obj.get("dosage_form")) is not None
                else None,
                explicit_qty=_safe_int(qty_val),
                explicit_freq=str(obj["frequency"]).strip() if obj.get("frequency") is not None else None,
                explicit_duration=_safe_int(obj.get("duration_days")),
            )
        )
    return extracted, warnings


def _extract_from_csv(data: bytes, delimiter: str = ",") -> tuple[list[ExtractedPrescriptionLine], list[str]]:
    text = _decode_text_bytes(data)
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        return parse_clinical_prescription_text(text), []

    col_map = {c.strip().lower(): c for c in reader.fieldnames if c}
    name_col = next(
        (
            col_map[k]
            for k in (
                "medicine_name",
                "medicine",
                "drug_name",
                "drug",
                "brand_name",
                "name",
                "item",
                "item_desc",
                "product",
                "prescription",
            )
            if k in col_map
        ),
        None,
    )
    if name_col is None:
        return parse_clinical_prescription_text(text), []

    strength_col = next((col_map[k] for k in ("strength", "dose") if k in col_map), None)
    form_col = next((col_map[k] for k in ("form", "dosage_form", "type") if k in col_map), None)
    qty_col = next((col_map[k] for k in ("qty", "quantity", "count") if k in col_map), None)
    freq_col = next((col_map[k] for k in ("frequency", "dosage", "schedule") if k in col_map), None)

    extracted: list[ExtractedPrescriptionLine] = []
    for row in reader:
        raw_name = str(row.get(name_col) or "").strip()
        if not raw_name:
            continue
        raw_qty = row.get(qty_col) if qty_col else None
        qty_int: Optional[int] = None
        if raw_qty is not None and str(raw_qty).strip().isdigit():
            qty_int = max(1, int(str(raw_qty).strip()))
        freq_val = str(row.get(freq_col) or "").strip() if freq_col else ""
        combined = f"{raw_name} {freq_val}".strip()
        extracted.append(
            _parse_single_line(
                combined,
                explicit_name=raw_name,
                explicit_strength=str(row.get(strength_col) or "").strip() or None if strength_col else None,
                explicit_form=str(row.get(form_col) or "").strip() or None if form_col else None,
                explicit_qty=qty_int,
                explicit_freq=freq_val or None,
            )
        )
    return extracted, []


def _extract_from_html(
    data: bytes, known_names: Optional[Iterable[str]] = None
) -> list[ExtractedPrescriptionLine]:
    raw_html = _decode_text_bytes(data)
    text = re.sub(r"</?(?:br|p|div|li|tr|h[1-6])[^>]*>", "\n", raw_html, flags=re.IGNORECASE)
    text = re.sub(r"</t[dh]>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return parse_clinical_prescription_text(text, known_names=known_names)


def _extract_from_docx(
    data: bytes, known_names: Optional[Iterable[str]] = None
) -> list[ExtractedPrescriptionLine]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            xml_bytes = zf.read("word/document.xml")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read DOCX prescription: {exc}") from exc

    root = ET.fromstring(xml_bytes)
    lines: list[str] = []
    for p in root.iter():
        if p.tag.endswith("}p"):
            txt = "".join(t.text or "" for t in p.iter() if t.tag.endswith("}t"))
            if txt.strip():
                lines.append(txt.strip())
    return parse_clinical_prescription_text("\n".join(lines), known_names=known_names)


def _extract_from_xlsx(data: bytes) -> tuple[list[ExtractedPrescriptionLine], list[str]]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise HTTPException(status_code=500, detail="Excel parser (openpyxl) is not installed.") from exc

    try:
        wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read Excel prescription: {exc}") from exc

    try:
        ws = wb.active
        if ws is None:
            return [], []
        buf = io.StringIO()
        writer = csv.writer(buf)
        for row in ws.iter_rows(values_only=True):
            if row and any(v is not None and str(v).strip() for v in row):
                writer.writerow(["" if v is None else str(v) for v in row])
    finally:
        wb.close()
    return _extract_from_csv(buf.getvalue().encode("utf-8"), delimiter=",")


def _extract_via_gemini_vision(data: bytes, mime_type: str) -> list[ExtractedPrescriptionLine]:
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=422,
            detail=(
                "Image/scanned prescription OCR requires GEMINI_API_KEY; "
                "upload a digital PDF, JSON, CSV, HTML, or TXT prescription."
            ),
        )
    b64 = base64.b64encode(data).decode("ascii")
    prompt = (
        "Extract prescribed medicines from this prescription as a JSON array of objects with keys: "
        "name, strength, form, frequency, duration_days, qty. Return JSON only."
    )
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_vision_model}:generateContent?key={settings.gemini_api_key}"
    )
    body = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime_type, "data": b64}},
                ]
            }
        ]
    }
    try:
        resp = httpx.post(url, json=body, timeout=30.0)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Vision prescription service unreachable: {exc}") from exc
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Vision prescription extraction failed.")
    try:
        text_out = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Vision prescription returned an unreadable response.") from exc
    cleaned_json = re.sub(r"^```(?:json)?|```$", "", text_out.strip(), flags=re.MULTILINE).strip()
    items, _ = _extract_from_json(cleaned_json.encode("utf-8"))
    return items


def extract_prescription_items_from_file(
    *,
    filename: str,
    content_type: Optional[str],
    data: bytes,
    known_names: Optional[Iterable[str]] = None,
) -> tuple[str, list[ExtractedPrescriptionLine], list[str]]:
    """Detect format of a digital prescription file and extract structured medicine lines."""
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded prescription file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded prescription exceeds 5 MB limit.")

    ext = (filename.rsplit(".", 1)[-1].lower() if "." in filename else "").strip()
    ctype = (content_type or "").lower()

    if ext == "json" or "json" in ctype:
        items, warnings = _extract_from_json(data)
        return "json", items, warnings

    if ext in ("xlsx", "xlsm") or "spreadsheetml" in ctype:
        items, warnings = _extract_from_xlsx(data)
        return "xlsx", items, warnings

    if ext == "docx" or "wordprocessingml" in ctype:
        return "docx", _extract_from_docx(data, known_names=known_names), []

    if ext == "tsv" or "tab-separated-values" in ctype:
        items, warnings = _extract_from_csv(data, delimiter="\t")
        return "tsv", items, warnings

    if ext == "csv" or "csv" in ctype:
        items, warnings = _extract_from_csv(data, delimiter=",")
        return "csv", items, warnings

    if ext in ("html", "htm", "xml") or "html" in ctype or "xml" in ctype:
        return "html", _extract_from_html(data, known_names=known_names), []

    if ext == "pdf" or "pdf" in ctype:
        try:
            reader = PdfReader(io.BytesIO(data))
            pages_text = "\n".join((page.extract_text() or "") for page in reader.pages).strip()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Could not read PDF prescription: {exc}") from exc

        if pages_text:
            return "pdf", parse_clinical_prescription_text(pages_text, known_names=known_names), []
        if settings.gemini_api_key:
            return "pdf_vision", _extract_via_gemini_vision(data, "application/pdf"), [
                "PDF contained no selectable text; extracted via Gemini Vision."
            ]
        raise HTTPException(
            status_code=422,
            detail=(
                "PDF has no selectable digital text (appears scanned). "
                "Provide a digital PDF/JSON/CSV/TXT prescription or configure GEMINI_API_KEY."
            ),
        )

    if ext in ("png", "jpg", "jpeg", "webp") or ctype.startswith("image/"):
        mime = ctype or f"image/{'jpeg' if ext in ('jpg', 'jpeg') else ext}"
        return f"image_{ext or 'ocr'}", _extract_via_gemini_vision(data, mime), []

    # Default: plain text / markdown
    text = _decode_text_bytes(data)
    return "text", parse_clinical_prescription_text(text, known_names=known_names), []
