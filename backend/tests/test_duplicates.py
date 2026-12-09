import hashlib

from sqlalchemy import func, select

from app.ingestion.duplicates import accepted_rows, mark_duplicate_booking_ids
from app.ingestion.parser import file_sha256
from app.ingestion.validator import validate_row
from app.models.core import BookingSnapshot, RawRow
from tests.helpers import import_rows, sample_row


def test_file_hash_uses_exact_bytes(tmp_path):
    path = tmp_path / "source.bin"
    content = b"original workbook bytes"
    path.write_bytes(content)
    assert file_sha256(path) == hashlib.sha256(content).hexdigest()
    path.write_bytes(content + b" ")
    assert file_sha256(path) != hashlib.sha256(content).hexdigest()


def test_duplicate_ids_keep_first_occurrence_only():
    rows = [
        validate_row({"bookings_id": "B-1", "create_date": "01/01/2026", "status": "VOUCHER ISSUED"}, 2),
        validate_row({"bookings_id": "B-1", "create_date": "01/01/2026", "status": "CANCELLED"}, 3),
        validate_row({"bookings_id": "B-2", "create_date": "01/01/2026", "status": "VOUCHER ISSUED"}, 4),
    ]
    duplicates = mark_duplicate_booking_ids(rows)
    assert duplicates == {"B-1": 2}
    assert [row["row_number"] for row in accepted_rows(rows)] == [2, 4]
    assert rows[1]["is_duplicate"] is True


def test_duplicate_rows_are_raw_preserved_but_not_counted(db_session, batch_factory, tmp_path):
    batch = import_rows(
        db_session,
        batch_factory,
        tmp_path / "duplicates.xlsx",
        [sample_row("B-1"), sample_row("B-1"), sample_row("B-2")],
    )
    assert batch.rows_received == 3
    assert batch.rows_accepted == 2
    assert batch.duplicate_rows_excluded == 1
    assert batch.distinct_booking_ids == 2
    assert batch.quality_report["totals"]["curr_revenue"] == "240.00"
    assert db_session.scalar(select(func.count(RawRow.id))) == 3
    assert db_session.scalar(select(func.count(BookingSnapshot.id))) == 2
