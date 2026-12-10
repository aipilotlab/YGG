from io import BytesIO

import pandas as pd
from sqlalchemy import func, select

from app.models.core import Booking, BookingSnapshot, ImportBatch, RawRow
from tests.helpers import sample_row


def workbook_bytes(rows) -> bytes:
    output = BytesIO()
    pd.DataFrame(rows).to_excel(output, index=False)
    return output.getvalue()


def test_health_is_public_and_imports_require_auth(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/imports").status_code == 401


def test_exact_reupload_is_rejected(client, auth_headers, db_session):
    content = workbook_bytes([sample_row("B-API")])
    files = {"file": ("snapshot.xlsx", content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    first = client.post("/api/imports", files=files, headers=auth_headers)
    assert first.status_code == 201, first.text
    assert first.json()["status"] == "COMPLETE"

    second = client.post("/api/imports", files=files, headers=auth_headers)
    assert second.status_code == 409
    assert second.json()["detail"]["existing_batch_id"] == first.json()["batch_id"]
    assert db_session.scalar(select(func.count(ImportBatch.id))) == 1


def test_large_import_persists_raw_rows_before_snapshots(client, auth_headers, db_session):
    rows = [sample_row(f"B-LARGE-{index}") for index in range(1001)]
    content = workbook_bytes(rows)
    response = client.post(
        "/api/imports",
        files={"file": ("large.xlsx", content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=auth_headers,
    )

    assert response.status_code == 201, response.text
    assert db_session.scalar(select(func.count(Booking.id))) == 1001
    assert db_session.scalar(select(func.count(RawRow.id))) == 1001
    assert db_session.scalar(select(func.count(BookingSnapshot.id))) == 1001


def test_failed_import_omits_workbook_values_from_errors(
    client, auth_headers, db_session, monkeypatch
):
    def fail_with_sensitive_value(*args):
        raise ValueError("private-workbook-cell-value")

    monkeypatch.setattr("app.ingestion.pipeline.reconcile_rows", fail_with_sensitive_value)
    content = workbook_bytes([sample_row("B-SAFE-ERROR")])
    response = client.post(
        "/api/imports",
        files={"file": ("failure.xlsx", content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=auth_headers,
    )

    assert response.status_code == 500
    batch = db_session.scalar(select(ImportBatch))
    assert batch.status == "FAILED"
    assert "ValueError" in batch.error_message
    assert "private-workbook-cell-value" not in batch.error_message
    assert "private-workbook-cell-value" not in batch.quality_report["error"]
    assert db_session.scalar(select(func.count(RawRow.id))) == 0


def test_invalid_structure_preserves_file_and_failed_batch(client, auth_headers, db_session):
    content = workbook_bytes([{"BookingsID": "B-1"}])
    response = client.post(
        "/api/imports",
        files={"file": ("invalid.xlsx", content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=auth_headers,
    )
    assert response.status_code == 422
    batch_id = response.json()["detail"]["batch_id"]
    from uuid import UUID
    batch = db_session.get(ImportBatch, UUID(batch_id))
    assert batch.status == "FAILED"
    assert batch.quality_report["status"] == "FAILED"
    assert db_session.scalar(select(func.count(ImportBatch.id))) == 1
    from pathlib import Path
    assert Path(batch.storage_path).is_file()
