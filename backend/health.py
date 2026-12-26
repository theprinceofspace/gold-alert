"""Tell people when a data source stops working, without nagging.

A source counts as down when it fails (or, for the Costco tracker, stops updating) for an hour.
Each person gets one alert when it goes down, a reminder at most every 12 hours while it stays down,
and one message when it comes back.
"""

import logging
from datetime import datetime, timedelta

from backend import app_settings

logger = logging.getLogger(__name__)

DOWN_AFTER = timedelta(hours=1)
REMIND_EVERY = timedelta(hours=12)

NAMES = {
    "costco": "Costco listings (gold.seats.aero)",
    "spot": "Spot prices (gold-api.com)",
}

# source -> {"failing_since": datetime|None, "alerted_at": datetime|None, "reason": str}
_state: dict = {}


async def _tell_everyone(db, title: str, message: str):
    from backend import crud
    from backend.notifier import send_pushover
    token = app_settings.pushover_token()
    if not token:
        return
    for user in await crud.get_users(db):
        key = app_settings.user_key_for(user)
        if key and user.alert_enabled:
            await send_pushover(key, token, title, message)


async def record(db, source: str, ok: bool, reason: str = ""):
    """Call after every check of a source."""
    now = datetime.utcnow()
    st = _state.setdefault(source, {"failing_since": None, "alerted_at": None, "reason": ""})
    name = NAMES.get(source, source)

    if ok:
        if st["alerted_at"]:
            down_for = now - st["failing_since"]
            hours = max(1, round(down_for.total_seconds() / 3600))
            logger.info(f"{name} is working again")
            await _tell_everyone(db, "Gold Alert: back to normal",
                                 f"{name} is working again after about {hours} hour{'s' if hours != 1 else ''}.")
        st.update(failing_since=None, alerted_at=None, reason="")
        return

    st["reason"] = reason or st["reason"]
    if st["failing_since"] is None:
        st["failing_since"] = now
        return
    if now - st["failing_since"] < DOWN_AFTER:
        return
    if st["alerted_at"] and now - st["alerted_at"] < REMIND_EVERY:
        return

    first = st["alerted_at"] is None
    st["alerted_at"] = now
    hours = max(1, round((now - st["failing_since"]).total_seconds() / 3600))
    logger.warning(f"{name} has been down for {hours}h: {st['reason']}")
    await _tell_everyone(
        db,
        "Gold Alert: a price source is down" if first else "Gold Alert: still down",
        f"{name} hasn't worked for {hours} hour{'s' if hours != 1 else ''}"
        f"{': ' + st['reason'] if st['reason'] else ''}. Alerts may be missed until it's back.",
    )
