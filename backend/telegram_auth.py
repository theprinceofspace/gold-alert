"""
Telegram login from the web UI, replacing the old setup_telegram_session.py step.

Flow:
  1. save API ID + hash         (save_credentials)
  2. send a login code to phone (send_code)
  3. enter the code             (verify_code)
  4. enter 2-step password, only if the account has one (verify_password)

On success the session file is written to TELEGRAM_SESSION_PATH and the
listener is restarted. Phone numbers, codes and passwords are never stored;
they're only passed to Telegram.
"""
import asyncio
import logging
import os
from typing import Optional

from backend.config import settings
from backend import app_settings

logger = logging.getLogger(__name__)


class TelegramSetupError(Exception):
    """An error with a message that's safe and useful to show in the UI."""


# The in-progress login, kept in memory between steps
_pending: dict = {}
_lock = asyncio.Lock()


def _friendly(e: Exception) -> str:
    from telethon import errors

    if isinstance(e, errors.ApiIdInvalidError):
        return "Telegram didn't accept that API ID and hash. Double-check them at my.telegram.org."
    if isinstance(e, errors.PhoneNumberInvalidError):
        return "That phone number doesn't look right. Include the country code, like +1 555 123 4567."
    if isinstance(e, errors.PhoneNumberBannedError):
        return "Telegram says this phone number is banned."
    if isinstance(e, errors.PhoneNumberUnoccupiedError):
        return "There's no Telegram account for this phone number yet. Sign up in the Telegram app first."
    if isinstance(e, errors.PhoneCodeInvalidError):
        return "That code isn't right. Check the latest message from Telegram and try again."
    if isinstance(e, errors.PhoneCodeExpiredError):
        return "That code has expired. Click 'Send a new code' to get another one."
    if isinstance(e, errors.PasswordHashInvalidError):
        return "That password isn't right. It's your Telegram two-step verification password."
    if isinstance(e, errors.FloodWaitError):
        minutes = max(1, round(getattr(e, "seconds", 60) / 60))
        return f"Telegram is limiting login attempts. Try again in about {minutes} minute(s)."
    if isinstance(e, (ConnectionError, OSError, asyncio.IncompleteReadError, asyncio.TimeoutError)):
        logger.warning(f"Couldn't reach Telegram: {e!r}")
        return "Couldn't reach Telegram. Check that this server has internet access and try again."
    logger.exception("Telegram setup error", exc_info=e)
    return f"Telegram returned an error: {e}"


async def _discard_pending():
    client = _pending.pop("client", None)
    _pending.clear()
    if client is not None:
        try:
            await client.disconnect()
        except Exception:
            pass


def session_file_exists() -> bool:
    path = settings.TELEGRAM_SESSION_PATH
    return os.path.exists(path) or os.path.exists(path + ".session")


async def save_credentials(db, api_id: str, api_hash: str) -> None:
    api_id = (api_id or "").strip()
    api_hash = (api_hash or "").strip()
    if not api_id.isdigit():
        raise TelegramSetupError("The API ID should be a number (shown as 'App api_id' on my.telegram.org).")
    if len(api_hash) != 32:
        raise TelegramSetupError("The API hash should be 32 characters (shown as 'App api_hash' on my.telegram.org).")
    await app_settings.save(db, {
        app_settings.TELEGRAM_API_ID: api_id,
        app_settings.TELEGRAM_API_HASH: api_hash,
    })


async def send_code(app_state: dict, phone: str) -> None:
    from telethon import TelegramClient
    from backend.telegram_listener import stop_telegram_listener

    phone = "".join(ch for ch in (phone or "") if ch.isdigit() or ch == "+")
    if len(phone.lstrip("+")) < 7:
        raise TelegramSetupError("Enter your full phone number, including the country code.")
    if not app_settings.telegram_credentials_set():
        raise TelegramSetupError("Save your API ID and API hash first.")

    async with _lock:
        await _discard_pending()
        # The listener holds the session file open; stop it while logging in.
        await stop_telegram_listener(app_state, status="connecting")
        os.makedirs(os.path.dirname(settings.TELEGRAM_SESSION_PATH) or ".", exist_ok=True)

        client = TelegramClient(
            settings.TELEGRAM_SESSION_PATH,
            app_settings.telegram_api_id(),
            app_settings.telegram_api_hash(),
        )
        try:
            await asyncio.wait_for(client.connect(), timeout=30)
            sent = await asyncio.wait_for(client.send_code_request(phone), timeout=30)
        except asyncio.TimeoutError:
            try:
                await client.disconnect()
            except Exception:
                pass
            app_state["telegram_listener_status"] = "not_connected"
            raise TelegramSetupError(
                "Couldn't reach Telegram. Check that this server has internet access and try again."
            )
        except Exception as e:
            try:
                await client.disconnect()
            except Exception:
                pass
            app_state["telegram_listener_status"] = "not_connected"
            raise TelegramSetupError(_friendly(e))

        _pending.update(client=client, phone=phone, phone_code_hash=sent.phone_code_hash)


