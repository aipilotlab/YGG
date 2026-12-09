from collections import Counter
from typing import Any


def mark_duplicate_booking_ids(rows: list[dict[str, Any]]) -> dict[str, int]:
    """Keep the first occurrence for reconciliation and exclude later occurrences."""
    counts = Counter(row["bookings_id"] for row in rows if row["bookings_id"])
    duplicates = {booking_id: count for booking_id, count in counts.items() if count > 1}
    seen: set[str] = set()
    for row in rows:
        booking_id = row["bookings_id"]
        if booking_id not in duplicates:
            continue
        if booking_id in seen:
            row["is_duplicate"] = True
            row["validation_status"] = "DUPLICATE"
            row["issues"].append(
                {
                    "code": "DUPLICATE_BOOKING_ID_IN_FILE",
                    "severity": "ERROR",
                    "field": "bookings_id",
                    "message": "Later duplicate excluded from snapshots and totals",
                }
            )
        else:
            seen.add(booking_id)
            row["issues"].append(
                {
                    "code": "DUPLICATE_BOOKING_ID_FIRST_OCCURRENCE",
                    "severity": "WARNING",
                    "field": "bookings_id",
                    "message": "First occurrence retained; later duplicates excluded",
                }
            )
            if row["validation_status"] == "VALID":
                row["validation_status"] = "WARNING"
    return duplicates


def accepted_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        row
        for row in rows
        if not row["is_duplicate"] and row["validation_status"] != "ERROR"
    ]
