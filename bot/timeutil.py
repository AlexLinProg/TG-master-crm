import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from bot.config import settings


def now_local() -> datetime:
    # без tzinfo, в базе тоже всё локальное
    return datetime.now(ZoneInfo(settings.timezone)).replace(tzinfo=None, second=0, microsecond=0)


def parse_when(text: str, now: datetime) -> datetime | None:
    """понимает: 14:30, сегодня 14:30, завтра 14:30, 05.12 14:30, 05.12.2026 14:30"""
    text = text.strip().lower().replace("-", ":")
    m = re.match(r"^(?:(сегодня|завтра|послезавтра)|(\d{1,2})\.(\d{1,2})(?:\.(\d{2,4}))?)?\s*(\d{1,2})[:.](\d{2})$", text)
    if not m:
        return None
    word, d, mo, y, hh, mm = m.groups()
    hh, mm = int(hh), int(mm)
    if hh > 23 or mm > 59:
        return None
    if d:
        year = int(y) if y else now.year
        if year < 100:
            year += 2000
        try:
            result = datetime(year, int(mo), int(d), hh, mm)
        except ValueError:
            return None
        if not y and result < now - timedelta(days=1):
            result = result.replace(year=year + 1)
        return result
    shift = {"завтра": 1, "послезавтра": 2}.get(word, 0)
    day = now.date() + timedelta(days=shift)
    return datetime(day.year, day.month, day.day, hh, mm)
