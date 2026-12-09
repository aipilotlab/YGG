from decimal import Decimal

import pytest

from app.ingestion.columns import COLUMN_MAP
from app.ingestion.parser import WorkbookStructureError, read_workbook
from app.ingestion.validator import validate_row
from tests.helpers import sample_row, write_workbook


def normalized(row):
    return {COLUMN_MAP[key]: value for key, value in row.items()}


def test_negative_revenue_and_missing_id_are_preserved():
    result = validate_row(
        normalized(sample_row(None, **{"Current Revenue": "-120,25"})),
        row_number=2,
    )
    assert result["bookings_id"] is None
    assert result["curr_revenue"] == Decimal("-120.25")
    assert result["validation_status"] == "WARNING"
    assert "BOOKING_ID_MISSING" in {issue["code"] for issue in result["issues"]}
    assert "NEGATIVE_REVENUE" in {issue["code"] for issue in result["issues"]}


def test_invalid_financial_value_marks_row_error():
    result = validate_row(
        normalized(sample_row(**{"Current Turnover": "invalid"})),
        row_number=2,
    )
    assert result["validation_status"] == "ERROR"
    assert result["curr_turnover"] is None


def test_unknown_status_is_warning_not_lost_status():
    result = validate_row(normalized(sample_row(Status="NEW SUPPLIER STATUS")), 2)
    assert result["status"] == "NEW SUPPLIER STATUS"
    assert result["validation_status"] == "WARNING"


def test_strict_workbook_validation_rejects_missing_and_extra_columns(tmp_path):
    missing_path = tmp_path / "missing.xlsx"
    row = sample_row()
    del row["BookingsID"]
    write_workbook(missing_path, [row])
    # Rebuild without reintroducing the required column through the helper's column contract.
    import pandas as pd
    pd.DataFrame([row]).to_excel(missing_path, index=False)
    with pytest.raises(WorkbookStructureError, match="missing columns"):
        read_workbook(missing_path)

    extra_path = tmp_path / "extra.xlsx"
    pd.DataFrame([{**sample_row(), "Unexpected": "value"}]).to_excel(extra_path, index=False)
    with pytest.raises(WorkbookStructureError, match="unexpected columns"):
        read_workbook(extra_path)


def test_valid_workbook_retains_raw_values(tmp_path):
    path = write_workbook(tmp_path / "valid.xlsx", [sample_row(123)])
    contents = read_workbook(path)
    assert contents.raw_rows[0]["BookingsID"] == 123
    assert contents.normalized_rows[0]["bookings_id"] == 123
