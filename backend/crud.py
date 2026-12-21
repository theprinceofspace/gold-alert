import json
from datetime import datetime, timedelta
from typing import Optional, List
from sqlalchemy import select, update, delete, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.models import (
    Item, AiPrice, PurePrice, TelegramMessage, SpotPrice,
    User, AlertConfig, AlertHistory, PollStatus
)


# --- Items ---

async def get_all_items(db: AsyncSession) -> List[Item]:
    result = await db.execute(select(Item))
    return result.scalars().all()


async def get_item_by_part_number(db: AsyncSession, part_number: str) -> Optional[Item]:
    result = await db.execute(select(Item).where(Item.part_number == part_number))
    return result.scalar_one_or_none()


async def upsert_item(db: AsyncSession, data: dict) -> Item:
    result = await db.execute(select(Item).where(Item.id == data["id"]))
    item = result.scalar_one_or_none()

    if item is None:
        item = Item(**data)
        db.add(item)
    else:
        for k, v in data.items():
            setattr(item, k, v)

    await db.commit()
    await db.refresh(item)
    return item


# --- AI Prices ---

async def get_all_ai_prices(db: AsyncSession) -> List[AiPrice]:
    result = await db.execute(select(AiPrice))
    return result.scalars().all()


async def get_ai_price_by_part_number(db: AsyncSession, part_number: str) -> Optional[AiPrice]:
    result = await db.execute(select(AiPrice).where(AiPrice.part_number == part_number))
    return result.scalar_one_or_none()


async def upsert_ai_price(db: AsyncSession, data: dict) -> AiPrice:
    result = await db.execute(select(AiPrice).where(AiPrice.part_number == data["part_number"]))
    ai = result.scalar_one_or_none()

    if ai is None:
        ai = AiPrice(**data)
        db.add(ai)
    else:
        for k, v in data.items():
            setattr(ai, k, v)

    await db.commit()
    await db.refresh(ai)
    return ai


# --- Pure Prices ---

async def get_all_pure_prices(db: AsyncSession) -> List[PurePrice]:
    result = await db.execute(select(PurePrice))
    return result.scalars().all()


async def get_pure_price_by_part_number(db: AsyncSession, part_number: str) -> Optional[PurePrice]:
    result = await db.execute(select(PurePrice).where(PurePrice.part_number == part_number))
    return result.scalar_one_or_none()


async def upsert_pure_price(db: AsyncSession, data: dict) -> PurePrice:
    result = await db.execute(select(PurePrice).where(PurePrice.part_number == data["part_number"]))
    pp = result.scalar_one_or_none()

    if pp is None:
        pp = PurePrice(**data)
        db.add(pp)
    else:
        for k, v in data.items():
            setattr(pp, k, v)

    await db.commit()
    await db.refresh(pp)
    return pp


# --- Spot Prices ---

async def get_spot_history(db: AsyncSession, hours: int = 24) -> list:
    cutoff = datetime.utcnow() - timedelta(hours=hours)
    result = await db.execute(
        select(SpotPrice)
        .where(SpotPrice.fetched_at >= cutoff)
        .order_by(SpotPrice.fetched_at.asc())
    )
    return result.scalars().all()


async def get_latest_spot_price(db: AsyncSession) -> Optional[SpotPrice]:
    result = await db.execute(
        select(SpotPrice).order_by(SpotPrice.fetched_at.desc()).limit(1)
    )
    return result.scalar_one_or_none()


async def save_spot_price(db: AsyncSession, gold: float, silver: float, platinum: float) -> SpotPrice:
    sp = SpotPrice(gold_usd=gold, silver_usd=silver, platinum_usd=platinum, fetched_at=datetime.utcnow())
    db.add(sp)
    await db.commit()
    await db.refresh(sp)
    return sp


# --- Telegram Messages ---

async def get_unmatched_telegram_messages(db: AsyncSession) -> List[TelegramMessage]:
    result = await db.execute(
        select(TelegramMessage).where(TelegramMessage.parsed == False)
    )
    return result.scalars().all()


async def get_telegram_messages(db: AsyncSession, limit: int = 50) -> List[TelegramMessage]:
    result = await db.execute(
        select(TelegramMessage).order_by(TelegramMessage.received_at.desc()).limit(limit)
    )
    return result.scalars().all()


