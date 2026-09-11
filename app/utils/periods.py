import datetime
from zoneinfo import ZoneInfo

from app.utils.dates import DateUtil

GRANULARITIES = ("day", "week", "month", "year")


def parse_date_bound(value: str | None, bump_if_date_only: bool = False) -> datetime.datetime | None:
    """Parse an optional ISO date/datetime query bound as an aware UTC datetime.
    A bare "YYYY-MM-DD" (as produced by an <input type=date>) is midnight UTC;
    when used as an exclusive upper bound that would silently exclude the whole
    day it names, so bump it to the start of the next day."""
    if not value:
        return None
    dt = DateUtil.fromISO(value)
    if bump_if_date_only and len(value) == 10:
        dt = dt + datetime.timedelta(days=1)
    return DateUtil.makeAware(dt)


def parse_local_datetime(date_str: str | None, time_str: str | None, tz: str) -> datetime.datetime:
    """Parse optional YYYY-MM-DD / HH:MM strings (defaulting to now) as an aware
    datetime in the given local timezone."""
    now_local = DateUtil.now(tz)
    date_str = date_str or now_local.strftime("%Y-%m-%d")
    time_str = time_str or now_local.strftime("%H:%M")
    naive = datetime.datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    return DateUtil.makeAware(naive, tz)


def parse_period_range(granularity: str, date_str: str, tz: str) -> tuple[datetime.datetime, datetime.datetime]:
    """Returns the [start, end) UTC datetime range for a period, computed against
    boundaries in the given local timezone (so a "day" means the user's local day)."""
    zone = ZoneInfo(tz)

    if granularity == "day":
        year, month, day = (int(part) for part in date_str.split("-"))
        start_local = datetime.datetime(year, month, day, tzinfo=zone)
        end_local = start_local + datetime.timedelta(days=1)
    elif granularity == "week":
        year_str, week_str = date_str.split("-W")
        start_local = datetime.datetime.fromisocalendar(int(year_str), int(week_str), 1).replace(tzinfo=zone)
        end_local = start_local + datetime.timedelta(days=7)
    elif granularity == "month":
        year, month = (int(part) for part in date_str.split("-"))
        start_local = datetime.datetime(year, month, 1, tzinfo=zone)
        end_local = (
            datetime.datetime(year + 1, 1, 1, tzinfo=zone)
            if month == 12
            else datetime.datetime(year, month + 1, 1, tzinfo=zone)
        )
    elif granularity == "year":
        year = int(date_str)
        start_local = datetime.datetime(year, 1, 1, tzinfo=zone)
        end_local = datetime.datetime(year + 1, 1, 1, tzinfo=zone)
    else:
        raise ValueError(f"Unknown granularity: {granularity!r}")

    return start_local.astimezone(datetime.timezone.utc), end_local.astimezone(datetime.timezone.utc)


def format_period_key(dt_utc: datetime.datetime, granularity: str, tz: str) -> str:
    local = dt_utc.astimezone(ZoneInfo(tz))
    if granularity == "day":
        return local.strftime("%Y-%m-%d")
    if granularity == "week":
        iso_year, iso_week, _ = local.isocalendar()
        return f"{iso_year}-W{iso_week:02d}"
    if granularity == "month":
        return local.strftime("%Y-%m")
    if granularity == "year":
        return local.strftime("%Y")
    raise ValueError(f"Unknown granularity: {granularity!r}")