async def verify_code(db, app_state: dict, db_factory, code: str) -> dict:
    """Returns {"needs_password": True} or {"connected": True, "account": name}."""
    from telethon import errors

    code = "".join(ch for ch in (code or "") if ch.isdigit())
    if not code:
        raise TelegramSetupError("Enter the code Telegram sent you.")

    async with _lock:
        client = _pending.get("client")
        if client is None:
            raise TelegramSetupError("Your login session expired. Click 'Send code' to start again.")
        try:
            await client.sign_in(
                phone=_pending["phone"], code=code, phone_code_hash=_pending["phone_code_hash"]
            )
        except errors.SessionPasswordNeededError:
            return {"needs_password": True}
        except Exception as e:
            raise TelegramSetupError(_friendly(e))
        return await _finish(db, app_state, db_factory)


async def verify_password(db, app_state: dict, db_factory, password: str) -> dict:
    if not password:
        raise TelegramSetupError("Enter your two-step verification password.")

    async with _lock:
        client = _pending.get("client")
        if client is None:
            raise TelegramSetupError("Your login session expired. Click 'Send code' to start again.")
        try:
            await client.sign_in(password=password)
        except Exception as e:
            raise TelegramSetupError(_friendly(e))
        return await _finish(db, app_state, db_factory)


async def _finish(db, app_state: dict, db_factory) -> dict:
    from backend.telegram_listener import start_telegram_listener

    client = _pending["client"]
    me = await client.get_me()
    name = " ".join(p for p in [me.first_name, me.last_name] if p) or me.username or "Telegram account"
    await app_settings.save(db, {app_settings.TELEGRAM_ACCOUNT: name})
    await _discard_pending()  # disconnects and releases the session file
    await start_telegram_listener(app_state, db_factory)
    logger.info("Telegram connected from the web UI")
    return {"connected": True, "account": name}


async def cancel(app_state: dict, db_factory) -> None:
    """Abandon a login in progress and put the listener back as it was."""
    from backend.telegram_listener import start_telegram_listener

    async with _lock:
        await _discard_pending()
    await start_telegram_listener(app_state, db_factory)


async def disconnect(db, app_state: dict) -> None:
    """Log out of Telegram and delete the session. API ID/hash are kept."""
    from telethon import TelegramClient
    from backend.telegram_listener import stop_telegram_listener

    async with _lock:
        await _discard_pending()
        await stop_telegram_listener(app_state, status="not_connected")

        if session_file_exists() and app_settings.telegram_credentials_set():
            client = TelegramClient(
                settings.TELEGRAM_SESSION_PATH,
                app_settings.telegram_api_id(),
                app_settings.telegram_api_hash(),
            )
            try:
                await client.connect()
                if await client.is_user_authorized():
                    await client.log_out()  # also deletes the session file
            except Exception as e:
                logger.warning(f"Telegram log out failed, removing session anyway: {e}")
            finally:
                try:
                    await client.disconnect()
                except Exception:
                    pass

        for path in (settings.TELEGRAM_SESSION_PATH, settings.TELEGRAM_SESSION_PATH + ".session"):
            if os.path.exists(path):
                os.remove(path)

        await app_settings.save(db, {app_settings.TELEGRAM_ACCOUNT: None})


async def forget_credentials(db, app_state: dict) -> None:
    await disconnect(db, app_state)
    await app_settings.save(db, {
        app_settings.TELEGRAM_API_ID: None,
        app_settings.TELEGRAM_API_HASH: None,
    })
    app_state["telegram_listener_status"] = "disabled"


def status(app_state: dict) -> dict:
    listener = app_state.get("telegram_listener_status", "unknown")
    connected = listener in ("ok", "reconnecting")
    account = app_settings.get(app_settings.TELEGRAM_ACCOUNT)
    return {
        "credentials_set": app_settings.telegram_credentials_set(),
        "credentials_source": "app" if app_settings.get(app_settings.TELEGRAM_API_ID) else (
            "env" if settings.TELEGRAM_API_ID else None
        ),
        "api_id": str(app_settings.telegram_api_id()) if app_settings.telegram_api_id() else None,
        "api_hash_masked": app_settings.mask(app_settings.telegram_api_hash()),
        "connected": connected,
        "account": account if connected else None,
        "listener_status": listener,
        "login_in_progress": "client" in _pending,
    }
