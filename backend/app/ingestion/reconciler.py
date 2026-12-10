import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.ingestion.columns import (
    MONEY_FIELDS,
    PERCENT_FIELDS,
    ROOM_NIGHT_FIELDS,
    TEXT_FIELDS,
)
from app.ingestion.duplicates import accepted_rows
from app.models.core import Booking, BookingChange, BookingSnapshot, ImportBatch, RawRow

FINANCIAL_FIELDS = (*MONEY_FIELDS, *PERCENT_FIELDS, *ROOM_NIGHT_FIELDS)


def _value_text(value: Any) -> str | None:
    return None if value is None else str(value)


def _json_safe_row(row: dict[str, Any]) -> dict[str, Any]:
    excluded = {"issues", "is_duplicate", "validation_status"}
    result = {}
    for key, value in row.items():
        if key in excluded:
            continue
        if isinstance(value, (date, Decimal)):
            result[key] = value.isoformat() if isinstance(value, date) else str(value)
        else:
            result[key] = value
    return result


def _financial_values_differ(field: str, old_value: Any, new_value: Any) -> bool:
    if field in MONEY_FIELDS and old_value is not None and new_value is not None:
        cents = Decimal("0.01")
        old_cents = old_value.quantize(cents, rounding=ROUND_HALF_UP)
        new_cents = new_value.quantize(cents, rounding=ROUND_HALF_UP)
        return old_cents != new_cents
    return old_value != new_value


def detect_booking_changes(booking: Booking, row: dict[str, Any]) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    if booking.current_status != row["status"]:
        changes.append(
            {
                "change_type": "STATUS_CHANGED",
                "field_name": "status",
                "old_value": booking.current_status,
                "new_value": row["status"],
            }
        )
    for field in FINANCIAL_FIELDS:
        old_value = getattr(booking, field)
        new_value = row[field]
        if _financial_values_differ(field, old_value, new_value):
            changes.append(
                {
                    "change_type": "FINANCIAL_CHANGED",
                    "field_name": field,
                    "old_value": _value_text(old_value),
                    "new_value": _value_text(new_value),
                }
            )
    return changes


def _apply_row(booking: Booking, row: dict[str, Any], batch_id: uuid.UUID) -> None:
    booking.bookings_id = row["bookings_id"]
    booking.missing_bookings_id = row["bookings_id"] is None
    booking.create_date = row["create_date"]
    booking.current_status = row["status"]
    booking.nationality = row["nationality"]
    booking.stars = row["stars"]
    for field in (*TEXT_FIELDS, *FINANCIAL_FIELDS):
        setattr(booking, field, row[field])
    booking.last_seen_batch_id = batch_id
    booking.last_seen_at = datetime.now(timezone.utc)


