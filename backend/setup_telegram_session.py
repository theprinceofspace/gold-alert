"""
Advanced alternative to connecting Telegram in the app's Settings tab.
Most people don't need this.

Usage (with TELEGRAM_API_ID and TELEGRAM_API_HASH set in .env):
    python backend/setup_telegram_session.py

Prompts for your phone number and login code, then writes
data/telegram.session. Put that file in the data/ folder next to
docker-compose.yml before starting the container.
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from backend.config import settings


async def main():
    if not settings.TELEGRAM_API_ID or not settings.TELEGRAM_API_HASH:
        print("ERROR: TELEGRAM_API_ID and TELEGRAM_API_HASH must be set in .env")
        sys.exit(1)

    try:
        from telethon import TelegramClient
    except ImportError:
        print("ERROR: telethon not installed. Run: pip install telethon")
        sys.exit(1)

    session_path = "./data/telegram.session"
    os.makedirs("./data", exist_ok=True)

    # Remove any partial session so we start clean
    if os.path.exists(session_path):
        os.remove(session_path)
        print(f"Removed existing session file to start fresh.")

    print(f"Creating Telegram session at {session_path}")
    print("You will be prompted for your phone number and a verification code.\n")

    client = TelegramClient(session_path, settings.TELEGRAM_API_ID, settings.TELEGRAM_API_HASH)

    await client.start()
    me = await client.get_me()
    print(f"\nSuccess! Logged in as: {me.username or me.first_name}")
    print(f"Session saved to: {session_path}")
    print("\nPut the data/ folder next to docker-compose.yml before starting the container.")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
