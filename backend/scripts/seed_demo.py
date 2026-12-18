import hashlib
import math
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# allow `python scripts/seed_demo.py` from backend/
sys.path.append(str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models.alert import Alert
from app.models.base import Supplier
from app.models.entities import (
    Feedback,
    IngestLog,
    MedicineAlias,
    MedicineMaster,
    MedicineMatchReview,
    MockPrescription,
    Pharmacy,
    PharmacyUser,
    SalesDaily,
    SearchEvent,
    StockBatch,
    User,
)
from app.models.reorder import ReorderSuggestion
from app.models.reservation import Reservation
from app.models.surplus import SurplusListing, SurplusRequest
from app.utils.normalize import normalize_salt, normalize_text
from app.utils.security import hash_password

# 40 patient-facing core medicines + 80 additional neighbourhood pharmacy items (m01..m120)
CATALOG = [
    ("m01", "Dolo 650", "Paracetamol", "650 mg", "tablet", "Micro Labs", "Fever & pain", ""),
    ("m02", "Calpol 650", "Paracetamol", "650 mg", "tablet", "GSK", "Fever & pain", ""),
    ("m03", "Pacimol 650", "Paracetamol", "650 mg", "tablet", "Ipca", "Fever & pain", ""),
    ("m04", "Glycomet 500", "Metformin", "500 mg", "tablet", "USV", "Diabetes", ""),
    ("m05", "Gluconorm 500", "Metformin", "500 mg", "tablet", "Lupin", "Diabetes", ""),
    ("m06", "Obimet 500", "Metformin", "500 mg", "tablet", "Abbott", "Diabetes", ""),
    ("m07", "Amlong 5", "Amlodipine", "5 mg", "tablet", "Micro Labs", "Cardiac & BP", ""),
    ("m08", "Amlopres 5", "Amlodipine", "5 mg", "tablet", "Cipla", "Cardiac & BP", ""),
    ("m09", "Stamlo 5", "Amlodipine", "5 mg", "tablet", "Dr. Reddy's", "Cardiac & BP", ""),
    ("m10", "Atorva 10", "Atorvastatin", "10 mg", "tablet", "Zydus", "Cardiac & BP", ""),
    ("m11", "Lipicure 10", "Atorvastatin", "10 mg", "tablet", "Intas", "Cardiac & BP", ""),
    ("m12", "Pan 40", "Pantoprazole", "40 mg", "tablet", "Alkem", "Gastro", ""),
    ("m13", "Pantocid 40", "Pantoprazole", "40 mg", "tablet", "Sun Pharma", "Gastro", ""),
    ("m14", "Azithral 500", "Azithromycin", "500 mg", "tablet", "Alembic", "Antibiotic", ""),
    ("m15", "Azee 500", "Azithromycin", "500 mg", "tablet", "Cipla", "Antibiotic", ""),
    ("m16", "Augmentin 625 Duo", "Amoxicillin + Clavulanic acid", "625 mg", "tablet", "GSK", "Antibiotic", ""),
    ("m17", "Moxikind-CV 625", "Amoxicillin + Clavulanic acid", "625 mg", "tablet", "Mankind", "Antibiotic", ""),
    ("m18", "Cetzine 10", "Cetirizine", "10 mg", "tablet", "GSK", "Allergy", ""),
    ("m19", "Okacet 10", "Cetirizine", "10 mg", "tablet", "Cipla", "Allergy", ""),
    ("m20", "Telma 40", "Telmisartan", "40 mg", "tablet", "Glenmark", "Cardiac & BP", ""),
    ("m21", "Telmikind 40", "Telmisartan", "40 mg", "tablet", "Mankind", "Cardiac & BP", ""),
    ("m22", "Montair LC", "Montelukast + Levocetirizine", "10 mg / 5 mg", "tablet", "Cipla", "Allergy", ""),
    ("m23", "Montek LC", "Montelukast + Levocetirizine", "10 mg / 5 mg", "tablet", "Sun Pharma", "Allergy", ""),
    ("m24", "Asthalin Inhaler", "Salbutamol", "100 mcg", "inhaler", "Cipla", "Respiratory", "c"),
    ("m25", "Ventorlin Inhaler", "Salbutamol", "100 mcg", "inhaler", "GSK", "Respiratory", "c"),
    ("m26", "Lantus SoloStar", "Insulin glargine", "100 IU/ml", "insulin pen", "Sanofi", "Diabetes", "cr"),
    ("m27", "Basalog Refill", "Insulin glargine", "100 IU/ml", "insulin pen", "Biocon", "Diabetes", "cr"),
    ("m28", "Huminsulin R", "Human insulin (regular)", "40 IU/ml", "injection", "Eli Lilly", "Diabetes", "cr"),
    ("m29", "NovoRapid FlexPen", "Insulin aspart", "100 IU/ml", "insulin pen", "Novo Nordisk", "Diabetes", "cr"),
    ("m30", "Levipil 500", "Levetiracetam", "500 mg", "tablet", "Sun Pharma", "Neuro", "cr"),
    ("m31", "Levera 500", "Levetiracetam", "500 mg", "tablet", "Intas", "Neuro", "cr"),
    ("m32", "Eptoin 100", "Phenytoin", "100 mg", "tablet", "Abbott", "Neuro", "cr"),
    ("m33", "Valparin Chrono 500", "Sodium valproate", "500 mg", "tablet", "Sanofi", "Neuro", "r"),
    ("m34", "Thyronorm 50", "Levothyroxine", "50 mcg", "tablet", "Abbott", "Thyroid", "r"),
    ("m35", "Eltroxin 50", "Levothyroxine", "50 mcg", "tablet", "GSK", "Thyroid", "r"),
    ("m36", "Sorbitrate 5", "Isosorbide dinitrate", "5 mg", "tablet", "Abbott", "Cardiac & BP", "c"),
    ("m37", "Ecosprin 75", "Aspirin", "75 mg", "tablet", "USV", "Cardiac & BP", "c"),
    ("m38", "Clopilet 75", "Clopidogrel", "75 mg", "tablet", "Sun Pharma", "Cardiac & BP", ""),
    ("m39", "Ascoril LS Syrup", "Ambroxol + Levosalbutamol + Guaifenesin", "100 ml", "syrup", "Glenmark", "Cold & flu", ""),
    ("m40", "Crocin Suspension", "Paracetamol", "120 mg/5 ml", "syrup", "GSK", "Fever & pain", ""),
]

EXTRA_LINES = """
Crocin Advance|Paracetamol|500 mg|Tablet|GSK|Fever & pain|
Combiflam|Ibuprofen + Paracetamol|400 mg / 325 mg|Tablet|Sanofi|Fever & pain|
Brufen 400|Ibuprofen|400 mg|Tablet|Abbott|Fever & pain|
Zerodol-SP|Aceclofenac + Paracetamol + Serratiopeptidase|100/325/15 mg|Tablet|Ipca|Fever & pain|
Meftal Spas|Mefenamic acid + Dicyclomine|250 mg / 10 mg|Tablet|Blue Cross|Fever & pain|
Volini Gel|Diclofenac|30 g|Gel|Sun Pharma|Fever & pain|
Ultracet|Tramadol + Paracetamol|37.5 mg / 325 mg|Tablet|Janssen|Fever & pain|r
Sinarest|Paracetamol + Phenylephrine + Chlorpheniramine|500/10/2 mg|Tablet|Centaur|Cold & flu|
Vicks Action 500|Paracetamol + Phenylephrine + Caffeine|500 mg|Tablet|P&G|Cold & flu|
Benadryl Cough Syrup|Diphenhydramine + Ammonium chloride|100 ml|Syrup|J&J|Cold & flu|
Grilinctus Syrup|Dextromethorphan + Chlorpheniramine|100 ml|Syrup|Franco-Indian|Cold & flu|
Alex Syrup|Dextromethorphan + Phenylephrine|100 ml|Syrup|Glenmark|Cold & flu|
Otrivin Nasal Drops|Xylometazoline|0.1%|Drops|GSK|Cold & flu|
Cheston Cold|Cetirizine + Paracetamol + Phenylephrine|5/325/10 mg|Tablet|Cipla|Cold & flu|
Coldact|Chlorpheniramine + Phenylephrine|8 mg / 20 mg|Capsule|Ranbaxy|Cold & flu|
Mox 500|Amoxicillin|500 mg|Capsule|Ranbaxy|Antibiotic|
Novamox 500|Amoxicillin|500 mg|Capsule|Cipla|Antibiotic|
Cifran 500|Ciprofloxacin|500 mg|Tablet|Sun Pharma|Antibiotic|
Ciplox 500|Ciprofloxacin|500 mg|Tablet|Cipla|Antibiotic|
Taxim-O 200|Cefixime|200 mg|Tablet|Alkem|Antibiotic|
Zifi 200|Cefixime|200 mg|Tablet|FDC|Antibiotic|
Oflox 200|Ofloxacin|200 mg|Tablet|Cipla|Antibiotic|
Doxt-SL|Doxycycline|100 mg|Capsule|Dr. Reddy's|Antibiotic|
Metrogyl 400|Metronidazole|400 mg|Tablet|J.B. Chemicals|Antibiotic|
Norflox-TZ|Norfloxacin + Tinidazole|400 mg / 600 mg|Tablet|Cipla|Antibiotic|
Glimisave M2|Glimepiride + Metformin|2 mg / 500 mg|Tablet|Eris|Diabetes|
Amaryl 2|Glimepiride|2 mg|Tablet|Sanofi|Diabetes|
Janumet 50/500|Sitagliptin + Metformin|50 mg / 500 mg|Tablet|MSD|Diabetes|
Galvus Met 50/500|Vildagliptin + Metformin|50 mg / 500 mg|Tablet|Novartis|Diabetes|
Istamet 50/500|Sitagliptin + Metformin|50 mg / 500 mg|Tablet|Sun Pharma|Diabetes|
Mixtard 30/70|Human insulin (premix)|40 IU/ml|Injection|Novo Nordisk|Diabetes|cr
Glucon-D|Dextrose|500 g|Powder|Zydus|Diabetes|
Losar 50|Losartan|50 mg|Tablet|Unichem|Cardiac & BP|
Repace 50|Losartan|50 mg|Tablet|Sun Pharma|Cardiac & BP|
Concor 5|Bisoprolol|5 mg|Tablet|Merck|Cardiac & BP|
Metolar XR 50|Metoprolol|50 mg|Tablet|Cipla|Cardiac & BP|
Rosuvas 10|Rosuvastatin|10 mg|Tablet|Sun Pharma|Cardiac & BP|
Lasix 40|Furosemide|40 mg|Tablet|Sanofi|Cardiac & BP|c
Dytor 10|Torsemide|10 mg|Tablet|Cipla|Cardiac & BP|
Acitrom 2|Acenocoumarol|2 mg|Tablet|Abbott|Cardiac & BP|cr
Cardace 5|Ramipril|5 mg|Tablet|Sanofi|Cardiac & BP|
Nitrocontin 2.6|Nitroglycerin|2.6 mg|Tablet|Modi-Mundi|Cardiac & BP|c
Rantac 150|Ranitidine|150 mg|Tablet|J.B. Chemicals|Gastro|
Omez 20|Omeprazole|20 mg|Capsule|Dr. Reddy's|Gastro|
Razo 20|Rabeprazole|20 mg|Tablet|Dr. Reddy's|Gastro|
Digene Gel|Magnesium hydroxide + Simethicone|200 ml|Syrup|Abbott|Gastro|
Gelusil MPS|Aluminium hydroxide + Magnesium hydroxide|200 ml|Syrup|Pfizer|Gastro|
Ondem 4|Ondansetron|4 mg|Tablet|Alkem|Gastro|
Emeset 4|Ondansetron|4 mg|Tablet|Cipla|Gastro|
Electral|Oral rehydration salts|21.8 g|Powder|FDC|Gastro|
Econorm|Saccharomyces boulardii|250 mg|Sachet|Dr. Reddy's|Gastro|
Dulcolax|Bisacodyl|5 mg|Tablet|Sanofi|Gastro|
Loperamide 2|Loperamide|2 mg|Capsule|Cipla|Gastro|
Duolin Respules|Levosalbutamol + Ipratropium|2.5 ml|Respule|Cipla|Respiratory|c
Budecort Respules|Budesonide|0.5 mg|Respule|Cipla|Respiratory|c
Seroflo 250|Salmeterol + Fluticasone|50/250 mcg|Inhaler|Cipla|Respiratory|c
Foracort 200|Formoterol + Budesonide|6/200 mcg|Inhaler|Cipla|Respiratory|c
Deriphyllin Retard 150|Etofylline + Theophylline|150 mg|Tablet|Zydus|Respiratory|
Allegra 120|Fexofenadine|120 mg|Tablet|Sanofi|Allergy|
Avil 25|Pheniramine|25 mg|Tablet|Sanofi|Allergy|
Levocet 5|Levocetirizine|5 mg|Tablet|Hetero|Allergy|
Atarax 25|Hydroxyzine|25 mg|Tablet|Dr. Reddy's|Allergy|
Gabapin 300|Gabapentin|300 mg|Capsule|Intas|Neuro|r
Pregabid 75|Pregabalin|75 mg|Capsule|Cipla|Neuro|r
Tegretol 200|Carbamazepine|200 mg|Tablet|Novartis|Neuro|cr
Stemetil MD|Prochlorperazine|5 mg|Tablet|Abbott|Neuro|
Vertin 16|Betahistine|16 mg|Tablet|Abbott|Neuro|
Thyrox 50|Levothyroxine|50 mcg|Tablet|Macleods|Thyroid|r
Neomercazole 5|Carbimazole|5 mg|Tablet|Abbott|Thyroid|r
Becosules Z|Vitamin B-complex + Zinc|15 caps|Capsule|Pfizer|Vitamins|
Shelcal 500|Calcium + Vitamin D3|500 mg|Tablet|Torrent|Vitamins|
Uprise D3 60K|Cholecalciferol|60000 IU|Capsule|Alkem|Vitamins|
Limcee|Vitamin C|500 mg|Tablet|Abbott|Vitamins|
Zincovit|Multivitamin + Zinc|15 tabs|Tablet|Apex|Vitamins|
Livogen|Ferrous fumarate + Folic acid|152 mg / 1.5 mg|Tablet|Merck|Vitamins|
Neurobion Forte|Vitamin B1 + B6 + B12|10 tabs|Tablet|Merck|Vitamins|
Betnovate-N|Betamethasone + Neomycin|20 g|Cream|GSK|Skin|
Candid Cream|Clotrimazole|1%|Cream|Glenmark|Skin|
Soframycin|Framycetin|30 g|Cream|Sanofi|Skin|
Fourderm|Clobetasol + Neomycin + Miconazole|15 g|Cream|Mankind|Skin|
""".strip().splitlines()

for idx, line in enumerate(EXTRA_LINES, start=41):
    brand, salt, strength, form, mfr, cat, flags = line.split("|")
    CATALOG.append((f"m{idx}", brand, salt, strength, form.lower(), mfr, cat, flags))

PHARMACIES = [
    ("ph-00", "Shree Medico", "Shop 7, Gandhare Road, Kalyan West", "Kalyan West", "Kalyan", "421301", 19.2403, 73.1305, "+91 98200 11200", "08:30", "22:30", False, "MH-THN-1000"),
    ("ph-01", "Shree Ganesh Medical", "Shop 4, Shivaji Chowk, Kalyan West", "Shivaji Chowk", "Kalyan", "421301", 19.2421, 73.1298, "+91 98200 11201", "08:00", "23:00", False, "MH-THN-1001"),
    ("ph-02", "Apollo Pharmacy Station Road", "12 Station Road, near Kalyan Station", "Station Road", "Kalyan", "421301", 19.2357, 73.1301, "+91 98200 11202", "00:00", "23:59", True, "MH-THN-1002"),
    ("ph-03", "Lifeline Chemists", "Murbad Road, opp. Birla College", "Birla College Road", "Kalyan", "421301", 19.2468, 73.1352, "+91 98200 11203", "09:00", "22:00", False, "MH-THN-1003"),
    ("ph-04", "MedPlus Khadakpada", "Khadakpada Circle, Kalyan West", "Khadakpada", "Kalyan", "421301", 19.2512, 73.1389, "+91 98200 11204", "08:30", "22:30", False, "MH-THN-1004"),
    ("ph-05", "Sai Krupa Medicals", "Santoshi Mata Road, Kalyan West", "Santoshi Mata Road", "Kalyan", "421301", 19.2379, 73.1252, "+91 98200 11205", "09:00", "21:00", False, "MH-THN-1005"),
    ("ph-06", "Wellness Forever Kalyan", "Agra Road, near Sahajanand Chowk", "Agra Road", "Kalyan", "421301", 19.2445, 73.1241, "+91 98200 11206", "00:00", "23:59", True, "MH-THN-1006"),
    ("ph-07", "Jai Ambe Chemist", "Gandhari Road, Adharwadi", "Adharwadi", "Kalyan", "421301", 19.2489, 73.1204, "+91 98200 11207", "10:00", "20:00", False, "MH-THN-1007"),
    ("ph-08", "Navjeevan Medical Stores", "Tisgaon Naka, Kalyan East", "Kalyan East", "Kalyan", "421306", 19.2318, 73.1421, "+91 98200 11208", "08:00", "22:00", False, "MH-THN-1008"),
    ("ph-09", "Om Sai Pharmacy", "Kolsewadi, Kalyan East", "Kolsewadi", "Kalyan", "421306", 19.2286, 73.1478, "+91 98200 11209", "09:30", "21:30", False, "MH-THN-1009"),
    ("ph-10", "Care Plus Chemists", "Chikanghar, near Ganesh Ghat", "Chikanghar", "Kalyan", "421301", 19.2541, 73.1305, "+91 98200 11210", "07:30", "21:30", False, "MH-THN-1010"),
    ("ph-11", "Rugved Medical", "Ramdaswadi, Kalyan West", "Ramdaswadi", "Kalyan", "421301", 19.2589, 73.1425, "+91 98200 11211", "09:00", "22:00", False, "MH-THN-1011"),
    ("ph-12", "Hindustan Medical Hall", "Valdhuni Bridge, Kalyan East", "Valdhuni", "Kalyan", "421306", 19.2237, 73.1512, "+91 98200 11212", "10:00", "19:00", False, "MH-THN-1012"),
]

SUPPLIERS = [
    ("sup-1", "Kalyan Pharma Distributors", 2, "+91 98200 44101", 10),
    ("sup-2", "Mahalaxmi Medical Agencies", 3, "+91 98200 44102", 10),
    ("sup-3", "Thane District Distributors", 5, "+91 98200 44103", 10),
    ("sup-4", "Bhiwandi Health Supply", 4, "+91 98200 44104", 5),
]

PLANTED_SELF_BATCHES = {
    "m01": [(70, 210)],
    "m14": [(16, 300)],
    "m22": [(22, 260), (6, 120)],
    "m12": [(34, 400)],
    "m26": [(4, 160)],
    "m40": [(48, 19), (12, 240)],
    "m18": [(140, 31), (40, 380)],
    "m110": [(96, 13)],
    "m109": [(38, 420)],
    "m119": [(26, 300)],
    "m17": [],
    "m29": [],
}


def _det_int(s: str) -> int:
    return int(hashlib.md5(s.encode("utf-8")).hexdigest()[:8], 16)


def _unit_cost(med_id: str, form: str) -> float:
    h = _det_int(med_id)
    if form in ("insulin pen", "injection"):
        return float(420 + (h % 300))
    if form in ("inhaler", "respule"):
        return float(140 + (h % 160))
    return float(18 + (h % 120))


def upsert_user(db, email: str, role: str, name: str) -> User:
    u = db.query(User).filter_by(email=email.lower()).first()
    if u:
        return u
    u = User(
        email=email.lower(),
        password_hash=hash_password("DemoPass123"),
        full_name=name,
        role=role,
        is_active=True,
    )
    db.add(u)
    db.flush()
    return u


def main():
    if not settings.is_postgres:
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        admin = upsert_user(db, "admin@medinexus.demo", "ADMIN", "Demo Admin")
        owner = upsert_user(db, "owner@medinexus.demo", "PHARMACY_OWNER", "Demo Owner")
        rajesh = upsert_user(db, "rajesh@shreemedico.in", "PHARMACY_OWNER", "Rajesh Patil")

        # 1. Seed all 120 medicines (bulk prefetch to minimize WAN roundtrips)
        existing_meds = db.query(MedicineMaster).all()
        med_by_pk = {m.id: m for m in existing_meds}
        med_by_ident = {
            (m.salt_composition_canonical, m.strength, m.dosage_form, m.brand_name): m
            for m in existing_meds
        }
        existing_alias_keys = set(
            db.query(MedicineAlias.alias_normalized, MedicineAlias.medicine_id).all()
        )
        meds_by_id: dict[str, MedicineMaster] = {}
        new_aliases: list[MedicineAlias] = []
        for mid, brand, salt, strength, form, mfr, cat, flags in CATALOG:
            crit = "CRITICAL" if "c" in flags else "NORMAL"
            restr = "r" in flags
            cost = _unit_cost(mid, form)
            barcode = f"8901{mid[1:].zfill(3)}001"
            canon = normalize_salt(salt)
            m = med_by_pk.get(mid) or med_by_ident.get((canon, strength, form, brand))
            if not m:
                m = MedicineMaster(
                    id=mid,
                    brand_name=brand,
                    generic_name=salt,
                    salt_composition=salt,
                    salt_composition_canonical=canon,
                    strength=strength,
                    dosage_form=form,
                    pack_size="10 tablets" if form == "tablet" else "1 pack",
                    category=cat,
                    manufacturer=mfr,
                    unit_cost=cost,
                    barcode=barcode,
                    criticality=crit,
                    restricted_substitution=restr,
                )
                db.add(m)
                med_by_pk[mid] = m
            else:
                m.category = cat
                m.manufacturer = mfr
                m.unit_cost = cost
                m.barcode = barcode
                m.criticality = crit
                m.restricted_substitution = restr

            meds_by_id[mid] = m
            for alias_txt in {brand, salt}:
                norm = normalize_text(alias_txt)
                if (norm, m.id) not in existing_alias_keys:
                    existing_alias_keys.add((norm, m.id))
                    new_aliases.append(
                        MedicineAlias(
                            alias_text=alias_txt,
                            alias_normalized=norm,
                            medicine_id=m.id,
                            source="SEED",
                            confirmed=True,
                        )
                    )
        db.flush()
        if new_aliases:
            db.add_all(new_aliases)
            db.flush()

        # 2. Seed all 13 pharmacies (Shree Medico + 12 nearby)
        now = datetime.now(timezone.utc)
        today = date.today()
        ph_objs: dict[str, Pharmacy] = {}
        for idx, (pid, name, addr, area, city, pin, lat, lng, phone, op, cl, open24h, lic) in enumerate(PHARMACIES):
            p = db.get(Pharmacy, pid) or db.query(Pharmacy).filter_by(name=name).first()
            hours = {"opensAt": op, "closesAt": cl, "open24h": open24h}
            settings_payload = (
                {
                    "pharmacyName": name,
                    "address": f"{addr}, {pin}",
                    "licence": lic,
                    "opensAt": op,
                    "closesAt": cl,
                    "software": "Marg-style ERP",
                    "method": "folder",
                    "folder": "D:\\Marg\\Export\\Stock",
                    "schedule": "hourly",
                    "notify": {"inApp": True, "sms": False, "whatsapp": True},
                    "sharing": {"availability": True, "surplus": True, "demand": True},
                    "staff": [
                        {"id": "st-1", "name": "Rajesh Patil", "role": "Owner"},
                        {"id": "st-2", "name": "Sneha More", "role": "Staff"},
                        {"id": "st-3", "name": "Imran Shaikh", "role": "Staff"},
                    ],
                    "onboarded": True,
                    "markedOut": {},
                }
                if pid == "ph-00"
                else None
            )
            if not p:
                p = Pharmacy(
                    id=pid,
                    name=name,
                    license_no=lic,
                    phone=phone,
                    address=addr,
                    area=area,
                    city=city,
                    pincode=pin,
                    lat=lat,
                    lng=lng,
                    geom_wkt=f"POINT({lng} {lat})",
                    opening_hours=hours,
                    settings_json=settings_payload,
                    billing_software="Marg-style ERP",
                    sync_mode="CONNECTOR",
                    consent_given=True,
                    last_sync_at=now - timedelta(minutes=10 + idx * 12),
                )
                db.add(p)
                db.flush()
            else:
                p.area = area
                p.city = city
                p.pincode = pin
                p.lat = lat
                p.lng = lng
                p.opening_hours = hours
                if p.settings_json is None and settings_payload:
                    p.settings_json = settings_payload
                p.last_sync_at = now - timedelta(minutes=10 + idx * 12)

            ph_objs[pid] = p
            if settings.is_postgres:
                db.execute(
                    text(
                        "UPDATE pharmacies SET geom = ST_SetSRID(ST_MakePoint(:lng,:lat),4326)::geography WHERE id=:id"
                    ),
                    {"lng": lng, "lat": lat, "id": p.id},
                )

            for u in (rajesh, owner):
                if not db.query(PharmacyUser).filter_by(pharmacy_id=p.id, user_id=u.id).first():
                    db.add(PharmacyUser(pharmacy_id=p.id, user_id=u.id, role="PHARMACY_OWNER"))

        self_ph = ph_objs["ph-00"]

        # 3. Seed Suppliers
        for sid, sname, lead_days, sphone, moq in SUPPLIERS:
            if not db.get(Supplier, sid):
                db.add(
                    Supplier(
                        id=sid,
                        pharmacy_id=self_ph.id,
                        name=sname,
                        phone=sphone,
                        lead_time_days=lead_days,
                        min_order_quantity=moq,
                        is_active=True,
                    )
                )

        # 4. Prefetch existing StockBatches and SalesDaily keys to avoid thousands of WAN roundtrips
        all_batches = db.query(StockBatch).all()
        batch_by_key = {(b.pharmacy_id, b.medicine_id, b.batch_no): b for b in all_batches}
        existing_sales_keys = set(
            db.query(SalesDaily.pharmacy_id, SalesDaily.medicine_id, SalesDaily.sale_date).all()
        )

        new_batches: list[StockBatch] = []
        new_sales: list[SalesDaily] = []

        # Seed StockBatches + 60-day SalesDaily for ph-00 (Shree Medico)
        for mid, med in meds_by_id.items():
            h = _det_int(mid)
            if mid in PLANTED_SELF_BATCHES:
                batches_spec = PLANTED_SELF_BATCHES[mid]
            else:
                cover = 18 + (h % 45)
                daily_base = 1.5 + (h % 8)
                qty = max(6, round(daily_base * cover))
                batches_spec = [(qty, 140 + (h % 380))]

            for bi, (qty, exp_days) in enumerate(batches_spec):
                bno = f"{mid.upper()}-B{bi + 1}"
                exp_d = today + timedelta(days=exp_days)
                b = batch_by_key.get((self_ph.id, med.id, bno))
                if b:
                    b.quantity = qty
                    b.expiry_date = exp_d
                    b.as_of = now - timedelta(minutes=15)
                else:
                    nb = StockBatch(
                        pharmacy_id=self_ph.id,
                        medicine_id=med.id,
                        batch_no=bno,
                        quantity=qty,
                        expiry_date=exp_d,
                        as_of=now - timedelta(minutes=15),
                    )
                    new_batches.append(nb)
                    batch_by_key[(self_ph.id, med.id, bno)] = nb

            # 60 days sales history (zero for dead stock m109, m119)
            base_rate = 0.0 if mid in ("m109", "m119") else (16.0 if mid == "m01" else 2.0 + (h % 10))
            if base_rate > 0:
                for d_off in range(1, 61):
                    sd = today - timedelta(days=d_off)
                    if (self_ph.id, med.id, sd) in existing_sales_keys:
                        continue
                    existing_sales_keys.add((self_ph.id, med.id, sd))
                    wd_mult = 1.15 if sd.weekday() in (0, 4, 5) else 0.92
                    noise = 0.8 + ((_det_int(f"{mid}:{d_off}") % 40) / 100.0)
                    units = max(0, round(base_rate * wd_mult * noise))
                    new_sales.append(
                        SalesDaily(
                            pharmacy_id=self_ph.id,
                            medicine_id=med.id,
                            sale_date=sd,
                            units_sold=units,
                            open_flag=True,
                            stockout_flag=mid in ("m17", "m29"),
                        )
                    )

        # 5. Seed stock for nearby pharmacies (first 45 meds so search/substitutes/area-map work cleanly)
        core_meds = list(meds_by_id.values())[:45]
        for pid, p in ph_objs.items():
            if pid == "ph-00":
                continue
            for m in core_meds:
                roll = _det_int(f"{pid}:{m.id}") % 100
                qty = 0 if roll < 22 else 4 if roll < 38 else 28 + (roll % 40)
                bno = f"{pid.upper()}-{m.id.upper()}"
                b = batch_by_key.get((p.id, m.id, bno))
                if b:
                    b.quantity = qty
                    b.as_of = p.last_sync_at or now
                else:
                    nb = StockBatch(
                        pharmacy_id=p.id,
                        medicine_id=m.id,
                        batch_no=bno,
                        quantity=qty,
                        expiry_date=today + timedelta(days=180 + (roll * 2)),
                        as_of=p.last_sync_at or now,
                    )
                    new_batches.append(nb)
                    batch_by_key[(p.id, m.id, bno)] = nb
                for d_off in (1, 2):
                    sd = today - timedelta(days=d_off)
                    if (p.id, m.id, sd) not in existing_sales_keys:
                        existing_sales_keys.add((p.id, m.id, sd))
                        new_sales.append(
                            SalesDaily(
                                pharmacy_id=p.id,
                                medicine_id=m.id,
                                sale_date=sd,
                                units_sold=4,
                                open_flag=True,
                                stockout_flag=(qty == 0),
                            )
                        )

        if new_batches:
            db.add_all(new_batches)
        if new_sales:
            db.add_all(new_sales)
        db.flush()

        # 6. Seed Shortage & Expiry Alerts for ph-00
        alert_seeds = [
            ("al-short-m01", self_ph.id, meds_by_id["m01"].id, None, "shortage", "high", "Predicted demand exceeds current stock with 5-day supplier lead time."),
            ("al-short-m26", self_ph.id, meds_by_id["m26"].id, None, "shortage", "high", "Critical insulin running low: only 4 pens remaining."),
            ("al-short-m17", self_ph.id, meds_by_id["m17"].id, None, "shortage", "medium", "Out of stock with ongoing local patient searches."),
            ("al-exp-m40", self_ph.id, meds_by_id["m40"].id, None, "expiry", "high", "48 bottles expiring in 19 days — clear oldest batch or transfer surplus."),
            ("al-exp-m110", self_ph.id, meds_by_id["m110"].id, None, "expiry", "high", "96 strips expiring within 13 days."),
        ]
        for aid, pid, mid, bid, atype, risk, reason in alert_seeds:
            if not db.get(Alert, aid):
                exists_open = (
                    db.query(Alert)
                    .filter_by(pharmacy_id=pid, medicine_id=mid, alert_type=atype, status="open")
                    .first()
                )
                if not exists_open:
                    db.add(
                        Alert(
                            id=aid,
                            pharmacy_id=pid,
                            medicine_id=mid,
                            stock_batch_id=bid,
                            alert_type=atype,
                            risk_level=risk,
                            status="open",
                            reason=reason,
                        )
                    )

        # 7. Seed Reorder Suggestions for ph-00
        reorder_seeds = [
            ("ro-m01", "m01", "sup-3", 70, 16.0, 5, 190, "Demand during 5d lead time + safety exceeds current 70 strips."),
            ("ro-m26", "m26", "sup-4", 4, 2.0, 4, 20, "Critical insulin below reorder point; 4-day lead time."),
            ("ro-m17", "m17", "sup-2", 0, 4.0, 3, 40, "Out of stock — restore 2 weeks cover."),
        ]
        for rid, mid, sid, avail, dmd, lead, qty, expl in reorder_seeds:
            if not db.get(ReorderSuggestion, rid):
                db.add(
                    ReorderSuggestion(
                        id=rid,
                        pharmacy_id=self_ph.id,
                        medicine_id=meds_by_id[mid].id,
                        supplier_id=sid,
                        available_stock=avail,
                        pending_orders=0,
                        daily_demand_estimate=dmd,
                        lead_time_days=lead,
                        review_period_days=7,
                        safety_stock=max(2, round(dmd * 3)),
                        reorder_point=round(dmd * lead + dmd * 3),
                        order_up_to_level=avail + qty,
                        moq=10,
                        pack_size=10,
                        suggested_quantity=qty,
                        status="pending",
                        explanation=expl,
                    )
                )

        # 8. Seed Surplus Listings + Requests
        def _batch_id(pid: str, mid: str) -> str | None:
            b = db.query(StockBatch).filter_by(pharmacy_id=pid, medicine_id=mid).first()
            return b.id if b else None

        surplus_seeds = [
            ("sl-m1", "ph-00", "m109", 30, 420, "at_cost", "No local demand in 4 months"),
            ("sl-n1", "ph-02", "m01", 60, 75, "at_cost", "Over-ordered before monsoon"),
            ("sl-n2", "ph-06", "m26", 6, 110, "at_cost", "Cold chain maintained, 2–8 °C"),
            ("sl-n3", "ph-04", "m14", 24, 58, "discounted", "Excess seasonal stock"),
            ("sl-n4", "ph-03", "m22", 30, 92, "at_cost", "Available for immediate pickup"),
        ]
        for lid, pid, mid, qty, exp_d, pmode, notes in surplus_seeds:
            if not db.get(SurplusListing, lid):
                bid = _batch_id(pid, meds_by_id[mid].id)
                if bid:
                    db.add(
                        SurplusListing(
                            id=lid,
                            pharmacy_id=pid,
                            medicine_id=meds_by_id[mid].id,
                            batch_id=bid,
                            available_quantity=qty,
                            expiry_date=today + timedelta(days=exp_d),
                            status="available",
                            price_mode=pmode,
                            notes=notes,
                        )
                    )
        db.flush()

        if not db.get(SurplusRequest, "rq-1") and db.get(SurplusListing, "sl-m1"):
            db.add(
                SurplusRequest(
                    id="rq-1",
                    listing_id="sl-m1",
                    requesting_pharmacy_id="ph-05",
                    requested_quantity=10,
                    status="requested",
                    note="Can pick up this evening",
                )
            )
        if not db.get(SurplusRequest, "rq-2") and db.get(SurplusListing, "sl-n2"):
            db.add(
                SurplusRequest(
                    id="rq-2",
                    listing_id="sl-n2",
                    requesting_pharmacy_id="ph-00",
                    requested_quantity=3,
                    status="accepted",
                    responded_at=now - timedelta(hours=2),
                    note="Urgent patient requirement",
                )
            )

        # 9. Seed Reservations for ph-00
        res_seeds = [
            ("rs-4821", "anon-patient-4821", "Patient #4821", "m04", 2, 60, "pending", [{"medicine_id": "m04", "name": "Glycomet 500", "qty": 2}, {"medicine_id": "m20", "name": "Telma 40", "qty": 1}]),
            ("rs-4817", "anon-patient-4817", "Patient #4817", "m24", 1, 30, "confirmed", [{"medicine_id": "m24", "name": "Asthalin Inhaler", "qty": 1}]),
            ("rs-4809", "anon-patient-4809", "Patient #4809", "m01", 2, 120, "ready", [{"medicine_id": "m01", "name": "Dolo 650", "qty": 2}, {"medicine_id": "m99", "name": "Allegra 120", "qty": 1}]),
            ("rs-4796", "anon-patient-4796", "Patient #4796", "m26", 1, 60, "fulfilled", [{"medicine_id": "m26", "name": "Lantus SoloStar", "qty": 1}]),
        ]
        for rid, anon_id, pcode, mid, qty, win, st, items in res_seeds:
            if not db.get(Reservation, rid):
                db.add(
                    Reservation(
                        id=rid,
                        pharmacy_id=self_ph.id,
                        medicine_id=meds_by_id[mid].id,
                        anonymous_patient_id=anon_id,
                        patient_code=pcode,
                        quantity=qty,
                        pickup_window_mins=win,
                        items_json=items,
                        status=st,
                        expires_at=(now + timedelta(hours=12)) if st in ("confirmed", "ready") else None,
                        confirmed_at=(now - timedelta(minutes=20)) if st in ("confirmed", "ready", "fulfilled") else None,
                        ready_at=(now - timedelta(minutes=5)) if st == "ready" else None,
                        fulfilled_at=(now - timedelta(hours=1)) if st == "fulfilled" else None,
                    )
                )

        # 10. Seed SearchEvents for Unmet-Demand Insights (respecting >=3 threshold)
        unmet_counts = [("m29", 17), ("m17", 14), ("m26", 11), ("m30", 8), ("m94", 9), ("m60", 6)]
        existing_se = db.query(SearchEvent).filter(SearchEvent.area_cell == self_ph.area_cell, SearchEvent.found.is_(False)).count()
        if existing_se < 40:
            for mid, cnt in unmet_counts:
                for i in range(cnt):
                    db.add(
                        SearchEvent(
                            anon_id=f"anon-se-{mid}-{i}",
                            medicine_id=meds_by_id[mid].id,
                            area_cell=self_ph.area_cell,
                            radius_km=5.0,
                            source="PATIENT_APP",
                            found=False,
                            created_at=now - timedelta(days=i % 25, hours=i % 12),
                        )
                    )

        # 11. Seed Sync Logs & Match Reviews for Sync Screen
        if not db.get(IngestLog, "sy-demo-1"):
            db.add(
                IngestLog(
                    id="sy-demo-1",
                    pharmacy_id=self_ph.id,
                    file_hash="seed-sync-001",
                    source_file="MargExport_Daily.csv",
                    status="PROCESSED",
                    total_rows=120,
                    accepted_rows=120,
                    rejected_rows=0,
                    unmatched_rows=0,
                    review_rows=0,
                    errors=[],
                )
            )
        if not db.get(IngestLog, "sy-demo-2"):
            db.add(
                IngestLog(
                    id="sy-demo-2",
                    pharmacy_id=self_ph.id,
                    file_hash="seed-sync-002",
                    source_file="MargExport_Prev.csv",
                    status="PARTIAL",
                    total_rows=124,
                    accepted_rows=120,
                    rejected_rows=2,
                    unmatched_rows=1,
                    review_rows=1,
                    errors=[{"row": 14, "message": "Expiry date '31/02/2026' is invalid"}],
                )
            )

        review_seeds = [
            ("mm-1", "DOLO-650 TAB 15S", "m01", "Dolo 650", 96),
            ("mm-2", "PAN40 TAB", "m12", "Pan 40", 93),
            ("mm-3", "AZITHRAL-500 3T", "m14", "Azithral 500", 91),
        ]
        for mmid, raw_n, mid, bname, score in review_seeds:
            if not db.get(MedicineMatchReview, mmid):
                db.add(
                    MedicineMatchReview(
                        id=mmid,
                        pharmacy_id=self_ph.id,
                        raw_name=raw_n,
                        normalized_name=normalize_text(raw_n),
                        status="NEEDS_REVIEW",
                        candidates=[
                            {
                                "medicine_id": mid,
                                "brand_name": bname,
                                "salt_composition": meds_by_id[mid].salt_composition,
                                "strength": meds_by_id[mid].strength,
                                "dosage_form": meds_by_id[mid].dosage_form,
                                "score": score,
                            }
                        ],
                    )
                )

        # 12. Seed Digital Mock Prescriptions
        rx_seeds = [
            (
                "RX-2024-1001",
                {
                    "id": "RX-2024-1001",
                    "issuedBy": "Dr. Meera Kulkarni",
                    "clinic": "Kulkarni Diabetes Care, Kalyan West",
                    "issuedOn": "2025-01-14",
                    "items": [
                        {"name": "Glycomet 500", "strength": "500 mg", "form": "tablet", "qty": 60, "duration_days": 30},
                        {"name": "Telma 40", "strength": "40 mg", "form": "tablet", "qty": 30, "duration_days": 30},
                        {"name": "Atorva 10", "strength": "10 mg", "form": "tablet", "qty": 30, "duration_days": 30},
                        {"name": "Ecosprin 75", "strength": "75 mg", "form": "tablet", "qty": 30, "duration_days": 30},
                        {"name": "Pan 40", "strength": "40 mg", "form": "tablet", "qty": 15, "duration_days": 15},
                        {"name": "Lantus SoloStar", "strength": "100 IU/ml", "form": "insulin pen", "qty": 3, "duration_days": 30},
                    ],
                },
            ),
            (
                "RX-2024-1002",
                {
                    "id": "RX-2024-1002",
                    "issuedBy": "Dr. Anil Patwardhan",
                    "clinic": "Sanjeevani Clinic, Kalyan East",
                    "issuedOn": "2025-01-18",
                    "items": [
                        {"name": "Moxikind-CV 625", "strength": "625 mg", "form": "tablet", "qty": 10, "duration_days": 5},
                        {"name": "Dolo 650", "strength": "650 mg", "form": "tablet", "qty": 10, "duration_days": 5},
                        {"name": "Cetzine 10", "strength": "10 mg", "form": "tablet", "qty": 5, "duration_days": 5},
                        {"name": "Pantocid 40", "strength": "40 mg", "form": "tablet", "qty": 5, "duration_days": 5},
                    ],
                },
            ),
            (
                "RX-2024-1003",
                {
                    "id": "RX-2024-1003",
                    "issuedBy": "Dr. Sana Shaikh",
                    "clinic": "NeuroCare Centre, Khadakpada",
                    "issuedOn": "2025-01-20",
                    "items": [
                        {"name": "Levipil 500", "strength": "500 mg", "form": "tablet", "qty": 60, "duration_days": 30},
                        {"name": "Asthalin Inhaler", "strength": "100 mcg", "form": "inhaler", "qty": 1, "duration_days": 30},
                        {"name": "Montair LC", "strength": "10 mg / 5 mg", "form": "tablet", "qty": 30, "duration_days": 30},
                    ],
                },
            ),
            (
                "RX-DEMO-1",
                {
                    "id": "RX-DEMO-1",
                    "issuedBy": "Dr. Meera Kulkarni",
                    "clinic": "Kulkarni Care Clinic, Kalyan",
                    "issuedOn": "2025-02-01",
                    "items": [
                        {"name": "Dolo 650", "strength": "650 mg", "form": "tablet", "qty": 15},
                        {"name": "Pantocid 40", "strength": "40 mg", "form": "tablet", "qty": 15},
                    ],
                },
            ),
        ]
        for code, rx_payload in rx_seeds:
            existing_rx = db.query(MockPrescription).filter_by(prescription_code=code).first()
            if existing_rx:
                existing_rx.payload = rx_payload
            else:
                db.add(MockPrescription(prescription_code=code, payload=rx_payload))

        # Seed mild patient feedback on ph-00
        if db.query(Feedback).filter_by(pharmacy_id=self_ph.id).count() == 0:
            for i in range(6):
                db.add(
                    Feedback(
                        anon_id=f"anon-fb-{i}",
                        pharmacy_id=self_ph.id,
                        medicine_id="m01",
                        available=(i != 4),
                        source="PATIENT_APP",
                    )
                )

        db.commit()
        print("Seed complete (SYNTHETIC DEMO DATA ONLY).")
        print("Demo logins: rajesh@shreemedico.in (OTP 123456), owner@medinexus.demo / DemoPass123")
        print(f"Pharmacies: {len(PHARMACIES)}, Medicines: {len(CATALOG)}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
