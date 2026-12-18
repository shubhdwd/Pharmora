import json
from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.entities import (
    MedicineAlias,
    MedicineMaster,
    MockPrescription,
    Pharmacy,
    StockBatch,
)
from app.utils.normalize import normalize_salt, normalize_text


def _build_digital_pdf(lines: list[str]) -> bytes:
    """Build a valid minimal PDF 1.4 byte stream containing selectable text lines."""
    text_ops = ["BT", "/F1 11 Tf", "50 760 Td"]
    for idx, line in enumerate(lines):
        escaped = (
            line.replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
        )
        if idx > 0:
            text_ops.append("0 -16 Td")
        text_ops.append(f"({escaped}) Tj")
    text_ops.append("ET")
    stream_bytes = ("\n".join(text_ops)).encode("latin-1")

    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(pdf)


def _seed_rx_catalog_and_stock(db_session: Session) -> dict:
    p1 = Pharmacy(
        name="Rx Care Pharmacy",
        license_no="RX-PH-1",
        city="Kalyan",
        lat=19.2403,
        lng=73.1305,
        last_sync_at=datetime.now(timezone.utc),
        is_active=True,
    )
    med_dolo = MedicineMaster(
        brand_name="Dolo 650",
        generic_name="Paracetamol",
        salt_composition="Paracetamol",
        salt_composition_canonical=normalize_salt("Paracetamol"),
        strength="650 mg",
        dosage_form="tablet",
        pack_size="15 tablets",
    )
    med_aug = MedicineMaster(
        brand_name="Augmentin 625 Duo",
        generic_name="Amoxicillin+Clavulanic Acid",
        salt_composition="Amoxicillin+Clavulanic Acid",
        salt_composition_canonical=normalize_salt("Amoxicillin+Clavulanic Acid"),
        strength="625 mg",
        dosage_form="tablet",
        pack_size="10 tablets",
    )
    med_pan = MedicineMaster(
        brand_name="Pan-D",
        generic_name="Pantoprazole+Domperidone",
        salt_composition="Pantoprazole+Domperidone",
        salt_composition_canonical=normalize_salt("Pantoprazole+Domperidone"),
        strength="40 mg",
        dosage_form="capsule",
        pack_size="15 capsules",
    )
    med_pan_alt = MedicineMaster(
        brand_name="Pantocid DSR",
        generic_name="Pantoprazole+Domperidone",
        salt_composition="Pantoprazole+Domperidone",
        salt_composition_canonical=normalize_salt("Pantoprazole+Domperidone"),
        strength="40 mg",
        dosage_form="capsule",
        pack_size="15 capsules",
    )
    db_session.add_all([p1, med_dolo, med_aug, med_pan, med_pan_alt])
    db_session.flush()

    for m in (med_dolo, med_aug, med_pan, med_pan_alt):
        db_session.add(
            MedicineAlias(
                alias_text=m.brand_name,
                alias_normalized=normalize_text(m.brand_name),
                medicine_id=m.id,
                source="SEED",
                confirmed=True,
            )
        )

    db_session.add_all(
        [
            StockBatch(
                pharmacy_id=p1.id,
                medicine_id=med_dolo.id,
                batch_no="RX-B1",
                quantity=40,
                expiry_date=date.today() + timedelta(days=180),
            ),
            StockBatch(
                pharmacy_id=p1.id,
                medicine_id=med_aug.id,
                batch_no="RX-B2",
                quantity=25,
                expiry_date=date.today() + timedelta(days=180),
            ),
            StockBatch(
                pharmacy_id=p1.id,
                medicine_id=med_pan_alt.id,
                batch_no="RX-B3",
                quantity=30,
                expiry_date=date.today() + timedelta(days=180),
            ),
        ]
    )
    db_session.add(
        MockPrescription(
            prescription_code="RX-TEST-01",
            payload={
                "items": [
                    {"name": "Dolo 650", "strength": "650 mg", "form": "tablet", "qty": 10},
                ]
            },
        )
    )
    db_session.commit()
    return {
        "pharmacy": p1,
        "dolo": med_dolo,
        "aug": med_aug,
        "pan": med_pan,
        "pan_alt": med_pan_alt,
    }


