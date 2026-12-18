from pydantic import BaseModel


class MedicineCreate(BaseModel):
    brand_name: str
    generic_name: str | None = None
    salt_composition: str
    strength: str
    dosage_form: str
    pack_size: str | None = None
    category: str | None = None
    manufacturer: str | None = None
    unit_cost: float | None = 45.0
    barcode: str | None = None
    criticality: str = "NORMAL"
    restricted_substitution: bool = False


class MedicineOut(BaseModel):
    id: str
    brand_name: str
    generic_name: str | None
    salt_composition: str
    strength: str
    dosage_form: str
    pack_size: str | None
    category: str | None = None
    manufacturer: str | None = None
    unit_cost: float | None = None
    barcode: str | None = None
    criticality: str
    restricted_substitution: bool
    model_config = {"from_attributes": True}


class MedicineSuggestItem(BaseModel):
    medicine_id: str
    brand_name: str
    salt_composition: str
    strength: str
    dosage_form: str
    category: str | None = None
    manufacturer: str | None = None
    criticality: str = "NORMAL"
    restricted_substitution: bool
    score: float


class BarcodeScanRequest(BaseModel):
    barcode: str | None = None
    pharmacy_id: str | None = None


class BarcodeScanResponse(BaseModel):
    medicine: MedicineOut
    suggested_batch_no: str


class AliasCreate(BaseModel):
    alias_text: str
    medicine_id: str
    source: str = "MANUAL_REVIEW"
    confirmed: bool = True


class MatchReviewConfirm(BaseModel):
    medicine_id: str
    save_alias: bool = True
