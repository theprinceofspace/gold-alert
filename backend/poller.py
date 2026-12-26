import re
import logging
from datetime import datetime
from typing import Optional

import httpx

from backend.config import settings

logger = logging.getLogger(__name__)

GRAMS_PER_OZ = 31.1035

_spot_cache: dict = {"data": None, "fetched_at": None}


def detect_metal(name: str) -> str:
    lower = name.lower()
    if "gold" in lower:
        return "gold"
    if "silver" in lower:
        return "silver"
    if "platinum" in lower:
        return "platinum"
    return "unknown"


def detect_item_type(name: str) -> str:
    lower = name.lower()
    if "coin" in lower:
        return "coin"
    if "bar" in lower:
        return "bar"
    if "round" in lower:
        return "round"
    return "other"


def detect_weight_oz(name: str) -> Optional[float]:
    # Multi-unit packs: "20-count" or "25-count"
    multi = re.search(r'(\d+)-count', name, re.IGNORECASE)
    if multi:
        count = int(multi.group(1))
        unit_oz = _parse_unit_oz(name)
        return count * unit_oz if unit_oz else None

    return _parse_unit_oz(name)


def _parse_unit_oz(name: str) -> Optional[float]:
    # Fractional oz: "1/2 oz", "1/4 oz"
    frac = re.search(r'(\d+)/(\d+)\s*oz', name, re.IGNORECASE)
    if frac:
        return int(frac.group(1)) / int(frac.group(2))

    # Integer oz: "1 oz", "10 oz"
    oz = re.search(r'(\d+(?:\.\d+)?)\s*oz', name, re.IGNORECASE)
    if oz:
        return float(oz.group(1))

    # Grams: "100 Gram", "100g", "10g"
    gram = re.search(r'(\d+(?:\.\d+)?)\s*g(?:ram)?', name, re.IGNORECASE)
    if gram:
        return float(gram.group(1)) / GRAMS_PER_OZ

    return None


def parse_item_metadata(name: str) -> dict:
    return {
        "metal": detect_metal(name),
        "item_type": detect_item_type(name),
        "weight_oz": detect_weight_oz(name),
    }


def calculate_premium(price: float, spot: float, weight_oz: float) -> dict:
    spot_value = spot * weight_oz
    premium_usd = price - spot_value
    premium_pct = (premium_usd / spot_value) * 100 if spot_value else 0
    return {
        "spot_value_usd": round(spot_value, 2),
        "premium_usd": round(premium_usd, 2),
        "premium_pct": round(premium_pct, 2),
    }


def calculate_profit(costco_price: float, ai_price: float) -> dict:
    """Profit from buying at Costco and selling to AI dealer."""
    profit_usd = ai_price - costco_price
    profit_pct = (profit_usd / costco_price) * 100 if costco_price else 0
    return {
        "profit_usd": round(profit_usd, 2),
        "profit_pct": round(profit_pct, 2),
    }


async def fetch_spot_price(db=None) -> Optional[dict]:
    now = datetime.utcnow()
    if (
        _spot_cache["data"] is not None
        and _spot_cache["fetched_at"] is not None
        and (now - _spot_cache["fetched_at"]).total_seconds() < settings.SPOT_CACHE_MINUTES * 60
    ):
        return _spot_cache["data"]

    try:
        import asyncio
        base = settings.SPOT_API_URL.rstrip("/")

        async with httpx.AsyncClient(timeout=10.0) as client:
            gold_r, silver_r, plat_r = await asyncio.gather(
                client.get(f"{base}/XAU"),
                client.get(f"{base}/XAG"),
                client.get(f"{base}/XPT"),
            )

        result = {
            "gold": gold_r.json().get("price") if gold_r.is_success else None,
            "silver": silver_r.json().get("price") if silver_r.is_success else None,
            "platinum": plat_r.json().get("price") if plat_r.is_success else None,
            "fetched_at": now,
        }
        _spot_cache["data"] = result
        _spot_cache["fetched_at"] = now
        if result.get("gold"):
            _spot_cache["last_ok"] = now

        if db is not None:
            from backend import crud
            await crud.save_spot_price(
                db,
                gold=result.get("gold") or 0,
                silver=result.get("silver") or 0,
                platinum=result.get("platinum") or 0,
            )

        return result

    except Exception as e:
        logger.warning(f"Spot price fetch failed: {e}")

        if _spot_cache["data"]:
            return _spot_cache["data"]

        if db is not None:
            from backend import crud
            last = await crud.get_latest_spot_price(db)
            if last:
                return {
                    "gold": last.gold_usd,
                    "silver": last.silver_usd,
                    "platinum": last.platinum_usd,
                    "fetched_at": last.fetched_at,
                }

        return None