def test_digital_pdf_prescription_upload_and_nearby_finder(
    client: TestClient, db_session: Session
) -> None:
    seeded = _seed_rx_catalog_and_stock(db_session)
    pdf_bytes = _build_digital_pdf(
        [
            "Dr. Sharma MBBS, MD - City Clinic",
            "Patient: Ananya Rao | Age: 34 | BP: 120/80 mmHg",
            "Diagnosis: Acute Upper Respiratory Infection",
            "Rx",
            "1. Tab. Dolo 650mg 1-0-1 x 5 days after food",
            "2. Tab. Augmentin 625 Duo BD for 5 days",
            "3. Cap. Pan-D 40mg OD x 7 days before breakfast",
            "Advice: Drink warm water and rest",
        ]
    )

    resp = client.post(
        "/api/v1/prescriptions/upload",
        files={"file": ("rx_digital.pdf", pdf_bytes, "application/pdf")},
        data={
            "lat": "19.2405",
            "lng": "73.1306",
            "radius_km": "5.0",
            "anon_id": "anon-pdf-patient",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["detected_format"] == "pdf"
    assert len(body["parsed_items"]) == 3

    by_id = {item["medicine_id"]: item for item in body["parsed_items"]}
    assert seeded["dolo"].id in by_id
    assert by_id[seeded["dolo"].id]["requested_qty"] == 10  # 1-0-1 (2/day) * 5 days
    assert seeded["aug"].id in by_id
    assert by_id[seeded["aug"].id]["requested_qty"] == 10  # BD (2/day) * 5 days
    assert seeded["pan"].id in by_id
    assert by_id[seeded["pan"].id]["requested_qty"] == 7  # OD (1/day) * 7 days

    # Availability section returned with Pan-D out of stock + Pantocid DSR substitute
    avail = body["availability"]
    assert avail is not None
    assert len(avail["results"]) == 1
    ph_res = avail["results"][0]
    assert ph_res["pharmacy_id"] == seeded["pharmacy"].id
    status_by_med = {i["medicine_id"]: i for i in ph_res["items"]}
    assert status_by_med[seeded["dolo"].id]["status"] == "IN_STOCK"
    assert status_by_med[seeded["aug"].id]["status"] == "IN_STOCK"
    assert status_by_med[seeded["pan"].id]["status"] == "OUT_OF_STOCK"
    assert any(
        s["medicine_id"] == seeded["pan_alt"].id
        for s in status_by_med[seeded["pan"].id]["substitutes"]
    )


def test_digital_prescription_upload_fhir_json_csv_html_and_parse_modes(
    client: TestClient, db_session: Session
) -> None:
    seeded = _seed_rx_catalog_and_stock(db_session)

    # 1. HL7 FHIR MedicationRequest Bundle JSON
    fhir_bundle = {
        "resourceType": "Bundle",
        "type": "collection",
        "entry": [
            {
                "resource": {
                    "resourceType": "MedicationRequest",
                    "medicationCodeableConcept": {"text": "Tab. Dolo 650mg"},
                    "dosageInstruction": [{"text": "1-0-1 x 3 days"}],
                    "dispenseRequest": {"quantity": {"value": 6}},
                }
            }
        ],
    }
    r_json = client.post(
        "/api/v1/prescriptions/upload",
        files={
            "file": (
                "rx_fhir.json",
                json.dumps(fhir_bundle).encode("utf-8"),
                "application/json",
            )
        },
    )
    assert r_json.status_code == 200, r_json.text
    assert r_json.json()["detected_format"] == "json"
    assert r_json.json()["parsed_items"][0]["medicine_id"] == seeded["dolo"].id
    assert r_json.json()["parsed_items"][0]["requested_qty"] == 6

    # 2. CSV digital prescription
    csv_bytes = b"medicine_name,strength,form,qty\nAugmentin 625 Duo,625 mg,tablet,10\n"
    r_csv = client.post(
        "/api/v1/prescriptions/upload",
        files={"file": ("rx.csv", csv_bytes, "text/csv")},
    )
    assert r_csv.status_code == 200, r_csv.text
    assert r_csv.json()["detected_format"] == "csv"
    assert r_csv.json()["parsed_items"][0]["medicine_id"] == seeded["aug"].id

    # 3. HTML e-prescription
    html_bytes = (
        b"<html><body><h3>Clinic</h3><p>Patient: Test</p>"
        b"<ul><li>1. Cap. Pan-D 40mg OD x 5 days</li></ul></body></html>"
    )
    r_html = client.post(
        "/api/v1/prescriptions/upload",
        files={"file": ("rx.html", html_bytes, "text/html")},
    )
    assert r_html.status_code == 200, r_html.text
    assert r_html.json()["detected_format"] == "html"
    assert r_html.json()["parsed_items"][0]["medicine_id"] == seeded["pan"].id

    # 4. Scanned PDF without GEMINI_API_KEY returns 422 cleanly
    scanned_pdf = _build_digital_pdf([])
    r_scanned = client.post(
        "/api/v1/prescriptions/upload",
        files={"file": ("scanned.pdf", scanned_pdf, "application/pdf")},
    )
    assert r_scanned.status_code == 422

    # 5. /api/v1/prescriptions/parse modes: STRUCTURED_JSON, QR_PAYLOAD, MOCK_ID, RAW_TEXT
    p_struct = client.post(
        "/api/v1/prescriptions/parse",
        json={
            "input_type": "STRUCTURED_JSON",
            "items": [{"name": "Dolo 650", "strength": "650 mg", "form": "tablet", "qty": 4}],
        },
    )
    assert p_struct.status_code == 200
    assert p_struct.json()["parsed_items"][0]["medicine_id"] == seeded["dolo"].id

    p_qr = client.post(
        "/api/v1/prescriptions/parse",
        json={
            "input_type": "QR_PAYLOAD",
            "payload": json.dumps({"items": [{"name": "Pan-D", "strength": "40 mg", "form": "capsule"}]}),
        },
    )
    assert p_qr.status_code == 200
    assert p_qr.json()["parsed_items"][0]["medicine_id"] == seeded["pan"].id

    p_mock = client.post(
        "/api/v1/prescriptions/parse",
        json={"input_type": "MOCK_ID", "prescription_id": "RX-TEST-01"},
    )
    assert p_mock.status_code == 200
    assert p_mock.json()["parsed_items"][0]["medicine_id"] == seeded["dolo"].id

    p_raw = client.post(
        "/api/v1/prescriptions/parse",
        json={"input_type": "RAW_TEXT", "payload": "1. Tab. Dolo 650mg 1-0-1 x 4 days"},
    )
    assert p_raw.status_code == 200
    assert p_raw.json()["parsed_items"][0]["medicine_id"] == seeded["dolo"].id
    assert p_raw.json()["parsed_items"][0]["requested_qty"] == 8
