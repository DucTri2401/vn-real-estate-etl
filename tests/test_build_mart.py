"""Test phần kiểm tra star schema. Không gọi mạng."""
import re

import pytest

from src.build_mart import SQL_DIR, find_problems

GOOD = {
    "staging_rows": 100, "fact_rows": 100, "distinct_listings": 100,
    "missing_date": 0, "missing_location": 0, "missing_house_type": 0, "missing_legal_status": 0,
}


def test_good_result_has_no_problems():
    assert find_problems(GOOD) == []


@pytest.mark.parametrize("change, expected", [
    ({"fact_rows": 99, "distinct_listings": 99}, "fact_rows = 99"),   # mất tin
    ({"fact_rows": 101}, "fact_rows = 101"),                          # nhân đôi tin
    ({"missing_location": 3}, "missing_location = 3"),
])
def test_problem_is_reported(change, expected):
    assert any(expected in p for p in find_problems({**GOOD, **change}))


@pytest.mark.parametrize("path", sorted(SQL_DIR.glob("*.sql")), ids=lambda p: p.name)
def test_each_file_rebuilds_the_table_it_is_named_after(path):
    sql = re.sub(r"--.*", "", path.read_text(encoding="utf-8"))
    table = path.stem.split("_", 1)[1]
    assert sql.strip().startswith(f"CREATE OR REPLACE TABLE re_mart.{table} AS")
    assert not re.search(r"\b(INSERT|UPDATE|DELETE|MERGE)\b", sql)    # sandbox không cho DML