async def fetch_costco_items() -> list:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(settings.COSTCO_API_URL)
        resp.raise_for_status()
        data = resp.json()
    return data.get("items", [])


def parse_costco_datetime(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        return None


async def poll_costco(db, app_state: dict):
    logger.info("Polling Costco API...")
    try:
        raw_items = await fetch_costco_items()
    except Exception as e:
        logger.error(f"Failed to fetch Costco items: {e}")
        app_state["costco_poller_status"] = "error"
        from backend import health
        await health.record(db, "costco", False, "it isn't responding")
        return

    spot = await fetch_spot_price(db)
    now = datetime.utcnow()

    # Health: is the tracker still checking Costco, and are spot prices coming in?
    from backend import health
    checked = [d for d in (parse_costco_datetime(r.get("LastChecked")) for r in raw_items) if d]
    if checked:
        age_min = (now - max(checked)).total_seconds() / 60
        logger.info(f"Tracker last checked Costco {age_min:.0f} min ago")
        await health.record(db, "costco", age_min < 60, f"it hasn't checked Costco in {age_min / 60:.0f} hours")
    else:
        await health.record(db, "costco", bool(raw_items), "it returned no items")
    last_spot = _spot_cache.get("last_ok")
    await health.record(db, "spot", bool(last_spot and (now - last_spot).total_seconds() < 1800),
                        "showing the last known prices")

    from backend import crud, notifier
    from backend.pure_products import get_pure_url

    restocked = []
    price_drops = []

    for raw in raw_items:
        part_number = raw.get("PartNumber")
        name = raw.get("ProductName", "")
        meta = parse_item_metadata(name)

        existing = await crud.get_item_by_part_number(db, part_number)
        was_in_stock = existing.in_stock if existing else False
        old_price = existing.last_price if existing else None
        is_in_stock = raw.get("InStock", False)
        new_price = raw.get("LastPrice")

        item_data = {
            "id": raw["ID"],
            "part_number": part_number,
            "product_name": name,
            "in_stock": is_in_stock,
            "last_price": new_price,
            "last_in_stock": parse_costco_datetime(raw.get("LastInStock")),
            "last_checked": parse_costco_datetime(raw.get("LastChecked")),
            "created_at": parse_costco_datetime(raw.get("CreatedAt")),
            "updated_at": parse_costco_datetime(raw.get("UpdatedAt")),
            "pure_url": get_pure_url(str(part_number or ""), name),
            **meta,
        }
        item = await crud.upsert_item(db, item_data)

        if not was_in_stock and is_in_stock:
            restocked.append(item)

        if old_price and new_price and new_price < old_price:
            drop_pct = (old_price - new_price) / old_price * 100
            price_drops.append({"item": item, "old_price": old_price, "new_price": new_price, "drop_pct": drop_pct})

    await crud.set_poll_status(db, "last_costco_poll", now.isoformat())
    app_state["costco_poller_status"] = "ok"
    app_state["last_costco_poll"] = now

    logger.info(f"Polled {len(raw_items)} items, {len(restocked)} restocked, {len(price_drops)} price drops")

    if restocked and spot:
        await notifier.notify_restock(db, restocked, spot, source="costco")

    if price_drops and spot:
        await notifier.notify_price_drop(db, price_drops, spot)
