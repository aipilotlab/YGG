from pathlib import Path
from typing import Any

import pandas as pd

from app.ingestion.columns import REQUIRED_COLUMNS
from app.ingestion.pipeline import process_import


def sample_row(bookings_id: Any = "B-001", **overrides: Any) -> dict[str, Any]:
    row = {
        "Agencies Country": "Türkiye",
        "AgencyID": "A-001",
        "Agency": "Test Agency",
        "CreateDate": "15/01/2026",
        "Status": "VOUCHER ISSUED",
        "EndSupplierGroupName": "Group",
        "Company": "Test Feed",
        "Business Nature Group": "Leisure",
        "BookingsID": bookings_id,
        "Supplier": "Supplier",
        "Agency City": "Istanbul",
        "SalesManager": "Manager",
        "Pax Nationality": "TR",
        "EndSupplierClassification": "Hotel",
        "Hotel_Country": "Türkiye",
        "Hotel City": "Antalya",
        "Hotel ID": "H-001",
        "Hotel Name": "Test Hotel",
        "Stars": 5,
        "Previous Turnover": "1.000,00",
        "Current Turnover": "1.200,00",
        "Previous Revenue": "100,00",
        "Current Revenue": "120,00",
        "Previous % CXL": "2,5",
        "Current % CXL": "3,5",
        "Previous RoomNight": 10,
        "Current RoomNight": 12,
        "Previous MU": "10,00",
        "Current MU": "10,00",
    }
    row.update(overrides)
    return row


def write_workbook(path: Path, rows: list[dict[str, Any]]) -> Path:
    pd.DataFrame(rows, columns=list(REQUIRED_COLUMNS)).to_excel(path, index=False)
    return path


def import_rows(session, batch_factory, path: Path, rows: list[dict[str, Any]]):
    write_workbook(path, rows)
    batch = batch_factory(path)
    return process_import(session, batch)
