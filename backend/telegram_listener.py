import asyncio
import re
import logging
from datetime import datetime
from typing import Optional

from backend.config import settings
from backend import app_settings

logger = logging.getLogger(__name__)


def parse_ai_message(text: str) -> Optional[dict]:
    # Strip Telegram bold/underline markers only (not single * which can appear in values)
    text = text.replace("**", "").replace("__", "")

    if "METALS STOCK CHANGE" not in text:
        logger.debug(f"Not an AI message: {text[:80]!r}")
        return None

    def extract(label: str) -> Optional[str]:
        match = re.search(rf"{label}\s*::\s*(.+)", text)
        return match.group(1).strip() if match else None

    product = extract("Product")
    sku_raw = extract("SKU")
    previous = extract("Previous")
    current = extract("Current")
    costco_price_str = extract("Costco Price")
    our_price_str = extract("Our Price")
    profit_pct_str = extract("Profit %")

    # SKU is formatted as a markdown link: [1234567](https://costco.com/...)
    # Extract just the number from inside the brackets
    sku = None
    if sku_raw:
        link_match = re.match(r'\[([^\]]+)\]', sku_raw)
        sku = link_match.group(1) if link_match else sku_raw

    if not all([sku, product, current, costco_price_str, our_price_str]):
        missing = [k for k, v in {"SKU": sku, "Product": product, "Current": current,
                                   "Costco Price": costco_price_str, "Our Price": our_price_str}.items() if not v]
        logger.warning(f"AI message has header but missing fields: {missing}\nFull message:\n{text}")
        return None

    logger.info(f"AI message parsed OK: SKU={sku} status={current} price={our_price_str}")

    def parse_price(s: str) -> Optional[float]:
        s = s.strip()
        if s.upper() in ("N/A", "NA", "—", "-"):
            return None
        try:
            return float(s.replace("$", "").replace(",", "").strip())
        except Exception:
            return None

    def parse_pct(s: str) -> Optional[float]:
        try:
            return float(s.replace("%", "").strip())
        except Exception:
            return None

    return {
        "sku": sku,
        "product_name": product,
        "current_status": current,
        "previous_status": previous,
        "costco_price": parse_price(costco_price_str),
        "ai_price": parse_price(our_price_str),
        "ai_profit_pct": parse_pct(profit_pct_str) if profit_pct_str else None,
        "message_text": text,
    }


async def handle_parsed_message(db, parsed: dict, message_id: int, channel_id):
    from backend import crud, notifier

    logger.info(f"AI price update: SKU={parsed['sku']} status={parsed['current_status']} price={parsed.get('ai_price')}")

    ai_data = {
        "part_number": parsed["sku"],
        "product_name": parsed["product_name"],
        "costco_price": parsed.get("costco_price"),
        "ai_price": parsed.get("ai_price"),
        "ai_profit_pct": parsed.get("ai_profit_pct"),
        "current_status": parsed["current_status"],
        "last_seen": datetime.utcnow(),
    }
    await crud.upsert_ai_price(db, ai_data)

    if parsed["current_status"] == "IN STOCK":
        item = await crud.get_item_by_part_number(db, parsed["sku"])
        if item:
            from backend.poller import fetch_spot_price
            spot = await fetch_spot_price(db)
            if spot:
                await notifier.notify_ai_price(db, item, parsed, spot)


_listener_task: Optional[asyncio.Task] = None
_listener_client = None


async def start_telegram_listener(app_state: dict, db_factory):
    """Start the listener in the background (replacing any running one)."""
    global _listener_task
    await stop_telegram_listener(app_state)
    _listener_task = asyncio.create_task(_run_listener(app_state, db_factory))


async def stop_telegram_listener(app_state: dict, status: str = "disabled"):
    """Stop the listener and release the session file."""
    global _listener_task, _listener_client
    if _listener_client is not None:
        try:
            await _listener_client.disconnect()
        except Exception:
            pass
        _listener_client = None
    if _listener_task is not None and not _listener_task.done():
        _listener_task.cancel()
        try:
            await _listener_task
        except (asyncio.CancelledError, Exception):
            pass
    _listener_task = None
    app_state["telegram_listener_status"] = status


async def _run_listener(app_state: dict, db_factory):
    global _listener_client
    api_id = app_settings.telegram_api_id()
    api_hash = app_settings.telegram_api_hash()

    if not api_id or not api_hash:
        logger.info("Telegram not set up - listener disabled (connect it in Settings)")
        app_state["telegram_listener_status"] = "disabled"
        return

    try:
        from telethon import TelegramClient, events
    except ImportError:
        logger.error("Telethon not installed - telegram listener disabled")
        app_state["telegram_listener_status"] = "disabled"
        return

    while True:
        try:
            client = TelegramClient(settings.TELEGRAM_SESSION_PATH, api_id, api_hash)
            _listener_client = client

            @client.on(events.NewMessage(chats=settings.TELEGRAM_CHANNEL_ID))
            async def handler(event):
                text = event.message.text or ""
                message_id = event.message.id
                channel_id = str(settings.TELEGRAM_CHANNEL_ID)

                async with db_factory() as db:
                    from backend import crud
                    if await crud.message_exists(db, message_id):
                        return

                    parsed = parse_ai_message(text)
                    await crud.save_telegram_message(db, message_id, channel_id, text, parsed=bool(parsed))

                    if parsed:
                        try:
                            await handle_parsed_message(db, parsed, message_id, channel_id)
                        except Exception as e:
                            logger.error(f"handle_parsed_message failed for msg {message_id}: {e}", exc_info=True)

                    app_state["last_telegram_message"] = datetime.utcnow()
                    await crud.set_poll_status(db, "last_telegram_message", datetime.utcnow().isoformat())

            await client.connect()

            if not await client.is_user_authorized():
                logger.info("Telegram is not logged in yet - connect it in Settings")
                app_state["telegram_listener_status"] = "not_connected"
                await client.disconnect()
                _listener_client = None
                return

            app_state["telegram_listener_status"] = "ok"
            logger.info("Telegram listener started and authorized")
            await client.run_until_disconnected()
            logger.info("Telegram listener disconnected, will reconnect")

        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error(f"Telegram listener error: {e}")

        app_state["telegram_listener_status"] = "reconnecting"
        await asyncio.sleep(30)
