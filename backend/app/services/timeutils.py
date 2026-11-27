"""'Today' and 'this month' always mean Nigerian time."""
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

APP_TZ_NAME = "Africa/Lagos"
APP_TZ = ZoneInfo(APP_TZ_NAME)


def now() -> datetime:
    return datetime.now(UTC)


def today() -> date:
    return datetime.now(APP_TZ).date()


def last_months(count: int) -> list[str]:
    """['2026-06', ..., '2026-11'], oldest first, ending with the current month."""
    year, month = today().year, today().month
    months = []
    for _ in range(count):
        months.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return months[::-1]
