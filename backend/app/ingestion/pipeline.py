import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion.duplicates import accepted_rows, mark_duplicate_booking_ids
from app.ingestion.parser import read_workbook
from app.ingestion.quality import build_quality_report
from app.ingestion.reconciler import flag_disappearances, reconcile_rows
from app.ingestion.validator import validate_row
from app.models.core import AuditLog, ImportBatch, RawRow

logger = logging.getLogger(__name__)
SUCCESS_STATUSES = ("COMPLETE", "COMPLETE_WITH_ERRORS")


def process_import(db: Session, batch: ImportBatch) -> ImportBatch:
    batch.status = "PROCESSING"
    batch.error_message = None
    batch.started_at = datetime.now(timezone.utc)
    db.commit()

    try:
        contents = read_workbook(batch.storage_path)
        batch.rows_received = len(contents.normalized_rows)
        raw_models: dict[int, RawRow] = {}
        validated_rows = []

        for index, (normalized, raw) in enumerate(
            zip(contents.normalized_rows, contents.raw_rows, strict=True)
        ):
            row_number = index + 2
            raw_model = RawRow(
                id=uuid.uuid4(),
                batch_id=batch.id,
                row_number=row_number,
                raw_data=raw,
                validation_status="PENDING",
                validation_issues=[],
            )
            db.add(raw_model)
            raw_models[row_number] = raw_model
            validated_rows.append(validate_row(normalized, row_number))

        duplicates = mark_duplicate_booking_ids(validated_rows)
        for row in validated_rows:
            raw_model = raw_models[row["row_number"]]
            raw_model.validation_status = row["validation_status"]
            raw_model.validation_issues = row["issues"]
            raw_model.is_duplicate = row["is_duplicate"]

        accepted = accepted_rows(validated_rows)
        dates = [row["create_date"] for row in accepted if row["create_date"]]
        batch.snapshot_min_date = min(dates) if dates else None
        batch.snapshot_max_date = max(dates) if dates else None

        # Snapshots reference these raw-row UUIDs. Flush explicitly so large
        # insert batches cannot reach PostgreSQL ahead of their raw rows.
        db.flush()

        previous_batch = db.scalar(
            select(ImportBatch)
            .where(
                ImportBatch.id != batch.id,
                ImportBatch.status.in_(SUCCESS_STATUSES),
            )
            .order_by(ImportBatch.uploaded_at.desc(), ImportBatch.completed_at.desc())
            .limit(1)
        )

        counters, seen_booking_ids = reconcile_rows(db, batch, validated_rows, raw_models)
        has_row_errors = any(row["validation_status"] == "ERROR" for row in validated_rows)
        disappearance = flag_disappearances(
            db,
            batch,
            previous_batch,
            seen_booking_ids,
            has_row_errors,
        )
        report = build_quality_report(
            validated_rows,
            duplicates,
            counters,
            disappearance,
        )

        batch.rows_accepted = report["rows_accepted"]
        batch.rows_with_warnings = report["rows_with_warnings"]
        batch.rows_with_errors = report["rows_with_errors"]
        batch.duplicate_rows_excluded = report["duplicate_rows_excluded"]
        batch.distinct_booking_ids = report["distinct_booking_ids"]
        batch.missing_booking_id_rows = report["missing_booking_id_rows"]
        batch.new_bookings = counters["new_bookings"]
        batch.changed_bookings = counters["changed_bookings"]
        batch.unchanged_bookings = counters["unchanged_bookings"]
        batch.disappearance_flags = disappearance["new_flags"]
        batch.quality_report = report
        batch.status = "COMPLETE_WITH_ERRORS" if has_row_errors else "COMPLETE"
        batch.completed_at = datetime.now(timezone.utc)
        db.add(
            AuditLog(
                id=uuid.uuid4(),
                actor="system:import",
                action="IMPORT_COMPLETED",
                entity_type="import_batch",
                entity_id=str(batch.id),
                details={
                    "status": batch.status,
                    "rows_received": batch.rows_received,
                    "rows_accepted": batch.rows_accepted,
                    "sha256": batch.sha256,
                },
            )
        )
        db.commit()
        db.refresh(batch)
        return batch
    except Exception as exc:
        db.rollback()
        failed_batch = db.get(ImportBatch, batch.id)
        if failed_batch is not None:
            failed_batch.status = "FAILED"
            failed_batch.error_message = (
                f"{type(exc).__name__}: Import processing failed; "
                "workbook values are omitted from this error"
            )
            failed_batch.completed_at = datetime.now(timezone.utc)
            failed_batch.quality_report = {
                "status": "FAILED",
                "error": failed_batch.error_message,
                "raw_rows_preserved": 0,
            }
            db.add(
                AuditLog(
                    id=uuid.uuid4(),
                    actor="system:import",
                    action="IMPORT_FAILED",
                    entity_type="import_batch",
                    entity_id=str(failed_batch.id),
                    details={"error": failed_batch.error_message},
                )
            )
            db.commit()
        logger.error("Import %s failed with %s", batch.id, type(exc).__name__)
        raise
