import math
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd

_EXCEL_EPOCH = date(1899, 12, 30)


def parse_date(value: Any) -> date | None:
    """Parse Excel serials, date objects, ISO strings, and day-first strings."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, pd.Timestamp):
        return None if pd.isna(value) else value.date()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, bool):
        raise ValueError("Boolean values are not dates")
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)):
            return None
        return _EXCEL_EPOCH + timedelta(days=float(value))

    text = str(value).strip()
    if text.lower() in {"", "-", "--", "n/a", "na", "nan", "nat", "none"}:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        pass
    try:
        parsed = pd.to_datetime(text, dayfirst=True, errors="raise")
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError(f"Cannot parse date: {value!r}") from exc
    if pd.isna(parsed):
        return None
    return parsed.date()
