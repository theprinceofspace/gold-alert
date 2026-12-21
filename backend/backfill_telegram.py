"""
Fetch recent messages from the AI Precious Metals Alerts channel and
upsert any parsed AI prices into the database.

Usage:
    python3.11 backend/backfill_telegram.py [--limit 50]
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from backend.config import settings
from backend.models import init_db, AsyncSessionLocal
from backend.telegram_listener import parse_ai_message
from backend import crud


async def backfill(limit: int = 50):
    from telethon import TelegramClient

    print(f"Connecting to Telegram...")
    client = TelegramClient(
        settings.TELEGRAM_SESSION_PATH,
        settings.TELEGRAM_API_ID,
        settings.TELEGRAM_API_HASH,
    )

    await client.connect()
    if not await client.is_user_authorized():
        print("ERROR: Not authorized. Run setup_telegram_session.py first.")
        return

    print(f"Fetching last {limit} messages from channel {settings.TELEGRAM_CHANNEL_ID}...")
    messages = await client.get_messages(settings.TELEGRAM_CHANNEL_ID, limit=limit)
    print(f"Got {len(messages)} messages.")

    await init_db()

    parsed_count = 0
    skipped_count = 0

    async with AsyncSessionLocal() as db:
        for msg in messages:
            text = msg.text or ""
            if not text:
                continue

            # Store raw message if not already present
            if not await crud.message_exists(db, msg.id):
                parsed = parse_ai_message(text)
                await crud.save_telegram_message(
                    db, msg.id, str(settings.TELEGRAM_CHANNEL_ID), text, parsed=bool(parsed)
                )
                if parsed:
                    ai_data = {
                        "part_number": parsed["sku"],
                        "product_name": parsed["product_name"],
                        "costco_price": parsed.get("costco_price"),
                        "ai_price": parsed.get("ai_price"),
                        "ai_profit_pct": parsed.get("ai_profit_pct"),
                        "current_status": parsed["current_status"],
                        "last_seen": msg.date.replace(tzinfo=None),
                    }
                    await crud.upsert_ai_price(db, ai_data)
                    parsed_count += 1
                    print(f"  [parsed] {parsed['current_status']:11s} SKU {parsed['sku']} — {parsed['product_name'][:55]}")
                    print(f"            Costco ${parsed.get('costco_price'):,.2f}  AI ${parsed.get('ai_price'):,.2f}  ({parsed.get('ai_profit_pct')}%)")
            else:
                skipped_count += 1

    print(f"\nDone: {parsed_count} AI prices upserted, {skipped_count} messages already in DB.")
    await client.disconnect()


if __name__ == "__main__":
    limit = 50
    if "--limit" in sys.argv:
        idx = sys.argv.index("--limit")
        limit = int(sys.argv[idx + 1])
    asyncio.run(backfill(limit))
