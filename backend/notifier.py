import json
import logging
from datetime import datetime
from typing import Optional, List, Any

import httpx

from backend.config import settings
from backend import app_settings

logger = logging.getLogger(__name__)

PUSHOVER_API_URL = "https://api.pushover.net/1/messages.json"

METAL_EMOJI = {"gold": "🥇", "silver": "🥈", "platinum": "⬜"}


def _metal_emoji(metal: str) -> str:
    return METAL_EMOJI.get(metal, "🪙")


def _fmt_price(p: float) -> str:
    return f"${p:,.2f}"


def _costco_url(part_number: str) -> str:
    return f"https://www.costco.com/.product.{part_number}.html"


async def send_pushover(user_key: str, app_token: str, title: str, message: str, priority: int = 0) -> Optional[str]:
    token = app_token or app_settings.pushover_token()
    if not token or not user_key:
        logger.warning("Pushover credentials missing, skipping notification")
        return None

    payload = {
        "token": token,
        "user": user_key,
        "title": title,
        "message": message,
        "priority": priority,
    }
    if priority == 2:
        payload["retry"] = 30
        payload["expire"] = 3600

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(PUSHOVER_API_URL, data=payload)
            resp.raise_for_status()
            data = resp.json()
            return data.get("receipt") or "ok"
    except Exception as e:
        logger.error(f"Pushover send failed: {e}")
        return None


def _weight_category(weight_oz: Optional[float]) -> Optional[str]:
    if weight_oz is None:
        return None
    if weight_oz < 0.99:
        return "fractional"
    if weight_oz <= 1.09:
        return "one_oz"
    return "large"


def _build_message(item, spot: dict, ai_price_data: Optional[dict] = None, pure_price_data: Optional[dict] = None) -> tuple[str, str]:
    metal = item.metal or "unknown"
    emoji = _metal_emoji(metal)
    stock_label = "IN STOCK" if item.in_stock else "PRICE UPDATE"
    title = f"{emoji} {metal.title()} Alert: {stock_label}"

    spot_price = spot.get(metal)
    weight = item.weight_oz

    lines = [item.product_name or "", ""]

    costco_line = f"Costco:  {_fmt_price(item.last_price)}"
    if spot_price and weight:
        from backend.poller import calculate_premium
        p = calculate_premium(item.last_price, spot_price, weight)
        costco_line += f" (+{p['premium_pct']:.1f}% over spot)"
    lines.append(costco_line)

    # Determine more recent sell-side source for headline profit
    ai_ts = ai_price_data.get("last_seen") if ai_price_data else None
    pure_ts = pure_price_data.get("pure_last_checked") if pure_price_data else None
    use_pure_primary = (pure_ts is not None) and (ai_ts is None or pure_ts > ai_ts)

    if ai_price_data and ai_price_data.get("ai_price"):
        ai_price = ai_price_data["ai_price"]
        ai_line = f"AI Bid:  {_fmt_price(ai_price)}"
        if spot_price and weight:
            from backend.poller import calculate_premium
            ap = calculate_premium(ai_price, spot_price, weight)
            ai_line += f" (+{ap['premium_pct']:.1f}% over spot)"
        if not use_pure_primary and item.last_price:
            from backend.poller import calculate_profit
            profit = calculate_profit(item.last_price, ai_price)
            sign = "+" if profit["profit_usd"] >= 0 else ""
            ai_line += f"\n  P/L: {sign}{_fmt_price(profit['profit_usd'])} ({sign}{profit['profit_pct']:.2f}%)"
        lines.append(ai_line)

    if pure_price_data and pure_price_data.get("pure_net_proceeds"):
        net = pure_price_data["pure_net_proceeds"]
        pure_line = f"Pure Net:{_fmt_price(net)}"
        if use_pure_primary and item.last_price:
            profit_usd = net - item.last_price
            profit_pct = profit_usd / item.last_price * 100
            sign = "+" if profit_usd >= 0 else ""
            pure_line += f"\n  P/L: {sign}{_fmt_price(profit_usd)} ({sign}{profit_pct:.2f}%)"
        lines.append(pure_line)

    if spot_price:
        lines.append(f"\nSpot: {_fmt_price(spot_price)}/oz")

    lines.append(f"\n{_costco_url(item.part_number)}")

    return title, "\n".join(lines)


def _item_matches_config(item, config) -> bool:
    metals = json.loads(config.metals) if isinstance(config.metals, str) else config.metals
    item_types = json.loads(config.item_types) if isinstance(config.item_types, str) else config.item_types
    weight_cats_raw = config.weight_categories if hasattr(config, 'weight_categories') else None
    weight_cats = json.loads(weight_cats_raw) if isinstance(weight_cats_raw, str) else (weight_cats_raw or ["fractional", "one_oz", "large"])

    if item.metal and item.metal != "unknown" and item.metal not in metals:
        return False
    if item.item_type and item.item_type != "other" and item.item_type not in item_types:
        return False
    if config.in_stock_only and not item.in_stock:
        return False
    if config.min_price and item.last_price and item.last_price < config.min_price:
        return False
    if config.max_price and item.last_price and item.last_price > config.max_price:
        return False
    cat = _weight_category(item.weight_oz)
    if cat and cat not in weight_cats:
        return False
    return True


