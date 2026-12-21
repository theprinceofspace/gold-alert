import json
from pydantic import BaseModel, field_validator
from typing import Optional, List
from datetime import datetime


class SpotPriceOut(BaseModel):
    gold: Optional[float] = None
    silver: Optional[float] = None
    platinum: Optional[float] = None
    fetched_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AiPriceOut(BaseModel):
    ai_price: Optional[float] = None
    ai_profit_pct: Optional[float] = None
    profit_usd: Optional[float] = None
    profit_pct: Optional[float] = None
    ai_premium_usd: Optional[float] = None
    ai_premium_pct: Optional[float] = None
    ai_last_seen: Optional[datetime] = None
    ai_current_status: Optional[str] = None


class ItemOut(BaseModel):
    id: str
    part_number: str
    product_name: Optional[str]
    in_stock: bool
    last_price: Optional[float]
    metal: Optional[str]
    item_type: Optional[str]
    weight_oz: Optional[float]
    spot_value_usd: Optional[float] = None
    premium_usd: Optional[float] = None
    premium_pct: Optional[float] = None
    ai_price: Optional[float] = None
    ai_profit_pct: Optional[float] = None
    profit_usd: Optional[float] = None
    profit_pct: Optional[float] = None
    ai_premium_usd: Optional[float] = None
    ai_premium_pct: Optional[float] = None
    ai_last_seen: Optional[datetime] = None
    ai_current_status: Optional[str] = None
    pure_bid: Optional[float] = None
    pure_net_proceeds: Optional[float] = None
    pure_profit_usd: Optional[float] = None
    pure_profit_pct: Optional[float] = None
    pure_last_checked: Optional[datetime] = None
    pure_url: Optional[str] = None
    last_in_stock: Optional[datetime] = None
    last_checked: Optional[datetime] = None

    class Config:
        from_attributes = True


class ItemsResponse(BaseModel):
    spot: SpotPriceOut
    items: List[ItemOut]


class UserCreate(BaseModel):
    username: str
    pushover_user_key: Optional[str] = None
    pushover_app_token: Optional[str] = None
    alert_enabled: bool = True


class UserUpdate(BaseModel):
    username: Optional[str] = None
    pushover_user_key: Optional[str] = None
    pushover_app_token: Optional[str] = None
    alert_enabled: Optional[bool] = None


class AlertConfigCreate(BaseModel):
    max_premium_pct: Optional[float] = None
    max_ai_premium_pct: Optional[float] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    in_stock_only: bool = True
    metals: List[str] = ["gold", "silver", "platinum"]
    item_types: List[str] = ["bar", "coin", "round"]
    notify_on_restock: bool = True
    notify_on_price_drop: bool = False
    price_drop_threshold_pct: Optional[float] = None
    notify_source: List[str] = ["costco", "aligned_incentives"]
    high_priority_threshold_pct: float = 3.0
    min_profit_pct: Optional[float] = None
    weight_categories: List[str] = ["fractional", "one_oz", "large"]


class AlertConfigOut(BaseModel):
    id: int
    user_id: int
    max_premium_pct: Optional[float]
    max_ai_premium_pct: Optional[float]
    min_price: Optional[float]
    max_price: Optional[float]
    in_stock_only: bool
    metals: List[str]
    item_types: List[str]
    notify_on_restock: bool
    notify_on_price_drop: bool
    price_drop_threshold_pct: Optional[float]
    notify_source: List[str]
    high_priority_threshold_pct: Optional[float]
    min_profit_pct: Optional[float] = None
    weight_categories: List[str] = ["fractional", "one_oz", "large"]

    @field_validator('metals', 'item_types', 'notify_source', mode='before')
    @classmethod
    def parse_json_list(cls, v):
        if isinstance(v, str):
            return json.loads(v)
        return v

    @field_validator('weight_categories', mode='before')
    @classmethod
    def parse_weight_categories(cls, v):
        if v is None:
            return ["fractional", "one_oz", "large"]
        if isinstance(v, str):
            return json.loads(v)
        return v

    class Config:
        from_attributes = True


class UserOut(BaseModel):
    id: int
    username: str
    pushover_user_key: Optional[str]
    pushover_app_token: Optional[str]
    alert_enabled: bool
    created_at: Optional[datetime]
    alert_configs: List[AlertConfigOut] = []

    class Config:
        from_attributes = True


class AlertHistoryOut(BaseModel):
    id: int
    user_id: int
    item_id: Optional[str]
    trigger_type: Optional[str]
    source: Optional[str]
    price_at_alert: Optional[float]
    ai_price_at_alert: Optional[float]
    premium_pct_at_alert: Optional[float]
    spot_at_alert: Optional[float]
    sent_at: Optional[datetime]
    pushover_receipt: Optional[str]

    class Config:
        from_attributes = True


class TelegramMessageOut(BaseModel):
    id: int
    message_id: Optional[int]
    channel_id: Optional[str]
    text: Optional[str]
    parsed: bool
    received_at: Optional[datetime]

    class Config:
        from_attributes = True


class StatusOut(BaseModel):
    last_costco_poll: Optional[datetime]
    last_spot_fetch: Optional[datetime]
    last_telegram_message: Optional[datetime]
    last_pure_poll: Optional[datetime]
    costco_poller_status: str
    telegram_listener_status: str
    pure_poller_status: str
    item_count: int
    in_stock_count: int
