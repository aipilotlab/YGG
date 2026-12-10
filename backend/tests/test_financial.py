from decimal import Decimal

import pytest

from app.ingestion.financial import parse_money, parse_percent


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("€1.234,56", Decimal("1234.56")),
        ("$1,234.56", Decimal("1234.56")),
        ("1,234", Decimal("1234.00")),
        ("12,5", Decimal("12.50")),
        ("(€250,00)", Decimal("-250.00")),
        ("€1 000,00-", Decimal("-1000.00")),
        (-42.105, Decimal("-42.105")),
        (None, None),
        ("N/A", None),
    ],
)
def test_money_parsing(source, expected):
    assert parse_money(source) == expected


def test_negative_revenue_is_not_rejected():
    assert parse_money("(180,51)") == Decimal("-180.51")


def test_percent_parsing_preserves_decimal_value():
    assert parse_percent("12,50%") == Decimal("12.500000")


@pytest.mark.parametrize("source", ["12,34,56", "not-a-number", True, float("inf")])
def test_invalid_financial_values_fail_loudly(source):
    with pytest.raises(ValueError):
        parse_money(source)
