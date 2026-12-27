"""Test phần nạp BigQuery. Không gọi mạng: client được thay bằng bản giả."""
from types import SimpleNamespace

import pandas as pd
import pytest

from src.load_bigquery import CLEAN_SCHEMA, get_client, load_table, to_csv_bytes

SCHEMA = [("ward_code", "STRING", "NULLABLE"), ("floors", "INT64", "NULLABLE")]


class FakeClient:
    project = "demo"

    def __init__(self, rows_in_bigquery):
        self.rows = rows_in_bigquery

    def load_table_from_file(self, file, table_id, job_config):
        self.sent, self.table_id, self.config = file.read(), table_id, job_config
        return SimpleNamespace(result=lambda: None)

    def get_table(self, table_id):
        return SimpleNamespace(num_rows=self.rows)


@pytest.fixture
def df():
    return pd.DataFrame({
        "extra": ["x", "y"],
        "floors": [4.0, None],              # pandas đọc cột số có ô trống thành 4.0
        "ward_code": ["00241", None],
    })


def test_csv_keeps_codes_integers_nulls_and_column_order(df):
    assert to_csv_bytes(df, SCHEMA) == b"ward_code,floors\n00241,4\n\\N,\\N\n"


def test_old_clean_file_gives_a_clear_error(df):
    with pytest.raises(ValueError, match="raw_row"):
        to_csv_bytes(df, CLEAN_SCHEMA)


def test_load_replaces_the_table(df):
    client = FakeClient(rows_in_bigquery=2)
    load_table(client, "re_staging.demo", df, SCHEMA)
    assert client.table_id == "demo.re_staging.demo"
    assert client.config.write_disposition == "WRITE_TRUNCATE"


def test_row_count_mismatch_stops_the_load(df):
    with pytest.raises(RuntimeError, match="gửi 2 dòng, BigQuery có 1"):
        load_table(FakeClient(rows_in_bigquery=1), "re_staging.demo", df, SCHEMA)


def test_missing_project_gives_a_clear_error(monkeypatch):
    monkeypatch.setenv("BQ_PROJECT", "")
    with pytest.raises(SystemExit, match="BQ_PROJECT"):
        get_client()
