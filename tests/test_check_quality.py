"""Test logic PASS / WARN / FAIL. Không gọi mạng: BigQuery được thay bằng bản giả."""
from datetime import datetime
from types import SimpleNamespace

import pytest

from src import check_quality
from src.check_quality import CHECKS, REJECT_BASELINE, Check, build_report, get_status, run_checks, summarize


class FakeClient:
    """Trả về cùng một con số cho mọi câu SQL."""

    def __init__(self, value):
        self.value = value

    def query(self, sql):
        return SimpleNamespace(result=lambda: [SimpleNamespace(value=self.value)])


@pytest.mark.parametrize("level, limit, value, expected", [
    ("FAIL", 0, 0, "PASS"),
    ("FAIL", 0, 1, "FAIL"),
    ("WARN", 1, 1, "PASS"),         # đúng bằng ngưỡng vẫn đạt
    ("WARN", 1, 1.01, "WARN"),
    ("FAIL", 0, None, "FAIL"),      # bảng rỗng
])
def test_status(level, limit, value, expected):
    assert get_status(Check("x", "demo", "", limit, level), value) == expected


def test_overall_is_the_worst_status():
    warn, fail = Check("x", "w", "", level="WARN"), Check("x", "f", "")
    assert summarize([(warn, 0, "PASS")])[0] == "PASS"
    assert summarize([(warn, 1, "WARN"), (fail, 0, "PASS")]) == ("WARN", "1 PASS, 1 WARN, 0 FAIL")
    assert summarize([(warn, 1, "WARN"), (fail, 1, "FAIL")])[0] == "FAIL"


def test_report_lists_every_check():
    report = build_report(run_checks(FakeClient(0)), datetime(2026, 12, 28, 9, 0))
    assert "**PASS** (17 PASS, 0 WARN, 0 FAIL), checked 2026-12-28 09:00" in report
    assert all(check.name in report for check in CHECKS)


@pytest.mark.parametrize("value, stops", [(0, False), (5, True)])
def test_exit_code_and_report_file(monkeypatch, tmp_path, value, stops):
    monkeypatch.setattr(check_quality, "get_client", lambda: FakeClient(value))
    monkeypatch.setattr(check_quality, "REPORT_PATH", tmp_path / "report.md")
    if stops:
        with pytest.raises(SystemExit) as error:
            check_quality.main()
        assert error.value.code == 1
    else:
        check_quality.main()
    assert (tmp_path / "report.md").exists()    # có báo cáo cả khi FAIL


def test_baseline_covers_every_known_reason():
    assert sum(REJECT_BASELINE.values()) == pytest.approx(100 * 2487 / 82497, abs=0.05)
