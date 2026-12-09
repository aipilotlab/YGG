import math
import re
from datetime import date
from decimal import Decimal
from typing import Any

from app.ingestion.columns import (
    MONEY_FIELDS,
    PERCENT_FIELDS,
    ROOM_NIGHT_FIELDS,
    TEXT_FIELDS,
    VALID_STATUSES,
)
from app.ingestion.dates import parse_date
from app.ingestion.financial import (
    parse_decimal,
    parse_money,
    parse_percent,
    parse_room_nights,
)


def clean_text(value: Any) -> str | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).strip()
    return None if text.lower() in {"", "nan", "nat", "none"} else text


def normalize_booking_id(value: Any) -> str | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, Decimal) and value == value.to_integral_value():
        return str(value.quantize(Decimal("1")))
    text = clean_text(value)
    if text is None:
        return None
    match = re.fullmatch(r"(\d+)\.0+", text)
    return match.group(1) if match else text


def validate_row(raw: dict[str, Any], row_number: int) -> dict[str, Any]:
    issues: list[dict[str, str]] = []
    clean: dict[str, Any] = {"row_number": row_number}

    def add(code: str, severity: str, message: str, field: str | None = None) -> None:
        issue = {"code": code, "severity": severity, "message": message}
        if field:
            issue["field"] = field
        issues.append(issue)

    clean["bookings_id"] = normalize_booking_id(raw.get("bookings_id"))
    if clean["bookings_id"] is None:
        add("BOOKING_ID_MISSING", "WARNING", "BookingsID is missing; row retained separately")

    try:
        clean["create_date"] = parse_date(raw.get("create_date"))
        if clean["create_date"] is None:
            add("DATE_MISSING", "ERROR", "CreateDate is required", "create_date")
        elif clean["create_date"] > date.today():
            add("DATE_IN_FUTURE", "WARNING", "CreateDate is in the future", "create_date")
    except ValueError:
        clean["create_date"] = None
        add("DATE_PARSE_FAILED", "ERROR", "CreateDate cannot be parsed", "create_date")

    status = clean_text(raw.get("status"))
    clean["status"] = status.upper() if status else None
    if clean["status"] is None:
        add("STATUS_MISSING", "ERROR", "Status is required", "status")
    elif clean["status"] not in VALID_STATUSES:
        add("STATUS_UNKNOWN", "WARNING", f"Unrecognised status: {status}", "status")

    for field in TEXT_FIELDS:
        clean[field] = clean_text(raw.get(field))
    nationality = clean_text(raw.get("nationality"))
    clean["nationality"] = nationality.upper() if nationality else None

    try:
        clean["stars"] = parse_decimal(raw.get("stars"))
        if clean["stars"] is not None and not 0 <= clean["stars"] <= 7:
            add("STARS_OUT_OF_RANGE", "WARNING", "Stars value is outside 0-7", "stars")
    except ValueError:
        clean["stars"] = None
        add("STARS_PARSE_FAILED", "WARNING", "Stars value cannot be parsed", "stars")

    for field in MONEY_FIELDS:
        try:
            clean[field] = parse_money(raw.get(field))
        except ValueError:
            clean[field] = None
            add("FINANCIAL_PARSE_FAILED", "ERROR", f"Cannot parse {field}", field)
    for field in ("prev_revenue", "curr_revenue"):
        if clean[field] is not None and clean[field] < 0:
            add("NEGATIVE_REVENUE", "INFO", "Negative revenue is valid and retained", field)

    for field in PERCENT_FIELDS:
        try:
            clean[field] = parse_percent(raw.get(field))
        except ValueError:
            clean[field] = None
            add("PERCENT_PARSE_FAILED", "ERROR", f"Cannot parse {field}", field)
    for field in ROOM_NIGHT_FIELDS:
        try:
            clean[field] = parse_room_nights(raw.get(field))
        except ValueError:
            clean[field] = None
            add("ROOM_NIGHTS_PARSE_FAILED", "ERROR", f"Cannot parse {field}", field)

    severities = {issue["severity"] for issue in issues}
    clean["issues"] = issues
    clean["is_duplicate"] = False
    clean["validation_status"] = (
        "ERROR" if "ERROR" in severities else "WARNING" if "WARNING" in severities else "VALID"
    )
    return clean
