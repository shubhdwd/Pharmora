from datetime import date
from pydantic import BaseModel


class UnmetDemandItem(BaseModel):
    medicine_id: str
    medicine_name: str
    area_code: str
    unsuccessful_searches: int
    total_searches: int
    unmet_ratio: float
    currently_available_in_area: bool


class DailyDemandTrendPoint(BaseModel):
    date: date
    unsuccessful_searches: int
    total_searches: int


class AreaDemandInsight(BaseModel):
    area_code: str
    unsuccessful_searches: int
    total_searches: int


class MedicineUnmetDemandDetail(BaseModel):
    medicine_id: str
    medicine_name: str
    privacy_threshold: int
    total_unsuccessful_searches: int
    total_searches: int
    area_breakdown: list[AreaDemandInsight]
    daily_trend: list[DailyDemandTrendPoint]


class InsightsSummaryResponse(BaseModel):
    area_code: str
    window_days: int
    privacy_threshold: int
    qualifying_medicines_count: int
    total_unsuccessful_searches: int
    top_unmet_medicines: list[UnmetDemandItem]
