import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="RECEIVED", nullable=False, index=True)
    uploaded_by: Mapped[str] = mapped_column(String(255), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rows_received: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_accepted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_with_warnings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_with_errors: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_rows_excluded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    distinct_booking_ids: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_booking_id_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_bookings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    changed_bookings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unchanged_bookings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    disappearance_flags: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    snapshot_min_date: Mapped[date | None] = mapped_column(Date)
    snapshot_max_date: Mapped[date | None] = mapped_column(Date)
    quality_report: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE)
    error_message: Mapped[str | None] = mapped_column(Text)


class RawRow(Base):
    __tablename__ = "import_raw_rows"
    __table_args__ = (UniqueConstraint("batch_id", "row_number"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("import_batches.id"), nullable=False, index=True
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_data: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(24), nullable=False)
    validation_issues: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON_TYPE, default=list, nullable=False
    )
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    bookings_id: Mapped[str | None] = mapped_column(String(128), unique=True, index=True)
    missing_bookings_id: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    agency_country: Mapped[str | None] = mapped_column(String(255))
    agency_id: Mapped[str | None] = mapped_column(String(128))
    agency_name: Mapped[str | None] = mapped_column(Text)
    create_date: Mapped[date | None] = mapped_column(Date, index=True)
    current_status: Mapped[str | None] = mapped_column(String(128), index=True)
    supplier_group: Mapped[str | None] = mapped_column(String(255))
    company: Mapped[str | None] = mapped_column(String(255), index=True)
    business_nature: Mapped[str | None] = mapped_column(String(255))
    supplier: Mapped[str | None] = mapped_column(String(255))
    agency_city: Mapped[str | None] = mapped_column(String(255))
    sales_manager: Mapped[str | None] = mapped_column(String(255))
    nationality: Mapped[str | None] = mapped_column(String(255))
    supplier_classification: Mapped[str | None] = mapped_column(String(255))
    hotel_country: Mapped[str | None] = mapped_column(String(255), index=True)
    hotel_city: Mapped[str | None] = mapped_column(String(255), index=True)
    hotel_id: Mapped[str | None] = mapped_column(String(128))
    hotel_name: Mapped[str | None] = mapped_column(Text)
    stars: Mapped[Decimal | None] = mapped_column(Numeric(3, 1))
    prev_turnover: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    curr_turnover: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    prev_revenue: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    curr_revenue: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    prev_cxl_pct: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    curr_cxl_pct: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    prev_room_nights: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    curr_room_nights: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    prev_mu: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    curr_mu: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    first_seen_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("import_batches.id"), nullable=False
    )
    last_seen_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("import_batches.id"), nullable=False, index=True
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, onupdate=func.now()
    )
    missing_snapshot_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_potentially_disappeared: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )


class BookingSnapshot(Base):
    __tablename__ = "booking_snapshots"
    __table_args__ = (
        UniqueConstraint("raw_row_id"),
        UniqueConstraint("batch_id", "bookings_id"),
        Index("ix_snapshot_batch_booking", "batch_id", "booking_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("import_batches.id"), nullable=False, index=True
    )
    booking_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("bookings.id"), nullable=False, index=True
    )
    raw_row_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("import_raw_rows.id"), nullable=False
    )
    bookings_id: Mapped[str | None] = mapped_column(String(128), index=True)
    create_date: Mapped[date | None] = mapped_column(Date)
    snapshot_status: Mapped[str | None] = mapped_column(String(128))
    prev_turnover: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    curr_turnover: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    prev_revenue: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    curr_revenue: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    prev_room_nights: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    curr_room_nights: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    normalized_data: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    snapshotted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BookingChange(Base):
    __tablename__ = "booking_changes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    booking_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("bookings.id"), nullable=False, index=True
    )
    batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("import_batches.id"), nullable=False, index=True
    )
    change_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    field_name: Mapped[str | None] = mapped_column(String(128))
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(64))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
