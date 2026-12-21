import asyncio
import base64
import secrets
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, Query, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
import os

from backend.config import settings
from backend.models import init_db, get_db, AsyncSessionLocal
from backend import crud, schemas, app_settings, telegram_auth
from backend.telegram_auth import TelegramSetupError
from pydantic import BaseModel
from backend.poller import fetch_spot_price, calculate_premium, calculate_profit
from backend.scheduler import setup_scheduler, start_scheduler, stop_scheduler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app_state: dict = {
    "costco_poller_status": "starting",
    "telegram_listener_status": "starting",
    "pure_poller_status": "starting",
    "last_costco_poll": None,
    "last_telegram_message": None,
    "last_pure_poll": None,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs("data", exist_ok=True)
    await init_db()
    async with AsyncSessionLocal() as db:
        await app_settings.load(db)
        # Most installs are for one person: start with a ready-made user so
        # the alerts panel goes straight to choosing what to be alerted about.
        if not await crud.get_users(db):
            await crud.create_user(db, "Me")

    setup_scheduler(app_state, AsyncSessionLocal)
    start_scheduler()

    from backend.telegram_listener import start_telegram_listener, stop_telegram_listener
    await start_telegram_listener(app_state, AsyncSessionLocal)

    yield

    await stop_telegram_listener(app_state)
    stop_scheduler()


app = FastAPI(title="Gold Alert", lifespan=lifespan)

# Optional password protection. When ADMIN_PASSWORD is set, every request
# (UI and API) requires HTTP Basic auth. Any username works; the password
# must match. The browser prompts once and remembers it for the session.
if settings.ADMIN_PASSWORD:
    @app.middleware("http")
    async def require_password(request: Request, call_next):
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("basic "):
            try:
                decoded = base64.b64decode(auth[6:]).decode("utf-8")
                _, _, supplied = decoded.partition(":")
                if secrets.compare_digest(
                    supplied.encode("utf-8"), settings.ADMIN_PASSWORD.encode("utf-8")
                ):
                    return await call_next(request)
            except (ValueError, UnicodeDecodeError):
                pass
        return Response(
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="Gold Alert"'},
        )
else:
    logger.warning(
        "ADMIN_PASSWORD is not set: the UI and API are open to anyone who can reach "
        "this server. Set it if the app is reachable outside your home network."
    )


# --- Items ---

@app.get("/api/items", response_model=schemas.ItemsResponse)
async def get_items(
    metal: Optional[str] = None,
    in_stock: Optional[bool] = None,
    max_premium_pct: Optional[float] = None,
    max_ai_premium_pct: Optional[float] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    item_type: Optional[str] = None,
    has_ai_price: Optional[bool] = None,
    sort_by: Optional[str] = "premium_pct",
    db: AsyncSession = Depends(get_db),
):
    items = await crud.get_all_items(db)
    ai_prices = await crud.get_all_ai_prices(db)
    ai_map = {a.part_number: a for a in ai_prices}
    pure_prices = await crud.get_all_pure_prices(db)
    pure_map = {p.part_number: p for p in pure_prices}

    spot = await fetch_spot_price(db)
    spot_out = schemas.SpotPriceOut(
        gold=spot.get("gold") if spot else None,
        silver=spot.get("silver") if spot else None,
        platinum=spot.get("platinum") if spot else None,
        fetched_at=spot.get("fetched_at") if spot else None,
    )

    result = []
    for item in items:
        if metal and item.metal != metal:
            continue
        if in_stock is not None and item.in_stock != in_stock:
            continue
        if item_type and item.item_type != item_type:
            continue
        if min_price and item.last_price and item.last_price < min_price:
            continue
        if max_price and item.last_price and item.last_price > max_price:
            continue

        spot_metal = spot.get(item.metal) if spot and item.metal else None
        premium_data = {}
        if spot_metal and item.weight_oz and item.last_price:
            premium_data = calculate_premium(item.last_price, spot_metal, item.weight_oz)

        if max_premium_pct is not None and premium_data.get("premium_pct") is not None:
            if premium_data["premium_pct"] > max_premium_pct:
                continue

        ai_row = ai_map.get(item.part_number)
        ai_out = {}
        if ai_row:
            ai_stale = (
                ai_row.last_seen is not None
                and (datetime.utcnow() - ai_row.last_seen).days >= settings.AI_PRICE_STALE_DAYS
            )
            ai_out["ai_price"] = ai_row.ai_price
            ai_out["ai_profit_pct"] = ai_row.ai_profit_pct
            ai_out["ai_last_seen"] = ai_row.last_seen
            ai_out["ai_current_status"] = "stale" if ai_stale else ai_row.current_status

            if item.last_price and ai_row.ai_price:
                profit = calculate_profit(item.last_price, ai_row.ai_price)
                ai_out["profit_usd"] = profit["profit_usd"]
                ai_out["profit_pct"] = profit["profit_pct"]

            if spot_metal and item.weight_oz and ai_row.ai_price:
                ai_premium = calculate_premium(ai_row.ai_price, spot_metal, item.weight_oz)
                ai_out["ai_premium_usd"] = ai_premium["premium_usd"]
                ai_out["ai_premium_pct"] = ai_premium["premium_pct"]

                if max_ai_premium_pct is not None and ai_out.get("ai_premium_pct") is not None:
                    if ai_out["ai_premium_pct"] > max_ai_premium_pct:
                        continue

        pure_row = pure_map.get(item.part_number)
        pure_out = {}

        has_offer = bool(ai_row) or bool(pure_row and pure_row.pure_bid)
        if has_ai_price is True and not has_offer:
            continue
        if has_ai_price is False and has_offer:
            continue
        if pure_row and pure_row.pure_bid:
            pure_out["pure_bid"] = pure_row.pure_bid
            pure_out["pure_url"] = pure_row.pure_url or item.pure_url
            pure_out["pure_last_checked"] = pure_row.last_checked
            # Recalculate net proceeds and profit against current Costco price
            from backend.pure_products import PURE_SELLER_FEE_PCT
            net = round(pure_row.pure_bid * (1 - PURE_SELLER_FEE_PCT / 100), 2)
            pure_out["pure_net_proceeds"] = net
            if item.last_price:
                pure_out["pure_profit_usd"] = round(net - item.last_price, 2)
                pure_out["pure_profit_pct"] = round((net - item.last_price) / item.last_price * 100, 2)

        out = schemas.ItemOut(
            id=item.id,
            part_number=item.part_number,
            product_name=item.product_name,
            in_stock=item.in_stock,
            last_price=item.last_price,
            metal=item.metal,
            item_type=item.item_type,
            weight_oz=item.weight_oz,
            spot_value_usd=premium_data.get("spot_value_usd"),
            premium_usd=premium_data.get("premium_usd"),
            premium_pct=premium_data.get("premium_pct"),
            last_in_stock=item.last_in_stock,
            last_checked=item.last_checked,
            **ai_out,
            **pure_out,
        )
        result.append(out)

    sort_key_map = {
        "premium_pct": lambda x: (not x.in_stock, x.premium_pct is None, x.premium_pct or 0),
        "ai_premium_pct": lambda x: (not x.in_stock, x.ai_premium_pct is None, x.ai_premium_pct or 0),
        "profit_usd": lambda x: (not x.in_stock, x.profit_usd is None, -(x.profit_usd or 0)),
        "pure_profit_usd": lambda x: (not x.in_stock, x.pure_profit_usd is None, -(x.pure_profit_usd or 0)),
        "price": lambda x: (not x.in_stock, x.last_price is None, x.last_price or 0),
        "last_in_stock": lambda x: (x.last_in_stock is None, x.last_in_stock or datetime.min),
    }
    key_fn = sort_key_map.get(sort_by, sort_key_map["premium_pct"])
    result.sort(key=key_fn)

    return schemas.ItemsResponse(spot=spot_out, items=result)


# --- Spot ---

@app.get("/api/spot/history")
async def get_spot_history(hours: int = 24, db: AsyncSession = Depends(get_db)):
    rows = await crud.get_spot_history(db, hours=min(hours, 168))
    return [{"fetched_at": r.fetched_at.isoformat(), "gold": r.gold_usd} for r in rows]


@app.get("/api/spot", response_model=schemas.SpotPriceOut)
async def get_spot(db: AsyncSession = Depends(get_db)):
    spot = await fetch_spot_price(db)
    if not spot:
        raise HTTPException(status_code=503, detail="Spot price unavailable")
    return schemas.SpotPriceOut(
        gold=spot.get("gold"),
        silver=spot.get("silver"),
        platinum=spot.get("platinum"),
        fetched_at=spot.get("fetched_at"),
    )


# --- Users ---

@app.get("/api/users", response_model=List[schemas.UserOut])
async def list_users(db: AsyncSession = Depends(get_db)):
    return await crud.get_users(db)


@app.post("/api/users", response_model=schemas.UserOut, status_code=201)
async def create_user(body: schemas.UserCreate, db: AsyncSession = Depends(get_db)):
    user = await crud.create_user(
        db,
        username=body.username,
        pushover_user_key=body.pushover_user_key,
        pushover_app_token=body.pushover_app_token,
    )
    return await crud.get_user(db, user.id)


@app.put("/api/users/{user_id}", response_model=schemas.UserOut)
async def update_user(user_id: int, body: schemas.UserUpdate, db: AsyncSession = Depends(get_db)):
    user = await crud.update_user(db, user_id, body.model_dump(exclude_none=True))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@app.delete("/api/users/{user_id}", status_code=204)
async def delete_user(user_id: int, db: AsyncSession = Depends(get_db)):
    ok = await crud.delete_user(db, user_id)
    if not ok:
        raise HTTPException(status_code=404, detail="User not found")


# --- Alert Config ---

@app.put("/api/users/{user_id}/alert-config", response_model=schemas.AlertConfigOut)
async def upsert_alert_config(
    user_id: int, body: schemas.AlertConfigCreate, db: AsyncSession = Depends(get_db)
):
    user = await crud.get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    data = body.model_dump()
    data["metals"] = json.dumps(data["metals"])
    data["item_types"] = json.dumps(data["item_types"])
    data["notify_source"] = json.dumps(data["notify_source"])
    data["weight_categories"] = json.dumps(data["weight_categories"])

    config = await crud.upsert_alert_config(db, user_id, data)

    # Deserialize for response
    config_out = schemas.AlertConfigOut(
        id=config.id,
        user_id=config.user_id,
        max_premium_pct=config.max_premium_pct,
        max_ai_premium_pct=config.max_ai_premium_pct,
        min_price=config.min_price,
        max_price=config.max_price,
        in_stock_only=config.in_stock_only,
        metals=json.loads(config.metals) if config.metals else [],
        item_types=json.loads(config.item_types) if config.item_types else [],
        notify_on_restock=config.notify_on_restock,
        notify_on_price_drop=config.notify_on_price_drop,
        price_drop_threshold_pct=config.price_drop_threshold_pct,
        notify_source=json.loads(config.notify_source) if config.notify_source else [],
        high_priority_threshold_pct=config.high_priority_threshold_pct,
        min_profit_pct=config.min_profit_pct,
        weight_categories=json.loads(config.weight_categories) if config.weight_categories else ["fractional", "one_oz", "large"],
    )
    return config_out


# --- Alerts ---

@app.get("/api/alerts/history", response_model=List[schemas.AlertHistoryOut])
async def get_alert_history(limit: int = 50, offset: int = 0, db: AsyncSession = Depends(get_db)):
    return await crud.get_alert_history(db, limit=limit, offset=offset)


@app.post("/api/alerts/test")
async def test_alert(user_id: int, db: AsyncSession = Depends(get_db)):
    user = await crud.get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    key = app_settings.user_key_for(user)
    if not key:
        raise HTTPException(status_code=400, detail="Add your Pushover User Key in Settings first")
    from backend.notifier import send_test_notification
    ok = await send_test_notification(key, user.pushover_app_token)
    return {"success": ok}


# --- Telegram ---

@app.get("/api/telegram/messages", response_model=List[schemas.TelegramMessageOut])
async def get_telegram_messages(limit: int = 50, db: AsyncSession = Depends(get_db)):
    return await crud.get_telegram_messages(db, limit=limit)


# --- Telegram ---

@app.post("/api/telegram/reparse")
async def reparse_telegram(db: AsyncSession = Depends(get_db)):
    from backend.telegram_listener import parse_ai_message
    from backend.models import AiPrice
    from sqlalchemy import select as sa_select
    messages = await crud.get_unmatched_telegram_messages(db)

    ai_result = await db.execute(sa_select(AiPrice))
    ai_map = {a.part_number: a for a in ai_result.scalars().all()}

    newly_parsed = 0
    for msg in messages:
        if not msg.text:
            continue
        parsed = parse_ai_message(msg.text)
        if not parsed:
            continue
        pn = parsed["sku"]
        data = {
            "part_number": pn,
            "product_name": parsed["product_name"],
            "costco_price": parsed.get("costco_price"),
            "ai_price": parsed.get("ai_price"),
            "ai_profit_pct": parsed.get("ai_profit_pct"),
            "current_status": parsed["current_status"],
            "last_seen": msg.received_at,
        }
        if pn in ai_map:
            for k, v in data.items():
                setattr(ai_map[pn], k, v)
        else:
            new_row = AiPrice(**data)
            db.add(new_row)
            ai_map[pn] = new_row
        msg.parsed = True
        newly_parsed += 1

    await db.commit()
    logger.info(f"Reparse: {newly_parsed}/{len(messages)} unmatched messages now parsed")
    return {"total_unmatched": len(messages), "newly_parsed": newly_parsed}


@app.post("/api/telegram/refresh-ai-prices")
async def refresh_ai_prices_from_messages(db: AsyncSession = Depends(get_db)):
    """Re-parse ALL telegram messages and update AI prices. Single commit for speed."""
    from backend.telegram_listener import parse_ai_message
    from backend.models import TelegramMessage, AiPrice
    from sqlalchemy import select as sa_select

    result = await db.execute(sa_select(TelegramMessage).order_by(TelegramMessage.received_at.desc()))
    messages = result.scalars().all()

    # Load existing AI price rows for bulk update
    ai_result = await db.execute(sa_select(AiPrice))
    ai_map = {a.part_number: a for a in ai_result.scalars().all()}

    # Process newest-first so the first match per SKU is the most recent
    seen_skus: set = set()
    skipped = 0
    updates = []

    for msg in messages:
        if not msg.text:
            continue
        parsed = parse_ai_message(msg.text)
        if not parsed:
            skipped += 1
            continue
        msg.parsed = True
        sku = parsed["sku"]
        if sku not in seen_skus:
            seen_skus.add(sku)
            updates.append((parsed, msg.received_at))

    # Apply updates without intermediate commits
    for parsed, received_at in updates:
        pn = parsed["sku"]
        data = {
            "part_number": pn,
            "product_name": parsed["product_name"],
            "costco_price": parsed.get("costco_price"),
            "ai_price": parsed.get("ai_price"),
            "ai_profit_pct": parsed.get("ai_profit_pct"),
            "current_status": parsed["current_status"],
            "last_seen": received_at,
        }
        if pn in ai_map:
            for k, v in data.items():
                setattr(ai_map[pn], k, v)
        else:
            db.add(AiPrice(**data))

    await db.commit()
    logger.info(f"AI price refresh: {len(updates)} SKUs updated, {skipped} messages skipped")
    return {"total": len(messages), "updated": len(updates), "skipped": skipped}


# --- Status ---

@app.get("/api/status", response_model=schemas.StatusOut)
async def get_status(db: AsyncSession = Depends(get_db)):
    counts = await crud.get_counts(db)

    last_costco = await crud.get_poll_status(db, "last_costco_poll")
    last_telegram = await crud.get_poll_status(db, "last_telegram_message")
    last_pure = await crud.get_poll_status(db, "last_pure_poll")

    def parse_dt(s):
        try:
            return datetime.fromisoformat(s) if s else None
        except Exception:
            return None

    return schemas.StatusOut(
        last_costco_poll=parse_dt(last_costco),
        last_spot_fetch=None,
        last_telegram_message=parse_dt(last_telegram),
        last_pure_poll=parse_dt(last_pure),
        costco_poller_status=app_state.get("costco_poller_status", "unknown"),
        telegram_listener_status=app_state.get("telegram_listener_status", "unknown"),
        pure_poller_status=app_state.get("pure_poller_status", "unknown"),
        item_count=counts["item_count"],
        in_stock_count=counts["in_stock_count"],
    )


# --- Setup (Settings tab) ---
# Secrets are write-only: the API returns whether they're set and a masked
# hint, never the values themselves.

class PushoverIn(BaseModel):
    app_token: Optional[str] = None
    user_key: Optional[str] = None


class TelegramCredentialsIn(BaseModel):
    api_id: str
    api_hash: str


class TelegramPhoneIn(BaseModel):
    phone: str


class TelegramCodeIn(BaseModel):
    code: str


class TelegramPasswordIn(BaseModel):
    password: str


def _setup_error(e: TelegramSetupError):
    raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/setup/status")
async def setup_status(db: AsyncSession = Depends(get_db)):
    users = await crud.get_users(db)
    return {
        "admin_password_set": bool(settings.ADMIN_PASSWORD),
        "pushover": {
            "configured": bool(app_settings.pushover_token() and app_settings.pushover_user_key()),
            "token_set": bool(app_settings.pushover_token()),
            "user_key_set": bool(app_settings.pushover_user_key()),
            "source": app_settings.pushover_source(),
            "token_masked": app_settings.mask(app_settings.pushover_token()),
            "user_key_masked": app_settings.mask(app_settings.pushover_user_key()),
        },
        "has_users": len(users) > 0,
        "alerts_configured": any(u.alert_configs for u in users),
        "telegram": telegram_auth.status(app_state),
    }


def _check_pushover_value(value: str, what: str, where: str):
    if len(value) != 30 or not value.isalnum():
        raise HTTPException(
            status_code=400,
            detail=f"That doesn't look like a Pushover {what}. It's 30 letters and numbers, {where}.",
        )


@app.put("/api/setup/pushover")
async def save_pushover(body: PushoverIn, db: AsyncSession = Depends(get_db)):
    """Save whichever of app_token / user_key were sent. An empty string clears one."""
    updates = {}
    if "app_token" in body.model_fields_set:
        token = (body.app_token or "").strip()
        if token:
            _check_pushover_value(token, "API token", "shown on your application's page at pushover.net")
        updates[app_settings.PUSHOVER_APP_TOKEN] = token or None
    if "user_key" in body.model_fields_set:
        key = (body.user_key or "").strip()
        if key:
            _check_pushover_value(key, "User Key", "shown at the top of your pushover.net dashboard")
        updates[app_settings.PUSHOVER_USER_KEY] = key or None
    if updates:
        await app_settings.save(db, updates)
    return {"ok": True, "configured": bool(app_settings.pushover_token() and app_settings.pushover_user_key())}


@app.post("/api/setup/pushover/test")
async def test_pushover():
    """Send a test notification with the values from Settings and report Pushover's answer."""
    import httpx
    token, key = app_settings.pushover_token(), app_settings.pushover_user_key()
    if not token or not key:
        raise HTTPException(status_code=400, detail="Save your API token and User Key first.")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post("https://api.pushover.net/1/messages.json", data={
                "token": token, "user": key,
                "title": "Gold Alert: Test",
                "message": "It works! Gold Alert can send you notifications.",
            })
        data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
    except Exception as e:
        logger.warning(f"Pushover test failed: {e}")
        raise HTTPException(status_code=502, detail="Couldn't reach Pushover. Check that this server has internet access.")
    if resp.status_code == 200 and data.get("status") == 1:
        return {"ok": True}
    errors = data.get("errors") or [f"Pushover returned HTTP {resp.status_code}"]
    raise HTTPException(status_code=400, detail="Pushover said: " + "; ".join(errors))


@app.put("/api/setup/telegram/credentials")
async def telegram_credentials(body: TelegramCredentialsIn, db: AsyncSession = Depends(get_db)):
    try:
        await telegram_auth.save_credentials(db, body.api_id, body.api_hash)
    except TelegramSetupError as e:
        _setup_error(e)
    return telegram_auth.status(app_state)


@app.post("/api/setup/telegram/send-code")
async def telegram_send_code(body: TelegramPhoneIn):
    try:
        await telegram_auth.send_code(app_state, body.phone)
    except TelegramSetupError as e:
        _setup_error(e)
    return {"ok": True}


@app.post("/api/setup/telegram/verify-code")
async def telegram_verify_code(body: TelegramCodeIn, db: AsyncSession = Depends(get_db)):
    try:
        return await telegram_auth.verify_code(db, app_state, AsyncSessionLocal, body.code)
    except TelegramSetupError as e:
        _setup_error(e)


@app.post("/api/setup/telegram/verify-password")
async def telegram_verify_password(body: TelegramPasswordIn, db: AsyncSession = Depends(get_db)):
    try:
        return await telegram_auth.verify_password(db, app_state, AsyncSessionLocal, body.password)
    except TelegramSetupError as e:
        _setup_error(e)


@app.post("/api/setup/telegram/cancel")
async def telegram_cancel():
    await telegram_auth.cancel(app_state, AsyncSessionLocal)
    return telegram_auth.status(app_state)


@app.post("/api/setup/telegram/disconnect")
async def telegram_disconnect(db: AsyncSession = Depends(get_db)):
    await telegram_auth.disconnect(db, app_state)
    return telegram_auth.status(app_state)


@app.delete("/api/setup/telegram/credentials")
async def telegram_forget(db: AsyncSession = Depends(get_db)):
    await telegram_auth.forget_credentials(db, app_state)
    return telegram_auth.status(app_state)


# --- Static frontend ---

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

if os.path.isdir(STATIC_DIR):
    app.mount("/assets", StaticFiles(directory=os.path.join(STATIC_DIR, "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        # Never cache the page itself, so browsers pick up new versions right
        # after an update. The scripts it loads have unique names per build.
        return FileResponse(
            os.path.join(STATIC_DIR, "index.html"),
            headers={"Cache-Control": "no-cache"},
        )
