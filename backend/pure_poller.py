import asyncio
import logging
import re
from datetime import datetime, timedelta

import httpx

from backend.pure_products import PURE_SELLER_FEE_PCT

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15",
    "Accept": "text/html,application/xhtml+xml",
}

_BID_RE = re.compile(r'Highest Bid[\s\S]{0,300}?\$\s*([0-9,]+\.[0-9]{2})', re.IGNORECASE)

# Out-of-stock URLs are refreshed at most once every this many hours
_OOS_REFRESH_HOURS = 24


async def _fetch_pure_bid(client: httpx.AsyncClient, url: str) -> float | None:
    try:
        resp = await client.get(url, headers=_HEADERS, timeout=20.0)
        logger.info(f"CollectPure {resp.status_code} {url[:80]}")
        resp.raise_for_status()
        m = _BID_RE.search(resp.text)
        if not m:
            snippet = resp.text[:500].replace('\n', ' ')
            logger.warning(f"No 'Highest Bid' found at {url[:80]} — HTML snippet: {snippet[:200]}")
            return None
        bid = float(m.group(1).replace(",", ""))
        logger.info(f"CollectPure bid ${bid} from {url[:80]}")
        return bid if bid > 0 else None
    except Exception as e:
        logger.warning(f"CollectPure fetch failed for {url[:80]}: {e}")
        return None


async def poll_pure(db, app_state: dict):
    logger.info("Polling CollectPure bids...")
    from backend import crud

    items = await crud.get_all_items(db)
    pure_prices = await crud.get_all_pure_prices(db)
    last_checked_map = {p.part_number: p.last_checked for p in pure_prices}

    eligible = [(item, item.pure_url) for item in items if item.pure_url]
    if not eligible:
        logger.info("No items with CollectPure URLs — skipping poll")
        app_state["pure_poller_status"] = "ok"
        return

    # Deduplicate: multiple part numbers often share a CollectPure URL
    url_to_items: dict[str, list] = {}
    for item, url in eligible:
        url_to_items.setdefault(url, []).append(item)

    now = datetime.utcnow()
    oos_cutoff = now - timedelta(hours=_OOS_REFRESH_HOURS)

    # Decide which URLs to fetch this cycle
    urls_to_fetch = []
    urls_skipped = []
    for url, items_for_url in url_to_items.items():
        any_in_stock = any(i.in_stock for i in items_for_url)
        if any_in_stock:
            urls_to_fetch.append(url)
        else:
            # Out-of-stock: only refresh if never checked or stale
            oldest_check = min(
                (last_checked_map.get(i.part_number) for i in items_for_url if last_checked_map.get(i.part_number)),
                default=None,
            )
            if oldest_check is None or oldest_check < oos_cutoff:
                urls_to_fetch.append(url)
            else:
                urls_skipped.append(url)

    logger.info(f"CollectPure: fetching {len(urls_to_fetch)} URLs, skipping {len(urls_skipped)} (OOS, fresh)")

    bids: dict[str, float | None] = {}
    async with httpx.AsyncClient(follow_redirects=True) as client:
        for url in urls_to_fetch:
            bids[url] = await _fetch_pure_bid(client, url)
            await asyncio.sleep(1.5)

    updated = 0
    for url, items_for_url in url_to_items.items():
        if url not in bids:
            continue
        bid = bids[url]
        for item in items_for_url:
            if bid is None:
                continue
            net_proceeds = round(bid * (1 - PURE_SELLER_FEE_PCT / 100), 2)
            profit_usd = round(net_proceeds - item.last_price, 2) if item.last_price else None
            profit_pct = round(profit_usd / item.last_price * 100, 2) if profit_usd is not None and item.last_price else None
            await crud.upsert_pure_price(db, {
                "part_number": item.part_number,
                "product_name": item.product_name,
                "pure_url": url,
                "pure_bid": bid,
                "pure_net_proceeds": net_proceeds,
                "pure_profit_usd": profit_usd,
                "pure_profit_pct": profit_pct,
                "last_checked": now,
            })
            updated += 1

    await crud.set_poll_status(db, "last_pure_poll", now.isoformat())
    app_state["pure_poller_status"] = "ok"
    app_state["last_pure_poll"] = now
    logger.info(f"CollectPure poll complete: {updated} items updated from {len(urls_to_fetch)} URLs")