def reconcile_rows(
    db: Session,
    batch: ImportBatch,
    rows: list[dict[str, Any]],
    raw_rows: dict[int, RawRow],
) -> tuple[dict[str, int], set[uuid.UUID]]:
    accepted = accepted_rows(rows)
    source_ids = [row["bookings_id"] for row in accepted if row["bookings_id"]]
    existing = (
        {
            booking.bookings_id: booking
            for booking in db.scalars(
                select(Booking).where(Booking.bookings_id.in_(source_ids))
            ).all()
        }
        if source_ids
        else {}
    )
    counters = {
        "new_bookings": 0,
        "changed_bookings": 0,
        "unchanged_bookings": 0,
        "snapshots_created": 0,
        "unkeyed_bookings_created": 0,
    }
    seen_booking_ids: set[uuid.UUID] = set()
    pending_snapshots: list[BookingSnapshot] = []

    for row in accepted:
        booking = existing.get(row["bookings_id"]) if row["bookings_id"] else None
        is_new = booking is None
        if is_new:
            booking = Booking(
                id=uuid.uuid4(),
                first_seen_batch_id=batch.id,
                last_seen_batch_id=batch.id,
            )
            db.add(booking)
            counters["new_bookings"] += 1
            if not row["bookings_id"]:
                counters["unkeyed_bookings_created"] += 1
        else:
            changes = detect_booking_changes(booking, row)
            for change in changes:
                db.add(
                    BookingChange(
                        id=uuid.uuid4(),
                        booking_id=booking.id,
                        batch_id=batch.id,
                        **change,
                    )
                )
            if booking.is_potentially_disappeared:
                db.add(
                    BookingChange(
                        id=uuid.uuid4(),
                        booking_id=booking.id,
                        batch_id=batch.id,
                        change_type="REAPPEARED",
                        old_value="potentially_disappeared",
                        new_value="present",
                    )
                )
            counters[
                "changed_bookings" if changes else "unchanged_bookings"
            ] += 1

        _apply_row(booking, row, batch.id)
        booking.missing_snapshot_count = 0
        booking.is_potentially_disappeared = False
        seen_booking_ids.add(booking.id)
        pending_snapshots.append(
            BookingSnapshot(
                id=uuid.uuid4(),
                batch_id=batch.id,
                booking_id=booking.id,
                raw_row_id=raw_rows[row["row_number"]].id,
                bookings_id=row["bookings_id"],
                create_date=row["create_date"],
                snapshot_status=row["status"],
                prev_turnover=row["prev_turnover"],
                curr_turnover=row["curr_turnover"],
                prev_revenue=row["prev_revenue"],
                curr_revenue=row["curr_revenue"],
                prev_room_nights=row["prev_room_nights"],
                curr_room_nights=row["curr_room_nights"],
                normalized_data=_json_safe_row(row),
            )
        )
        counters["snapshots_created"] += 1

    # Persist parent bookings before snapshots that reference their UUIDs.
    db.flush()
    db.add_all(pending_snapshots)
    db.flush()
    return counters, seen_booking_ids


def disappearance_validation(
    previous_batch: ImportBatch | None,
    minimum_date: date | None,
    maximum_date: date | None,
    has_row_errors: bool,
) -> tuple[bool, str]:
    if previous_batch is None:
        return False, "first_successful_import"
    if previous_batch.status != "COMPLETE":
        return False, "previous_snapshot_had_row_validation_errors"
    if has_row_errors:
        return False, "row_validation_errors_present"
    if minimum_date is None or maximum_date is None:
        return False, "current_snapshot_has_no_valid_date_coverage"
    if previous_batch.snapshot_min_date is None or previous_batch.snapshot_max_date is None:
        return False, "previous_snapshot_has_no_date_coverage"
    if (
        minimum_date > previous_batch.snapshot_min_date
        or maximum_date < previous_batch.snapshot_max_date
    ):
        return False, "current_snapshot_does_not_cover_previous_ytd_period"
    return True, "validated_ytd_coverage"


def flag_disappearances(
    db: Session,
    batch: ImportBatch,
    previous_batch: ImportBatch | None,
    seen_booking_ids: set[uuid.UUID],
    has_row_errors: bool,
) -> dict[str, Any]:
    validated, reason = disappearance_validation(
        previous_batch,
        batch.snapshot_min_date,
        batch.snapshot_max_date,
        has_row_errors,
    )
    result: dict[str, Any] = {
        "performed": validated,
        "reason": reason,
        "threshold": settings.disappearance_threshold,
        "candidates": 0,
        "new_flags": 0,
        "classification": "potentially_disappeared_not_lost",
    }
    if not validated:
        return result

    candidates = db.scalars(
        select(Booking).where(
            Booking.missing_bookings_id.is_(False),
            Booking.create_date >= batch.snapshot_min_date,
            Booking.create_date <= batch.snapshot_max_date,
        )
    ).all()
    for booking in candidates:
        if booking.id in seen_booking_ids:
            continue
        result["candidates"] += 1
        booking.missing_snapshot_count += 1
        if (
            booking.missing_snapshot_count >= settings.disappearance_threshold
            and not booking.is_potentially_disappeared
        ):
            booking.is_potentially_disappeared = True
            result["new_flags"] += 1
            db.add(
                BookingChange(
                    id=uuid.uuid4(),
                    booking_id=booking.id,
                    batch_id=batch.id,
                    change_type="POTENTIALLY_DISAPPEARED",
                    field_name="presence",
                    old_value="present_in_prior_snapshots",
                    new_value=f"missing_in_{booking.missing_snapshot_count}_validated_snapshots",
                )
            )
    db.flush()
    return result