def _premium_within_threshold(item, spot: dict, config) -> bool:
    if not config.max_premium_pct:
        return True
    metal = item.metal
    spot_price = spot.get(metal) if spot else None
    if not spot_price or not item.weight_oz or not item.last_price:
        return True
    from backend.poller import calculate_premium
    p = calculate_premium(item.last_price, spot_price, item.weight_oz)
    return p["premium_pct"] <= config.max_premium_pct


def _ai_premium_within_threshold(item, ai_price: float, spot: dict, config) -> bool:
    if not config.max_ai_premium_pct:
        return True
    metal = item.metal
    spot_price = spot.get(metal) if spot else None
    if not spot_price or not item.weight_oz:
        return True
    from backend.poller import calculate_premium
    p = calculate_premium(ai_price, spot_price, item.weight_oz)
    return p["premium_pct"] <= config.max_ai_premium_pct


async def notify_restock(db, items: list, spot: dict, source: str = "costco"):
    from backend import crud
    users = await crud.get_users(db)

    for user in users:
        if not user.alert_enabled or not app_settings.user_key_for(user):
            continue

        for config in user.alert_configs:
            notify_sources = json.loads(config.notify_source) if isinstance(config.notify_source, str) else config.notify_source
            if source not in notify_sources and "both" not in notify_sources:
                continue
            if not config.notify_on_restock:
                continue

            for item in items:
                if not _item_matches_config(item, config):
                    continue
                if not _premium_within_threshold(item, spot, config):
                    continue
                if await crud.recent_alert_exists(db, user.id, item.id):
                    continue

                ai_row = await crud.get_ai_price_by_part_number(db, item.part_number)
                ai_data = None
                if ai_row and ("aligned_incentives" in notify_sources or "both" in notify_sources):
                    ai_data = {"ai_price": ai_row.ai_price, "ai_profit_pct": ai_row.ai_profit_pct, "last_seen": ai_row.last_seen}

                pure_row = await crud.get_pure_price_by_part_number(db, item.part_number)
                pure_data = None
                if pure_row and pure_row.pure_bid:
                    from backend.pure_products import PURE_SELLER_FEE_PCT
                    net = round(pure_row.pure_bid * (1 - PURE_SELLER_FEE_PCT / 100), 2)
                    pure_data = {"pure_bid": pure_row.pure_bid, "pure_net_proceeds": net, "pure_last_checked": pure_row.last_checked}
                    if item.last_price:
                        pure_data["pure_profit_usd"] = round(net - item.last_price, 2)
                        pure_data["pure_profit_pct"] = round((net - item.last_price) / item.last_price * 100, 2)

                if config.min_profit_pct is not None:
                    best_pct = None
                    if ai_row and ai_row.ai_price and item.last_price:
                        from backend.poller import calculate_profit
                        best_pct = calculate_profit(item.last_price, ai_row.ai_price)["profit_pct"]
                    if pure_data and pure_data.get("pure_profit_pct") is not None:
                        if best_pct is None or pure_data["pure_profit_pct"] > best_pct:
                            best_pct = pure_data["pure_profit_pct"]
                    if best_pct is None or best_pct < config.min_profit_pct:
                        continue

                priority = 0
                if config.high_priority_threshold_pct and item.weight_oz and item.last_price:
                    metal = item.metal
                    spot_price = spot.get(metal) if spot else None
                    if spot_price:
                        from backend.poller import calculate_premium
                        p = calculate_premium(item.last_price, spot_price, item.weight_oz)
                        if p["premium_pct"] <= config.high_priority_threshold_pct:
                            priority = 1

                title, message = _build_message(item, spot, ai_data, pure_data)
                receipt = await send_pushover(
                    app_settings.user_key_for(user),
                    user.pushover_app_token,
                    title,
                    message,
                    priority=priority,
                )

                spot_price = spot.get(item.metal) if spot else None
                premium_pct = None
                if spot_price and item.weight_oz and item.last_price:
                    from backend.poller import calculate_premium
                    premium_pct = calculate_premium(item.last_price, spot_price, item.weight_oz)["premium_pct"]

                await crud.save_alert_history(db, {
                    "user_id": user.id,
                    "item_id": item.id,
                    "trigger_type": "restock",
                    "source": source,
                    "price_at_alert": item.last_price,
                    "ai_price_at_alert": ai_data["ai_price"] if ai_data else None,
                    "premium_pct_at_alert": premium_pct,
                    "spot_at_alert": spot_price,
                    "pushover_receipt": receipt,
                })


