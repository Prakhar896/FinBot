from typing import Literal, Optional

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.db import db
from app.utils.dates import DateUtil
from app.utils.periods import format_period_key, parse_date_bound, parse_period_range

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("/summary")
async def stats_summary(period: Literal["today", "week", "month", "year"] = "month", user: dict = Depends(get_current_user)) -> dict:
    tz = user["timezone"]
    now_local = DateUtil.now(tz)

    if period == "today":
        start_utc, end_utc = parse_period_range("day", now_local.strftime("%Y-%m-%d"), tz)
    elif period == "week":
        iso_year, iso_week, _ = now_local.isocalendar()
        start_utc, end_utc = parse_period_range("week", f"{iso_year}-W{iso_week:02d}", tz)
    elif period == "month":
        start_utc, end_utc = parse_period_range("month", now_local.strftime("%Y-%m"), tz)
    else:
        start_utc, end_utc = parse_period_range("year", now_local.strftime("%Y"), tz)

    totals: dict[str, float] = {}
    for expense in db.list_expenses(user["discord_id"]).values():
        dt = DateUtil.fromISO(expense["datetime_utc"])
        if start_utc <= dt < end_utc:
            totals[expense["currency"]] = totals.get(expense["currency"], 0) + expense["amount"]

    return {"period": period, "totals": totals}


@router.get("/timeseries")
async def stats_timeseries(
    granularity: Literal["day", "week", "month"] = "day",
    buckets: int = 30,
    user: dict = Depends(get_current_user),
) -> list[dict]:
    tz = user["timezone"]
    grouped: dict[str, dict[str, float]] = {}
    for expense in db.list_expenses(user["discord_id"]).values():
        dt = DateUtil.fromISO(expense["datetime_utc"])
        key = format_period_key(dt, granularity, tz)
        bucket = grouped.setdefault(key, {})
        bucket[expense["currency"]] = bucket.get(expense["currency"], 0) + expense["amount"]

    keys_sorted = sorted(grouped.keys())[-buckets:]
    return [{"period": key, "totals": grouped[key]} for key in keys_sorted]


@router.get("/by-category")
async def stats_by_category(
    start: Optional[str] = None,
    end: Optional[str] = None,
    user: dict = Depends(get_current_user),
) -> list[dict]:
    start_dt = parse_date_bound(start)
    end_dt = parse_date_bound(end, bump_if_date_only=True)

    grouped: dict[str, dict[str, float]] = {}
    for expense in db.list_expenses(user["discord_id"]).values():
        dt = DateUtil.fromISO(expense["datetime_utc"])
        if start_dt is not None and dt < start_dt:
            continue
        if end_dt is not None and dt >= end_dt:
            continue
        bucket = grouped.setdefault(expense["category"], {})
        bucket[expense["currency"]] = bucket.get(expense["currency"], 0) + expense["amount"]

    return [{"category": category, "totals": totals} for category, totals in sorted(grouped.items())]
