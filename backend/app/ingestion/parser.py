import hashlib
import math
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import load_workbook

from app.ingestion.columns import COLUMN_MAP, REQUIRED_COLUMNS


class WorkbookStructureError(ValueError):
    pass


@dataclass
class WorkbookContents:
    normalized_rows: list[dict[str, Any]]
    raw_rows: list[dict[str, Any]]


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _headers(path: Path) -> list[str]:
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
        if not workbook.sheetnames:
            raise WorkbookStructureError("Workbook has no worksheets")
        worksheet = workbook[workbook.sheetnames[0]]
        values = next(worksheet.iter_rows(min_row=1, max_row=1, values_only=True), None)
        workbook.close()
    except WorkbookStructureError:
        raise
    except Exception as exc:
        raise WorkbookStructureError(f"Cannot read workbook: {exc}") from exc
    if not values:
        raise WorkbookStructureError("The first worksheet has no header row")
    return [str(value).strip() if value is not None else "" for value in values]


def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return None if pd.isna(value) else value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (str, int, bool)):
        return value
    if pd.isna(value):
        return None
    return str(value)


def read_workbook(path: str | Path) -> WorkbookContents:
    source = Path(path)
    if source.suffix.lower() not in {".xlsx", ".xlsm"}:
        raise WorkbookStructureError("Only .xlsx and .xlsm workbooks are supported")

    headers = _headers(source)
    if any(not header for header in headers):
        raise WorkbookStructureError("Workbook contains an empty column header")
    duplicates = sorted({header for header in headers if headers.count(header) > 1})
    if duplicates:
        raise WorkbookStructureError(f"Duplicate column headers: {duplicates}")

    expected = set(REQUIRED_COLUMNS)
    present = set(headers)
    missing = sorted(expected - present)
    unexpected = sorted(present - expected)
    if missing or unexpected:
        parts = []
        if missing:
            parts.append(f"missing columns: {missing}")
        if unexpected:
            parts.append(f"unexpected columns: {unexpected}")
        raise WorkbookStructureError("Workbook structure mismatch (" + "; ".join(parts) + ")")

    try:
        frame = pd.read_excel(source, sheet_name=0, dtype=object, engine="openpyxl")
    except Exception as exc:
        raise WorkbookStructureError(f"Cannot parse workbook: {exc}") from exc
    frame.columns = [str(column).strip() for column in frame.columns]
    frame = frame[list(REQUIRED_COLUMNS)]
    raw_records = frame.to_dict(orient="records")
    normalized = frame.rename(columns=COLUMN_MAP).to_dict(orient="records")
    return WorkbookContents(
        normalized_rows=normalized,
        raw_rows=[{key: _json_safe(value) for key, value in row.items()} for row in raw_records],
    )
