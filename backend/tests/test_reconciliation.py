from datetime import date

from sqlalchemy import func, select

from app.ingestion.reconciler import disappearance_validation
from app.models.core import Booking, BookingChange, BookingSnapshot, ImportBatch
from tests.helpers import import_rows, sample_row


def test_repeated_snapshot_does_not_double_count_bookings(db_session, batch_factory, tmp_path):
    rows = [sample_row("B-1"), sample_row("B-2")]
    first = import_rows(db_session, batch_factory, tmp_path / "first.xlsx", rows)
    second = import_rows(db_session, batch_factory, tmp_path / "second.xlsx", rows)

    assert first.new_bookings == 2
    assert second.new_bookings == 0
    assert second.unchanged_bookings == 2
    assert db_session.scalar(select(func.count(Booking.id))) == 2
    assert db_session.scalar(select(func.count(BookingSnapshot.id))) == 4
    assert second.quality_report["totals"]["curr_turnover"] == "2400.00"


def test_status_and_financial_changes_are_versioned(db_session, batch_factory, tmp_path):
    import_rows(db_session, batch_factory, tmp_path / "before.xlsx", [sample_row("B-1")])
    second = import_rows(
        db_session,
        batch_factory,
        tmp_path / "after.xlsx",
        [sample_row("B-1", Status="CANCELLED", **{"Current Revenue": "-10,00"})],
    )
    changes = db_session.scalars(
        select(BookingChange).where(BookingChange.batch_id == second.id)
    ).all()
    change_keys = {(change.change_type, change.field_name) for change in changes}
    assert ("STATUS_CHANGED", "status") in change_keys
    assert ("FINANCIAL_CHANGED", "curr_revenue") in change_keys
    assert db_session.scalar(select(func.count(BookingSnapshot.id))) == 2
    stored_revenue = db_session.scalar(select(Booking.curr_revenue))
    assert str(stored_revenue) == second.quality_report["totals"]["curr_revenue"]


def test_unkeyed_rows_are_kept_separate(db_session, batch_factory, tmp_path):
    batch = import_rows(
        db_session,
        batch_factory,
        tmp_path / "unkeyed.xlsx",
        [sample_row(None), sample_row(None)],
    )
    bookings = db_session.scalars(select(Booking)).all()
    assert batch.distinct_booking_ids == 0
    assert batch.missing_booking_id_rows == 2
    assert len(bookings) == 2
    assert all(booking.bookings_id is None and booking.missing_bookings_id for booking in bookings)


def test_disappearance_requires_valid_coverage_and_two_absences(db_session, batch_factory, tmp_path):
    anchors = [
        sample_row("B-MIN", CreateDate="01/01/2026"),
        sample_row("B-MID", CreateDate="15/01/2026"),
        sample_row("B-MAX", CreateDate="31/01/2026"),
    ]
    import_rows(db_session, batch_factory, tmp_path / "initial.xlsx", anchors)
    present = [anchors[0], anchors[2]]
    second = import_rows(db_session, batch_factory, tmp_path / "absent-once.xlsx", present)
    third = import_rows(db_session, batch_factory, tmp_path / "absent-twice.xlsx", present)

    booking = db_session.scalar(select(Booking).where(Booking.bookings_id == "B-MID"))
    assert second.disappearance_flags == 0
    assert third.quality_report["disappearance_validation"]["performed"] is True
    assert third.disappearance_flags == 1
    assert booking.is_potentially_disappeared is True
    assert booking.missing_snapshot_count == 2
    assert db_session.scalar(
        select(func.count(BookingChange.id)).where(
            BookingChange.change_type == "POTENTIALLY_DISAPPEARED"
        )
    ) == 1


def test_shrinking_coverage_skips_disappearance_classification():
    previous = ImportBatch(
        status="COMPLETE",
        snapshot_min_date=date(2026, 1, 1),
        snapshot_max_date=date(2026, 1, 31),
    )
    valid, reason = disappearance_validation(
        previous,
        date(2026, 1, 2),
        date(2026, 1, 31),
        has_row_errors=False,
    )
    assert valid is False
    assert reason == "current_snapshot_does_not_cover_previous_ytd_period"