async def notify_ai_price(db, item, parsed: dict, spot: dict):
    from backend import crud
    users = await crud.get_users(db)

    for user in users:
        if not user.alert_enabled or not app_settings.user_key_for(user):
            continue

        for config in user.alert_configs:
            notify_sources = json.loads(config.notify_source) if isinstance(config.notify_source, str) else config.notify_source
            if "aligned_incentives" not in notify_sources and "both" not in notify_sources:
                continue
            if not config.notify_on_restock:
                continue
            if not _item_matches_config(item, config):
                continue

            ai_price = parsed.get("ai_price")
            if ai_price and not _ai_premium_within_threshold(item, ai_price, spot, config):
                continue
            if config.min_profit_pct is not None and ai_price and item.last_price:
                from backend.poller import calculate_profit
                profit = calculate_profit(item.last_price, ai_price)
                if profit["profit_pct"] < config.min_profit_pct:
                    continue
            if await crud.recent_alert_exists(db, user.id, item.id):
                continue

            ai_data = {"ai_price": ai_price, "ai_profit_pct": parsed.get("ai_profit_pct"), "last_seen": datetime.utcnow()}

            pure_row = await crud.get_pure_price_by_part_number(db, item.part_number)
            pure_data = None
            if pure_row and pure_row.pure_bid:
                from backend.pure_products import PURE_SELLER_FEE_PCT
                net = round(pure_row.pure_bid * (1 - PURE_SELLER_FEE_PCT / 100), 2)
                pure_data = {"pure_bid": pure_row.pure_bid, "pure_net_proceeds": net, "pure_last_checked": pure_row.last_checked}
                if item.last_price:
                    pure_data["pure_profit_usd"] = round(net - item.last_price, 2)
                    pure_data["pure_profit_pct"] = round((net - item.last_price) / item.last_price * 100, 2)

            title, message = _build_message(item, spot, ai_data, pure_data)
            receipt = await send_pushover(
                app_settings.user_key_for(user),
                user.pushover_app_token,
                title,
                message,
            )

            spot_price = spot.get(item.metal) if spot else None
            await crud.save_alert_history(db, {
                "user_id": user.id,
                "item_id": item.id,
                "trigger_type": "restock",
                "source": "aligned_incentives",
                "price_at_alert": item.last_price,
                "ai_price_at_alert": ai_price,
                "premium_pct_at_alert": None,
                "spot_at_alert": spot_price,
                "pushover_receipt": receipt,
            })


def _build_price_drop_message(item, old_price: float, new_price: float, drop_pct: float, spot: dict) -> tuple[str, str]:
    metal = item.metal or "unknown"
    emoji = _metal_emoji(metal)
    title = f"{emoji} {metal.title()} Price Drop — {drop_pct:.1f}% Off"

    lines = [item.product_name or "", ""]
    lines.append(f"Price: {_fmt_price(old_price)} → {_fmt_price(new_price)} (-{drop_pct:.1f}%)")

    spot_price = spot.get(metal) if spot else None
    if spot_price and item.weight_oz and new_price:
        from backend.poller import calculate_premium
        p = calculate_premium(new_price, spot_price, item.weight_oz)
        lines.append(f"Premium: +{p['premium_pct']:.1f}% over spot")

    if spot_price:
        lines.append(f"\nSpot: {_fmt_price(spot_price)}/oz")

    lines.append(f"\n{_costco_url(item.part_number)}")
    return title, "\n".join(lines)


async def notify_price_drop(db, drops: list, spot: dict):
    """drops: list of dicts with keys item, old_price, new_price, drop_pct"""
    from backend import crud
    users = await crud.get_users(db)

    for user in users:
        if not user.alert_enabled or not app_settings.user_key_for(user):
            continue

        for config in user.alert_configs:
            if not config.notify_on_price_drop:
                continue

            for drop in drops:
                item = drop["item"]
                old_price = drop["old_price"]
                new_price = drop["new_price"]
                drop_pct = drop["drop_pct"]

                if not _item_matches_config(item, config):
                    continue
                if config.price_drop_threshold_pct and drop_pct < config.price_drop_threshold_pct:
                    continue
                if await crud.recent_alert_exists(db, user.id, item.id):
                    continue

                title, message = _build_price_drop_message(item, old_price, new_price, drop_pct, spot)
                receipt = await send_pushover(
                    app_settings.user_key_for(user),
                    user.pushover_app_token,
                    title,
                    message,
                )

                spot_price = spot.get(item.metal) if spot else None
                await crud.save_alert_history(db, {
                    "user_id": user.id,
                    "item_id": item.id,
                    "trigger_type": "price_drop",
                    "source": "costco",
                    "price_at_alert": new_price,
                    "ai_price_at_alert": None,
                    "premium_pct_at_alert": None,
                    "spot_at_alert": spot_price,
                    "pushover_receipt": receipt,
                })


async def send_test_notification(user_key: str, app_token: str) -> bool:
    receipt = await send_pushover(
        user_key,
        app_token,
        title="Gold Alert: Test",
        message="Your Gold Alert notifications are working correctly!",
        priority=0,
    )
    return receipt is not None
