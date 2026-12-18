
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "MediNexus Backend"
    app_env: str = "dev"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "change-me-in-real-env"
    access_token_expire_minutes: int = 60
    algorithm: str = "HS256"
    database_url: str = "sqlite+pysqlite:///./medinexus_dev.db"
    direct_url: str | None = None
    supabase_url: str | None = None
    supabase_publishable_key: str | None = None
    supabase_secret_key: str | None = None
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    connector_key_header: str = "X-API-Key"
    allow_public_registration: bool = True
    require_secure_config: bool = False

    confidence_tau_hours_connector: float = 48.0
    confidence_tau_hours_manual: float = 120.0
    confidence_feedback_not_available_multiplier: float = 0.4
    confidence_feedback_available_floor: float = 0.9
    confidence_feedback_window_hours: int = 48
    low_stock_days_threshold: float = 2.0
    default_search_radius_km: float = 5.0
    rank_weight_coverage: float = 0.5
    rank_weight_confidence: float = 0.3
    rank_weight_proximity: float = 0.2

    @field_validator("cors_origins")
    @classmethod
    def strip_spaces(cls, v: str) -> str:
        return ",".join([s.strip() for s in v.split(",") if s.strip()])

    @property
    def cors_origins_list(self) -> list[str]:
        return [s for s in self.cors_origins.split(",") if s]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

settings = Settings()
