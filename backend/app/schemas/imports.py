import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ImportBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    sha256: str
    file_size_bytes: int
    status: str
    uploaded_by: str
    uploaded_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    rows_received: int
    rows_accepted: int
    rows_with_warnings: int
    rows_with_errors: int
    duplicate_rows_excluded: int
    distinct_booking_ids: int
    missing_booking_id_rows: int
    new_bookings: int
    changed_bookings: int
    unchanged_bookings: int
    disappearance_flags: int
    snapshot_min_date: date | None
    snapshot_max_date: date | None
    quality_report: dict[str, Any] | None
    error_message: str | None


class UploadResponse(BaseModel):
    batch_id: uuid.UUID
    status: str
    quality_report: dict[str, Any] | None


class AuthResponse(BaseModel):
    authenticated: bool
    username: str
