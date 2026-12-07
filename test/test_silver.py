from datetime import date

import polars as pl

from src import silver


def test_clean_text_gives_one_format():
    df = pl.DataFrame({"a": [" active ", "Active", "Ñandú  Café", "#emea@"]})
    assert silver.clean_text(df)["a"].to_list() == [
        "ACTIVE",
        "ACTIVE",
        "NANDU CAFE",
        "EMEA",
    ]


def test_clean_text_makes_real_nulls():
    df = pl.DataFrame({"a": ["", "  ", "NULL", "null"]})
    assert silver.clean_text(df)["a"].to_list() == [None, None, None, None]


def test_clean_text_keeps_numbers_and_dates():
    values = ["-5", "45.50", "7/15/2024", "2024-01-15"]
    df = pl.DataFrame({"a": values})
    assert silver.clean_text(df)["a"].to_list() == values


def test_cast_types():
    df = pl.DataFrame(
        {
            "qty": ["1", "abc"],
            "day": ["2024-01-31", "01/31/2024"],
            "extra": ["x", "y"],
        }
    )
    out = silver.cast_types(df, {"qty": "integer", "day": "date"})
    # Bad number becomes null
    assert out["qty"].to_list() == [1, None]
    # Both date formats work
    assert out["day"].to_list() == [date(2024, 1, 31), date(2024, 1, 31)]
    # Column not in YAML removed
    assert out.columns == ["qty", "day"]


def test_bad_values_are_reported(caplog):
    before = pl.DataFrame({"day": ["15-12-2023"]})
    after = silver.cast_types(before, {"day": "date"})
    silver.report_bad_values("t", before, after)
    assert "15-12-2023" in caplog.text


def test_repeated_id_keeps_first_row(caplog):
    df = pl.DataFrame({"id": ["A", "B", "A"], "value": [1, 2, 3]})
    out = silver.drop_repeated_keys("t", df, ["id"])
    assert out.rows() == [("A", 1), ("B", 2)]
    assert "1 rows dropped" in caplog.text


def test_merged_spellings_are_reported(caplog):
    raw = pl.DataFrame({"a": ["yes", "YES", "No"]})
    silver.report_merged_values("t", raw, silver.clean_text(raw))
    assert "spellings merged ['YES', 'yes']" in caplog.text
