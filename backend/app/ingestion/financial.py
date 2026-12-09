import math
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

_CURRENCY_RE = re.compile(r"[€$£₺¥]")
_SPACE_RE = re.compile(r"[\s\u00a0\u202f]")
_GROUPED_COMMA_RE = re.compile(r"^[+-]?\d{1,3}(,\d{3})+$")


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float):
        return math.isnan(value)
    return False


def parse_decimal(value: Any) -> Decimal | None:
    """Parse a locale-aware number without silently changing its sign or scale."""
    if _is_missing(value):
        return None
    if isinstance(value, bool):
        raise ValueError("Boolean values are not numbers")
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("Non-finite number")
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Non-finite number")
        return Decimal(str(value))

    text = str(value).strip()
    if text.lower() in {"", "-", "--", "n/a", "na", "nan", "none"}:
        return None

    negative_parentheses = text.startswith("(") and text.endswith(")")
    if negative_parentheses:
        text = text[1:-1].strip()
    trailing_minus = text.endswith("-")
    if trailing_minus:
        text = text[:-1].strip()

    text = _CURRENCY_RE.sub("", text)
    text = _SPACE_RE.sub("", text)
    if not text:
        return None

    comma = text.rfind(",")
    dot = text.rfind(".")
    if comma >= 0 and dot >= 0:
        if comma > dot:
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif comma >= 0:
        if _GROUPED_COMMA_RE.fullmatch(text):
            text = text.replace(",", "")
        else:
            if text.count(",") > 1:
                raise ValueError("Ambiguous comma grouping")
            text = text.replace(",", ".")
    elif text.count(".") > 1:
        if not re.fullmatch(r"[+-]?\d{1,3}(\.\d{3})+", text):
            raise ValueError("Ambiguous decimal grouping")
        text = text.replace(".", "")

    try:
        result = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Cannot parse number: {value!r}") from exc
    if not result.is_finite():
        raise ValueError("Non-finite number")
    if negative_parentheses or trailing_minus:
        result = -abs(result)
    return result


def parse_money(value: Any) -> Decimal | None:
    parsed = parse_decimal(value)
    return parsed.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if parsed is not None else None


def parse_percent(value: Any) -> Decimal | None:
    if not _is_missing(value) and isinstance(value, str):
        value = value.strip().removesuffix("%")
    parsed = parse_decimal(value)
    return parsed.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP) if parsed is not None else None


def parse_room_nights(value: Any) -> Decimal | None:
    parsed = parse_decimal(value)
    return parsed.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if parsed is not None else None
