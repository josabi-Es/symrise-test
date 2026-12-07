import polars as pl
import pytest

from src import bronze


class FakeClient:
    # Returns last row count
    def __init__(self, last_rows):
        self.last_rows = last_rows

    def fetch_one(self, query, params):
        return (self.last_rows,)


def test_csv_is_read_as_text(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("id,qty,name\n007,1.50,NULL\n", encoding="utf-8")
    # Nothing changes in bronze
    assert bronze.read_csv_as_text(path).row(0) == ("007", "1.50", "NULL")


def test_missing_column_fails():
    df = pl.DataFrame({"id": ["1"]})
    with pytest.raises(ValueError, match="Missing columns"):
        bronze.check_columns("t", df, ["id", "name"])


def test_unsafe_column_name_fails():
    df = pl.DataFrame({"id; drop table": ["1"]})
    with pytest.raises(ValueError, match="Invalid column names"):
        bronze.check_columns("t", df, ["id; drop table"])


def test_new_column_only_warns(caplog):
    df = pl.DataFrame({"id": ["1"], "brand": ["x"]})
    bronze.check_columns("t", df, ["id"])
    assert "new columns ['brand']" in caplog.text


def test_big_change_in_rows_warns(caplog):
    # 100 rows before, now 300
    bronze.check_volume(FakeClient(last_rows=100), "t", 300)
    assert "rows changed from 100 to 300" in caplog.text


def test_small_change_in_rows_is_silent(caplog):
    bronze.check_volume(FakeClient(last_rows=100), "t", 150)
    assert caplog.text == ""


def test_csv_not_in_yaml_is_found(tmp_path):
    (tmp_path / "products.csv").write_text("x", encoding="utf-8")
    (tmp_path / "new.csv").write_text("x", encoding="utf-8")
    config = {"bronze": {"products": {"file": "products.csv"}}}
    assert bronze.find_unregistered_files(tmp_path, config) == ["new.csv"]
