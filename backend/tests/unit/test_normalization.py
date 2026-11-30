from decimal import Decimal

import pytest

from app.ingest.normalization import (
    decimal_string,
    normalize_deal_no,
    normalize_global_id,
    normalize_record,
    parse_decimal,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("GID-ABCDEF12", "GID-abcdef12"),
        ("gid:abcdef12", "GID-abcdef12"),
        ("AbCdEf12", "GID-abcdef12"),
    ],
)
def test_global_id_normalization(raw, expected):
    assert normalize_global_id(raw) == (expected, "normalized_global_id")


def test_does_not_guess_scientific_global_id():
    assert normalize_global_id("3,69E+08") == (None, "invalid")


@pytest.mark.parametrize("raw", ["D-001090", "D001090", "d001090"])
def test_deal_number_normalization(raw):
    assert normalize_deal_no(raw)[0] == "D001090"


def test_decimal_is_exact_and_zero_is_not_missing():
    assert parse_decimal("25 030 388,38") == Decimal("25030388.38")
    assert decimal_string(parse_decimal("0")) == "0"
    assert decimal_string(parse_decimal("50.0100")) == "50.01"


def test_identifiers_remain_strings_with_leading_zeroes():
    normalized, provenance = normalize_record(
        "fo2",
        {
            "fo2_deal_id": " 0007 ",
            "fo1_deal_id": " 0001 ",
            "global_id": "gid:12345678",
            "deal_no": "D-000001",
            "leg": "buy",
            "counterparty_name": " A ",
            "counterparty_inn": "0012345678",
            "counterparty_id": "CP-1",
            "group_member": "N",
            "amount": "0",
            "trade_date": "2024-01-01",
            "maturity_date": "2025-01-01",
            "amortization_flag": "N",
            "deal_type": "oil",
        },
    )
    assert normalized["fo2_deal_id"] == "0007"
    assert normalized["counterparty_inn"] == "0012345678"
    assert normalized["amount"] == "0"
    assert normalized["leg"] == "BUY"
    assert not provenance["issues"]
