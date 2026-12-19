from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MediSyn Backend"
    app_env: str = "dev"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "change-me-in-real-env-minimum-32-bytes-key"
    access_token_expire_minutes: int = 60
    algorithm: str = "HS256"

    database_url: str = "sqlite+pysqlite:///./medinexus_dev.db"
    direct_url: str | None = None
    supabase_url: str | None = None
    supabase_publishable_key: str | None = None
    supabase_secret_key: str | None = None

    cors_origins: str = "https://pharmora-henna.vercel.app,http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
    connector_key_header: str = "X-API-Key"
    allow_public_registration: bool = True
    require_secure_config: bool = False

    # Demo mode: accepts the fixed demo OTP 123456 and returns OTPs in API responses.
    # Automatically disabled when APP_ENV=production.
    demo_mode: bool = True
    otp_ttl_seconds: int = 300
    otp_max_attempts: int = 5

    # Abuse protection
    max_upload_bytes: int = 10 * 1024 * 1024
    rate_limit_enabled: bool = True
    rate_limit_default: str = "300/minute"
    rate_limit_auth: str = "10/minute"
    rate_limit_public_write: str = "30/minute"

    # Trained ML model (M1 XGBoost) integration
    ml_model_enabled: bool = True
    ml_model_path: str | None = None

    # Dev 1 confidence & ranking settings
    # Automated connectors sync often, so their data stays trustworthy longer between
    # syncs than a manual upload whose freshness is unknown.
    confidence_tau_hours_connector: float = 72.0
    confidence_tau_hours_manual: float = 24.0
    stale_sync_hours: float = 24.0
    confidence_feedback_not_available_multiplier: float = 0.4
    confidence_feedback_available_floor: float = 0.9
    confidence_feedback_window_hours: int = 48
    low_stock_days_threshold: float = 2.0
    default_search_radius_km: float = 5.0
    rank_weight_coverage: float = 0.5
    rank_weight_confidence: float = 0.3
    rank_weight_proximity: float = 0.2

    # Dev 2 scheduler & operational settings
    scheduler_enabled: bool = True
    scheduler_timezone: str = "UTC"
    default_reservation_hold_hours: int = 24
    default_surplus_radius_km: float = 5.0
    insights_min_search_threshold: int = 3

    # Optional Gemini Vision OCR fallback for image/scanned prescriptions
    gemini_api_key: str | None = None
    gemini_vision_model: str = "gemini-2.5-flash"

    # Resend email OTP delivery
    resend_api_key: str | None = None
    resend_from_email: str = "Pharmora <onboarding@resend.dev>"

    @field_validator("cors_origins")
    @classmethod
    def strip_spaces(cls, v: str) -> str:
        return ",".join([s.strip().rstrip("/") for s in v.split(",") if s.strip()])

    @property
    def cors_origins_list(self) -> list[str]:
        return [s for s in self.cors_origins.split(",") if s]

    @property
    def demo_enabled(self) -> bool:
        return self.demo_mode and self.app_env.lower() not in ("prod", "production")

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def jwt_algorithm(self) -> str:
        return self.algorithm


settings = Settings()


def get_settings() -> Settings:
    return settings
