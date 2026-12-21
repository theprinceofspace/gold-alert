"""
Settings that can be changed from the web UI (Settings tab).

Values saved in the UI are stored in the app's database (table app_settings)
and take priority. Anything not set in the UI falls back to .env, so existing
installs keep working unchanged.
"""
import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import select

from backend.config import settings
from backend.models import AppSetting

logger = logging.getLogger(__name__)

# Keys stored in the database
PUSHOVER_APP_TOKEN = "pushover_app_token"
PUSHOVER_USER_KEY = "pushover_user_key"
TELEGRAM_API_ID = "telegram_api_id"
TELEGRAM_API_HASH = "telegram_api_hash"
TELEGRAM_ACCOUNT = "telegram_account"  # display name of the connected account

_cache: dict[str, str] = {}


async def load(db) -> None:
    """Load all saved settings into memory. Called once at startup."""
    result = await db.execute(select(AppSetting))
    _cache.clear()
    for row in result.scalars().all():
        if row.value:
            _cache[row.key] = row.value


async def save(db, values: dict[str, Optional[str]]) -> None:
    """Save settings. A value of None or "" removes the saved setting."""
    for key, value in values.items():
        result = await db.execute(select(AppSetting).where(AppSetting.key == key))
        row = result.scalar_one_or_none()
        value = (value or "").strip()
        if value:
            if row:
                row.value = value
                row.updated_at = datetime.utcnow()
            else:
                db.add(AppSetting(key=key, value=value, updated_at=datetime.utcnow()))
            _cache[key] = value
        else:
            if row:
                await db.delete(row)
            _cache.pop(key, None)
    await db.commit()


def get(key: str) -> Optional[str]:
    return _cache.get(key)


# --- Effective values (UI first, then .env) ---

def pushover_token() -> Optional[str]:
    return _cache.get(PUSHOVER_APP_TOKEN) or settings.PUSHOVER_APP_TOKEN


def pushover_user_key() -> Optional[str]:
    return _cache.get(PUSHOVER_USER_KEY) or settings.PUSHOVER_USER_KEY


def user_key_for(user) -> Optional[str]:
    """A person's own key if they set one, otherwise the key from Settings."""
    return (getattr(user, "pushover_user_key", None) or None) or pushover_user_key()


def pushover_source() -> Optional[str]:
    if _cache.get(PUSHOVER_APP_TOKEN):
        return "app"
    if settings.PUSHOVER_APP_TOKEN:
        return "env"
    return None


def telegram_api_id() -> Optional[int]:
    raw = _cache.get(TELEGRAM_API_ID)
    if raw:
        try:
            return int(raw)
        except ValueError:
            logger.warning("Saved Telegram API ID is not a number; ignoring it")
    return settings.TELEGRAM_API_ID


def telegram_api_hash() -> Optional[str]:
    return _cache.get(TELEGRAM_API_HASH) or settings.TELEGRAM_API_HASH


def telegram_credentials_set() -> bool:
    return bool(telegram_api_id() and telegram_api_hash())


def mask(value: Optional[str]) -> Optional[str]:
    """Show only the last 4 characters of a secret."""
    if not value:
        return None
    return "•" * 6 + value[-4:] if len(value) > 4 else "•" * len(value)