async def message_exists(db: AsyncSession, message_id: int) -> bool:
    result = await db.execute(
        select(TelegramMessage.id).where(TelegramMessage.message_id == message_id)
    )
    return result.scalar_one_or_none() is not None


async def save_telegram_message(
    db: AsyncSession, message_id: int, channel_id: str, text: str, parsed: bool
) -> TelegramMessage:
    msg = TelegramMessage(
        message_id=message_id,
        channel_id=str(channel_id),
        text=text,
        parsed=parsed,
        received_at=datetime.utcnow(),
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return msg


# --- Users ---

async def get_users(db: AsyncSession) -> List[User]:
    result = await db.execute(
        select(User).options(selectinload(User.alert_configs))
    )
    return result.scalars().all()


async def get_user(db: AsyncSession, user_id: int) -> Optional[User]:
    result = await db.execute(
        select(User).where(User.id == user_id).options(selectinload(User.alert_configs))
    )
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, username: str, pushover_user_key: str = None,
                      pushover_app_token: str = None) -> User:
    user = User(
        username=username,
        pushover_user_key=pushover_user_key,
        pushover_app_token=pushover_app_token,
        created_at=datetime.utcnow(),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def update_user(db: AsyncSession, user_id: int, data: dict) -> Optional[User]:
    user = await get_user(db, user_id)
    if not user:
        return None
    for k, v in data.items():
        if v is not None:
            setattr(user, k, v)
    await db.commit()
    return await get_user(db, user_id)


async def delete_user(db: AsyncSession, user_id: int) -> bool:
    user = await get_user(db, user_id)
    if not user:
        return False
    await db.delete(user)
    await db.commit()
    return True


# --- Alert Configs ---

async def upsert_alert_config(db: AsyncSession, user_id: int, data: dict) -> AlertConfig:
    result = await db.execute(
        select(AlertConfig).where(AlertConfig.user_id == user_id)
    )
    config = result.scalar_one_or_none()

    if config is None:
        config = AlertConfig(user_id=user_id, **data)
        db.add(config)
    else:
        for k, v in data.items():
            setattr(config, k, v)

    await db.commit()
    await db.refresh(config)
    return config


# --- Alert History ---

async def get_alert_history(db: AsyncSession, limit: int = 100, offset: int = 0) -> List[AlertHistory]:
    result = await db.execute(
        select(AlertHistory).order_by(AlertHistory.sent_at.desc()).offset(offset).limit(limit)
    )
    return result.scalars().all()


async def recent_alert_exists(
    db: AsyncSession, user_id: int, item_id: str, minutes: int = 60
) -> bool:
    cutoff = datetime.utcnow() - timedelta(minutes=minutes)
    result = await db.execute(
        select(AlertHistory.id).where(
            AlertHistory.user_id == user_id,
            AlertHistory.item_id == item_id,
            AlertHistory.sent_at >= cutoff,
        )
    )
    return result.scalar_one_or_none() is not None


async def save_alert_history(db: AsyncSession, data: dict) -> AlertHistory:
    record = AlertHistory(**data, sent_at=datetime.utcnow())
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


# --- Poll Status ---

async def set_poll_status(db: AsyncSession, key: str, value: str):
    result = await db.execute(select(PollStatus).where(PollStatus.key == key))
    ps = result.scalar_one_or_none()
    if ps is None:
        ps = PollStatus(key=key, value=value, updated_at=datetime.utcnow())
        db.add(ps)
    else:
        ps.value = value
        ps.updated_at = datetime.utcnow()
    await db.commit()


async def get_poll_status(db: AsyncSession, key: str) -> Optional[str]:
    result = await db.execute(select(PollStatus).where(PollStatus.key == key))
    ps = result.scalar_one_or_none()
    return ps.value if ps else None


async def get_counts(db: AsyncSession) -> dict:
    total = await db.execute(select(func.count(Item.id)))
    in_stock = await db.execute(select(func.count(Item.id)).where(Item.in_stock == True))
    return {
        "item_count": total.scalar(),
        "in_stock_count": in_stock.scalar(),
    }
