from sqlalchemy import (
    Column, Integer, Float, Boolean, Text, DateTime, ForeignKey, String, text
)
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, relationship
from sqlalchemy.ext.asyncio import async_sessionmaker
from datetime import datetime
from backend.config import settings


class Base(DeclarativeBase):
    pass


class Item(Base):
    __tablename__ = "items"

    id = Column(Text, primary_key=True)
    part_number = Column(Text, unique=True, nullable=False)
    product_name = Column(Text)
    in_stock = Column(Boolean, default=False)
    last_price = Column(Float)
    last_in_stock = Column(DateTime)
    last_checked = Column(DateTime)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
    metal = Column(Text)
    item_type = Column(Text)
    weight_oz = Column(Float)
    pure_url = Column(Text)


class PurePrice(Base):
    __tablename__ = "pure_prices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    part_number = Column(Text, unique=True, nullable=False)
    product_name = Column(Text)
    pure_url = Column(Text)
    pure_bid = Column(Float)
    pure_net_proceeds = Column(Float)
    pure_profit_usd = Column(Float)
    pure_profit_pct = Column(Float)
    last_checked = Column(DateTime)


class AiPrice(Base):
    __tablename__ = "ai_prices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    part_number = Column(Text, unique=True, nullable=False)
    product_name = Column(Text)
    costco_price = Column(Float)
    ai_price = Column(Float)
    ai_profit_pct = Column(Float)
    current_status = Column(Text)
    last_seen = Column(DateTime)


class TelegramMessage(Base):
    __tablename__ = "telegram_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    message_id = Column(Integer, unique=True)
    channel_id = Column(Text)
    text = Column(Text)
    parsed = Column(Boolean, default=False)
    received_at = Column(DateTime, default=datetime.utcnow)


class SpotPrice(Base):
    __tablename__ = "spot_prices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    gold_usd = Column(Float)
    silver_usd = Column(Float)
    platinum_usd = Column(Float)
    fetched_at = Column(DateTime, default=datetime.utcnow)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(Text, unique=True, nullable=False)
    pushover_user_key = Column(Text)
    pushover_app_token = Column(Text)
    alert_enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    alert_configs = relationship("AlertConfig", back_populates="user", cascade="all, delete-orphan")
    alert_history = relationship("AlertHistory", back_populates="user", cascade="all, delete-orphan")


class AlertConfig(Base):
    __tablename__ = "alert_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    max_premium_pct = Column(Float)
    max_ai_premium_pct = Column(Float)
    min_price = Column(Float)
    max_price = Column(Float)
    in_stock_only = Column(Boolean, default=True)
    metals = Column(Text, default='["gold","silver","platinum"]')
    item_types = Column(Text, default='["bar","coin","round"]')
    notify_on_restock = Column(Boolean, default=True)
    notify_on_price_drop = Column(Boolean, default=False)
    price_drop_threshold_pct = Column(Float)
    notify_source = Column(Text, default='["costco","aligned_incentives"]')
    high_priority_threshold_pct = Column(Float, default=3.0)
    min_profit_pct = Column(Float)
    weight_categories = Column(Text, default='["fractional","one_oz","large"]')

    user = relationship("User", back_populates="alert_configs")


class AlertHistory(Base):
    __tablename__ = "alert_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    item_id = Column(Text)
    trigger_type = Column(Text)
    source = Column(Text)
    price_at_alert = Column(Float)
    ai_price_at_alert = Column(Float)
    premium_pct_at_alert = Column(Float)
    spot_at_alert = Column(Float)
    sent_at = Column(DateTime, default=datetime.utcnow)
    pushover_receipt = Column(Text)

    user = relationship("User", back_populates="alert_history")


class PollStatus(Base):
    __tablename__ = "poll_status"

    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(Text, unique=True, nullable=False)
    value = Column(Text)
    updated_at = Column(DateTime, default=datetime.utcnow)


class AppSetting(Base):
    """Settings saved from the web UI (see backend/app_settings.py)."""
    __tablename__ = "app_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(Text, unique=True, nullable=False)
    value = Column(Text)
    updated_at = Column(DateTime, default=datetime.utcnow)


engine = create_async_engine(settings.DATABASE_URL, echo=False, connect_args={"timeout": 30})
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Migrate: add new columns to existing tables (safe on SQLite)
        for stmt in [
            "ALTER TABLE alert_configs ADD COLUMN min_profit_pct REAL",
            "ALTER TABLE alert_configs ADD COLUMN weight_categories TEXT",
            "ALTER TABLE items ADD COLUMN pure_url TEXT",
        ]:
            try:
                await conn.execute(text(stmt))
            except Exception:
                pass


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
