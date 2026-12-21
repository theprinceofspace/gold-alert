import asyncio
import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from backend.config import settings

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


def setup_scheduler(app_state: dict, db_factory):
    async def run_costco_poll():
        async with db_factory() as db:
            from backend.poller import poll_costco
            await poll_costco(db, app_state)

    async def run_pure_poll():
        async with db_factory() as db:
            from backend.pure_poller import poll_pure
            await poll_pure(db, app_state)

    scheduler.add_job(
        run_costco_poll,
        "interval",
        minutes=settings.POLL_INTERVAL_MINUTES,
        id="costco_poll",
        next_run_time=datetime.now(),
    )

    scheduler.add_job(
        run_pure_poll,
        "interval",
        minutes=settings.PURE_POLL_INTERVAL_MINUTES,
        id="pure_poll",
        next_run_time=datetime.now(),
    )

    logger.info(
        f"Scheduler configured: Costco every {settings.POLL_INTERVAL_MINUTES} min, "
        f"CollectPure every {settings.PURE_POLL_INTERVAL_MINUTES} min"
    )


def start_scheduler():
    scheduler.start()
    logger.info("Scheduler started")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
