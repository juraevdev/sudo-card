from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET_KEY = "dev-only-change-me-uznext-ecard"
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["dev", "prod"] = "dev"
    secret_key: str = DEV_SECRET_KEY
    # Admin API is disabled while this is empty.
    admin_api_key: str = ""
    database_url: str = "sqlite:///./ecard.db"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days
    algorithm: str = "HS256"
    qr_prefix: str = "UZN"
    # Live QR tokens expire after this many seconds (replay window).
    qr_ttl_seconds: int = 30
    # Card validity dates are evaluated in this zone, not the server's local one.
    timezone: str = "Asia/Tashkent"
    # Comma-separated browser origins. Empty disables CORS (mobile clients only).
    cors_origins: str = ""
    # Demo organization/person/scanner on an empty database. Always off in prod.
    seed_demo: bool = True

    models_dir: Path = BASE_DIR / "models"
    face_match_threshold: float = 0.45
    face_model_name: str = "sface_2021dec"
    pending_scan_ttl_minutes: int = 30
    matched_scan_retention_days: int = 30
    max_upload_bytes: int = 10 * 1024 * 1024
    max_image_pixels: int = 25_000_000
    max_image_side_before_decode: int = 4096
    scan_rate_limit_per_minute: int = 60
    activation_code_ttl_hours: int = 72
    embedding_dim: int = 128

    @model_validator(mode="after")
    def _check_prod(self) -> "Settings":
        if self.environment == "prod":
            if self.secret_key == DEV_SECRET_KEY or len(self.secret_key) < 32:
                raise ValueError("SECRET_KEY must be set to a random string of 32+ characters in prod")
            if self.admin_api_key and len(self.admin_api_key) < 32:
                raise ValueError("ADMIN_API_KEY must be 32+ characters in prod")
            self.seed_demo = False
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
