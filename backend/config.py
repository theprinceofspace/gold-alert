from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Optional


class Settings(BaseSettings):
    POLL_INTERVAL_MINUTES: int = 5
    SPOT_CACHE_MINUTES: int = 15
    TELEGRAM_POLL_SECONDS: int = 60
    PURE_POLL_INTERVAL_MINUTES: int = 15
    PURE_SELLER_FEE_PCT: float = 0.75
    AI_PRICE_STALE_DAYS: int = 30

    DATABASE_URL: str = "sqlite+aiosqlite:///./data/goldbot.db"

    PUSHOVER_APP_TOKEN: Optional[str] = None
    PUSHOVER_USER_KEY: Optional[str] = None

    TELEGRAM_API_ID: Optional[int] = None
    TELEGRAM_API_HASH: Optional[str] = None

    @field_validator("TELEGRAM_API_ID", mode="before")
    @classmethod
    def empty_str_to_none_int(cls, v):
        if v == "" or v is None:
            return None
        return v

    @field_validator("TELEGRAM_API_HASH", "PUSHOVER_APP_TOKEN", "PUSHOVER_USER_KEY", mode="before")
    @classmethod
    def empty_str_to_none_str(cls, v):
        return None if v == "" else v
    TELEGRAM_CHANNEL_ID: int = -1003926289440
    TELEGRAM_SESSION_PATH: str = "/app/data/telegram.session"

    ADMIN_PASSWORD: Optional[str] = None

    HOST: str = "0.0.0.0"
    PORT: int = 1969

    COSTCO_API_URL: str = "https://gold.seats.aero/api/items"
    SPOT_API_URL: str = "https://api.gold-api.com/price"  # /{XAU|XAG|XPT}

    HIGH_PRIORITY_PREMIUM_THRESHOLD_PCT: float = 3.0

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
