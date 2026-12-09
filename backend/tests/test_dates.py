from datetime import date, datetime

import pandas as pd
import pytest

from app.ingestion.dates import parse_date


@pytest.mark.parametrize(
    "source",
    [
        "31/01/2026",
        "2026-01-31",
        datetime(2026, 1, 31, 12, 30),
        pd.Timestamp("2026-01-31"),
        (date(2026, 1, 31) - date(1899, 12, 30)).days,
    ],
)
def test_date_parsing(source):
    assert parse_date(source) == date(2026, 1, 31)


def test_missing_date_is_distinct_from_invalid_date():
    assert parse_date(None) is None
    assert parse_date("") is None
    with pytest.raises(ValueError):
        parse_date("not-a-date")
