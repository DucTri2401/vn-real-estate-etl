"""Tài liệu phải theo kịp code: thêm cột hay lý do loại mà quên ghi thì test báo lỗi."""
import re
from pathlib import Path

import pytest

from src.build_mart import SQL_DIR
from src.load_bigquery import CLEAN_SCHEMA, RAW_SCHEMA, REJECTED_SCHEMA

DICTIONARY = Path("docs/data_dictionary.md").read_text(encoding="utf-8")
DOCUMENTED = set(re.findall(r"`([a-z0-9_]+)`", DICTIONARY))


@pytest.mark.parametrize("schema", [RAW_SCHEMA, CLEAN_SCHEMA, REJECTED_SCHEMA])
def test_every_loaded_column_is_documented(schema):
    assert {name for name, _, _ in schema} <= DOCUMENTED


def test_every_mart_table_is_documented():
    assert {path.stem.split("_", 1)[1] for path in SQL_DIR.glob("*.sql")} <= DOCUMENTED


def test_every_reject_reason_is_documented():
    source = Path("src/rejected.py").read_text(encoding="utf-8")
    reasons = set(re.findall(r'\("([a-z_]+)", ', source)) | {"duplicate"}
    assert len(reasons) == 10
    assert reasons <= DOCUMENTED


@pytest.mark.parametrize("path", ["README.md", "docs/runbook.md", "docs/data_dictionary.md"])
def test_links_point_to_real_files(path):
    page = Path(path)
    for link in re.findall(r"\]\(([^)#]+)\)", page.read_text(encoding="utf-8")):
        if not link.startswith("http"):
            assert (page.parent / link).exists(), f"{path}: {link}"
