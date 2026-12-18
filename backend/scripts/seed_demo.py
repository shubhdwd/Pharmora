import os, sys
from datetime import datetime, timedelta, timezone, date
from pathlib import Path

# allow `python scripts/seed_demo.py` from backend/
sys.path.append(str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text
from app.database import SessionLocal, engine, Base
from app.config import settings
from app.models.entities import User, Pharmacy, PharmacyUser, MedicineMaster, MedicineAlias, StockBatch, SalesDaily, MockPrescription
from app.utils.security import hash_password
from app.utils.normalize import normalize_salt, normalize_text

DEMO_CITIES = [
    ("Kalyan", 19.2403, 73.1305),
    ("Dombivli", 19.2183, 73.0869),
    ("Ulhasnagar", 19.2215, 73.1645),
    ("Thane", 19.2183, 72.9781),
]

MEDICINES = [
    ("Dolo 650", "Paracetamol", "Paracetamol", "650 mg", "tablet", "15 tablets", False),
    ("Crocin Advance", "Paracetamol", "Paracetamol", "500 mg", "tablet", "15 tablets", False),
    ("Azithral 500", "Azithromycin", "Azithromycin", "500 mg", "tablet", "3 tablets", False),
    ("Augmentin 625", "Amoxicillin+Clavulanic Acid", "Amoxicillin+Clavulanic Acid", "625 mg", "tablet", "10 tablets", False),
    ("Pantocid 40", "Pantoprazole", "Pantoprazole", "40 mg", "tablet", "15 tablets", False),
    ("Cetirizine 10", "Cetirizine", "Cetirizine", "10 mg", "tablet", "10 tablets", False),
    ("ORS Packet", "Oral Rehydration Salts", "Oral Rehydration Salts", "21 g", "powder", "1 sachet", False),
    ("Metformin 500", "Metformin", "Metformin", "500 mg", "tablet", "20 tablets", False),
    ("Amlodipine 5", "Amlodipine", "Amlodipine", "5 mg", "tablet", "10 tablets", False),
    ("Telma 40", "Telmisartan", "Telmisartan", "40 mg", "tablet", "15 tablets", False),
    ("Human Insulin", "Insulin", "Insulin", "100 IU/ml", "injection", "10 ml vial", True),
    ("Levetiracetam 500", "Levetiracetam", "Levetiracetam", "500 mg", "tablet", "10 tablets", True),
]


def upsert_user(db, email, role, name):
    u = db.query(User).filter_by(email=email.lower()).first()
    if u:
        return u
    u = User(email=email.lower(), password_hash=hash_password("DemoPass123"), full_name=name, role=role, is_active=True)
    db.add(u); db.flush()
    return u


def main():
    if not settings.is_postgres:
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        admin = upsert_user(db, "admin@medinexus.demo", "ADMIN", "Demo Admin")
        owner = upsert_user(db, "owner@medinexus.demo", "PHARMACY_OWNER", "Demo Owner")

        meds = []
        for brand, generic, salt, strength, form, pack, restricted in MEDICINES:
            m = db.query(MedicineMaster).filter_by(brand_name=brand, strength=strength, dosage_form=form).first()
            if not m:
                m = MedicineMaster(brand_name=brand, generic_name=generic, salt_composition=salt,
                                   salt_composition_canonical=normalize_salt(salt), strength=strength,
                                   dosage_form=form, pack_size=pack, criticality="CRITICAL" if restricted else "NORMAL",
                                   restricted_substitution=restricted)
                db.add(m); db.flush()
                db.add(MedicineAlias(alias_text=brand, alias_normalized=normalize_text(brand), medicine_id=m.id, source="SEED", confirmed=True))
                db.add(MedicineAlias(alias_text=generic, alias_normalized=normalize_text(generic), medicine_id=m.id, source="SEED", confirmed=True))
            meds.append(m)

        now = datetime.now(timezone.utc)
        for i, (city, lat, lng) in enumerate(DEMO_CITIES, start=1):
            p = db.query(Pharmacy).filter_by(name=f"Demo Pharmacy {i} - {city}").first()
            if not p:
                p = Pharmacy(name=f"Demo Pharmacy {i} - {city}", license_no=f"MH-DEMO-{i:03d}", phone=f"900000000{i}",
                             address=f"Main Road, {city}", city=city, pincode="421000", lat=lat, lng=lng,
                             geom_wkt=f"POINT({lng} {lat})", billing_software="demo_csv", sync_mode="CONNECTOR",
                             consent_given=True, last_sync_at=now - timedelta(hours=i*6))
                db.add(p); db.flush()
                db.add(PharmacyUser(pharmacy_id=p.id, user_id=owner.id, role="PHARMACY_OWNER"))
            if settings.is_postgres and p.lat is not None and p.lng is not None:
                db.execute(text("UPDATE pharmacies SET geom = ST_SetSRID(ST_MakePoint(:lng,:lat),4326)::geography WHERE id=:id"), {"lng": p.lng, "lat": p.lat, "id": p.id})
            # stock + sales for first 8 meds
            for j, med in enumerate(meds[:8], start=1):
                qty = max(0, 50 - i*7 - j*2)  # varied freshness/stock
                batch_no = f"DEMO-B{i}-{j}"
                b = db.query(StockBatch).filter_by(pharmacy_id=p.id, medicine_id=med.id, batch_no=batch_no).first()
                expiry = date.today() + timedelta(days=30*j - 10*i)  # some near-expiry
                as_of = now - timedelta(hours=i*6)
                if b:
                    b.quantity = qty; b.expiry_date = expiry; b.as_of = as_of
                else:
                    db.add(StockBatch(pharmacy_id=p.id, medicine_id=med.id, batch_no=batch_no, quantity=qty, expiry_date=expiry, as_of=as_of))
                for d in range(1, 8):
                    sd = date.today() - timedelta(days=d)
                    row = db.query(SalesDaily).filter_by(pharmacy_id=p.id, medicine_id=med.id, sale_date=sd).first()
                    units = max(0, (6 - j//2 + (d % 3)))
                    if row:
                        row.units_sold = units
                    else:
                        db.add(SalesDaily(pharmacy_id=p.id, medicine_id=med.id, sale_date=sd, units_sold=units, open_flag=True, stockout_flag=(qty==0)))

        # mock prescription
        if not db.query(MockPrescription).filter_by(prescription_code="RX-DEMO-1").first():
            db.add(MockPrescription(prescription_code="RX-DEMO-1", payload={"items":[{"name":"Dolo 650","strength":"650 mg","form":"tablet","qty":1},{"name":"Pantocid 40","strength":"40 mg","form":"tablet","qty":1}]}))

        db.commit()
        print("Seed complete (SYNTHETIC DEMO DATA ONLY).")
        print("Demo users: admin@medinexus.demo / DemoPass123, owner@medinexus.demo / DemoPass123")
        print(f"Pharmacies: {len(DEMO_CITIES)}, Medicines: {len(MEDICINES)}")
    finally:
        db.close()

if __name__ == "__main__":
    main()
