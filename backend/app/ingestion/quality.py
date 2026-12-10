from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.ingestion.columns import MONEY_FIELDS, ROOM_NIGHT_FIELDS
from app.ingestion.duplicates import accepted_rows


def _sum(rows: list[dict[str, Any]], field: str) -> Decimal:
    return sum(
        (row[field] for row in rows if row.get(field) is not None),
        start=Decimal("0"),
    )


def build_quality_report(
    rows: list[dict[str, Any]],
    duplicates: dict[str, int],
    reconciliation: dict[str, int],
    disappearance: dict[str, Any],
) -> dict[str, Any]:
    accepted = accepted_rows(rows)
    issues = Counter(
        issue["code"] for row in rows for issue in row.get("issues", [])
    )
    dates = [row["create_date"] for row in accepted if row.get("create_date")]
    statuses = Counter(row["status"] for row in accepted if row.get("status"))
    totals = {
        field: str(_sum(accepted, field).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        for field in MONEY_FIELDS
    }
    totals.update({field: str(_sum(accepted, field)) for field in ROOM_NIGHT_FIELDS})
    return {
        "rows_received": len(rows),
        "raw_rows_preserved": len(rows),
        "rows_valid": sum(
            row["validation_status"] == "VALID" and not row["is_duplicate"] for row in rows
        ),
        "rows_accepted": len(accepted),
        "rows_with_warnings": sum(
            row["validation_status"] == "WARNING" and not row["is_duplicate"] for row in rows
        ),
        "rows_with_errors": sum(row["validation_status"] == "ERROR" for row in rows),
        "duplicate_rows_excluded": sum(row["is_duplicate"] for row in rows),
        "duplicate_booking_ids": duplicates,
        "duplicate_booking_id_count": len(duplicates),
        "distinct_booking_ids": len(
            {row["bookings_id"] for row in accepted if row["bookings_id"]}
        ),
        "booking_count_basis": "unique BookingsID; unkeyed rows reported separately",
        "missing_booking_id_rows": sum(not row["bookings_id"] for row in rows),
        "missing_booking_id_accepted_rows": sum(not row["bookings_id"] for row in accepted),
        "negative_prev_revenue_rows": sum(
            row.get("prev_revenue") is not None and row["prev_revenue"] < 0
            for row in accepted
        ),
        "negative_curr_revenue_rows": sum(
            row.get("curr_revenue") is not None and row["curr_revenue"] < 0
            for row in accepted
        ),
        "issue_counts": dict(sorted(issues.items())),
        "coverage": {
            "min_create_date": min(dates).isoformat() if dates else None,
            "max_create_date": max(dates).isoformat() if dates else None,
        },
        "status_breakdown": dict(sorted(statuses.items())),
        "totals": totals,
        "reconciliation": reconciliation,
        "disappearance_validation": disappearance,
    }
