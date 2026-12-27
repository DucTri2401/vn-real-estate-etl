"""Kiểm tra chất lượng dữ liệu trên BigQuery và ghi báo cáo PASS / WARN / FAIL.

    python src/check_quality.py     chạy sau load_bigquery.py và build_mart.py

Mỗi câu SQL trả về một con số (cột `value`), đạt khi value <= limit.
    FAIL  dữ liệu sai, không nên dùng: chương trình thoát với mã lỗi 1
    WARN  dữ liệu dùng được nhưng nguồn có thể đã thay đổi, cần người xem lại
"""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from load_bigquery import get_client
from transform import MAX_AREA_M2, MAX_PRICE_M2, MIN_AREA_M2, MIN_PRICE_M2

REPORT_PATH = Path("docs/data_quality_report.md")

# Tỷ lệ % số dòng thô bị loại theo từng lý do, đo ngày 27/12/2026 trên 82.497 dòng.
REJECT_BASELINE = {
    "duplicate": 1.28,
    "price_too_low": 1.23,
    "price_too_high": 0.20,
    "unreadable_price": 0.14,
    "missing_address_or_ward": 0.08,
    "missing_house_type": 0.03,
    "area_out_of_range": 0.03,
    "missing_price": 0.01,
}


@dataclass
class Check:
    layer: str
    name: str
    sql: str
    limit: float = 0
    level: str = "FAIL"     # kết quả ghi vào báo cáo nếu không đạt


def price_limit_sql():
    """Trần giá theo loại nhà, lấy từ transform.py để ngưỡng chỉ khai báo một nơi."""
    cases = " ".join(f"WHEN '{name}' THEN {limit}" for name, limit in MAX_PRICE_M2.items())
    return f"CASE house_type {cases} ELSE 0 END"


def unique_sql(table, key):
    return f"SELECT COUNT(*) - COUNT(DISTINCT {key}) AS value FROM {table}"


def reject_drift_sql():
    """Số lý do có tỷ lệ vượt 2 lần mức gốc cộng 0,1 điểm %."""
    baseline = " UNION ALL ".join(
        f"SELECT '{reason}' AS reason, {share} AS share" for reason, share in REJECT_BASELINE.items()
    )
    return f"""
        WITH baseline AS ({baseline}),
        total AS (SELECT COUNT(*) AS n FROM re_raw.listings),
        today AS (SELECT reason, COUNT(*) AS n FROM re_staging.stg_rejected GROUP BY reason)
        SELECT COUNT(*) AS value
        FROM today CROSS JOIN total LEFT JOIN baseline ON baseline.reason = today.reason
        WHERE 100 * SAFE_DIVIDE(today.n, total.n) > 2 * IFNULL(baseline.share, 0) + 0.1"""


CHECKS = [
    # Đủ dòng: không tin nào biến mất giữa các tầng
    Check("raw", "Raw table is not empty",
          "SELECT IF(COUNT(*) = 0, 1, 0) AS value FROM re_raw.listings"),
    Check("staging", "Raw rows = clean + rejected (difference)", """
        SELECT ABS((SELECT COUNT(*) FROM re_raw.listings)
                 - (SELECT COUNT(*) FROM re_staging.stg_listings)
                 - (SELECT COUNT(*) FROM re_staging.stg_rejected)) AS value"""),
    Check("staging", "Rows both clean and rejected", """
        SELECT COUNT(*) AS value FROM re_staging.stg_listings AS s
        JOIN re_staging.stg_rejected AS r ON r.raw_row = s.raw_row"""),
    Check("staging", "Repeated raw_row", unique_sql("re_staging.stg_listings", "raw_row")),

    # Giá trị hợp lệ
    Check("staging", "Price outside the limits of its house type", f"""
        SELECT COUNT(*) AS value FROM re_staging.stg_listings
        WHERE price_vnd_m2 < {MIN_PRICE_M2} OR price_vnd_m2 > {price_limit_sql()}"""),
    Check("staging", f"Area outside {MIN_AREA_M2}-{MAX_AREA_M2} m2", f"""
        SELECT COUNT(*) AS value FROM re_staging.stg_listings
        WHERE area_m2 < {MIN_AREA_M2} OR area_m2 > {MAX_AREA_M2}"""),
    Check("staging", "Posted date in the future", """
        SELECT COUNT(*) AS value FROM re_staging.stg_listings WHERE posted_date > CURRENT_DATE()"""),
    Check("staging", "Codes with a wrong length (lost leading zero)", """
        SELECT COUNT(*) AS value FROM re_staging.stg_listings
        WHERE LENGTH(ward_code) != 5 OR LENGTH(district_code) != 3"""),

    # Nguồn có thay đổi không
    Check("staging", "Listings posted twice with identical values", """
        SELECT (SELECT COUNT(*) FROM re_staging.stg_listings) - COUNT(*) AS value
        FROM (SELECT DISTINCT posted_date, address, district, ward, house_type, legal_status,
                              floors, bedrooms, area_m2, price_vnd_m2
              FROM re_staging.stg_listings)""", level="WARN"),
    Check("staging", "Listings without a ward code (%)", """
        SELECT ROUND(100 * SAFE_DIVIDE(COUNTIF(ward_code IS NULL), COUNT(*)), 2) AS value
        FROM re_staging.stg_listings""", limit=1, level="WARN"),
    Check("staging", "Listings without a posted date (%)", """
        SELECT ROUND(100 * SAFE_DIVIDE(COUNTIF(posted_date IS NULL), COUNT(*)), 2) AS value
        FROM re_staging.stg_listings""", limit=1, level="WARN"),
    Check("staging", "Reject reasons far above their usual share", reject_drift_sql(), level="WARN"),

    # Star schema khớp với staging
    Check("mart", "Fact rows = staging rows (difference)", """
        SELECT ABS((SELECT COUNT(*) FROM re_mart.fact_listing)
                 - (SELECT COUNT(*) FROM re_staging.stg_listings)) AS value"""),
    Check("mart", "Total of prices = staging (difference)", """
        SELECT ABS((SELECT IFNULL(SUM(price_vnd_m2), 0) FROM re_mart.fact_listing)
                 - (SELECT IFNULL(SUM(price_vnd_m2), 0) FROM re_staging.stg_listings)) AS value"""),
    Check("mart", "Repeated listing in fact", unique_sql("re_mart.fact_listing", "raw_row")),
    Check("mart", "Repeated location key", unique_sql("re_mart.dim_location", "location_key")),
    Check("mart", "Fact rows without a matching dimension", """
        SELECT COUNT(*) AS value
        FROM re_mart.fact_listing AS f
        LEFT JOIN re_mart.dim_date         AS d ON d.date_key = f.date_key
        LEFT JOIN re_mart.dim_location     AS l ON l.location_key = f.location_key
        LEFT JOIN re_mart.dim_house_type   AS h ON h.house_type_key = f.house_type_key
        LEFT JOIN re_mart.dim_legal_status AS g ON g.legal_status_key = f.legal_status_key
        WHERE d.date_key IS NULL OR l.location_key IS NULL
           OR h.house_type_key IS NULL OR g.legal_status_key IS NULL"""),
]


def get_status(check, value):
    """value = None nghĩa là bảng rỗng nên không tính được: cũng là không đạt."""
    return "PASS" if value is not None and value <= check.limit else check.level


def run_checks(client, checks=CHECKS):
    results = []
    for check in checks:
        value = next(iter(client.query(check.sql).result())).value
        results.append((check, value, get_status(check, value)))
    return results


def summarize(results):
    statuses = [status for _, _, status in results]
    overall = next((s for s in ("FAIL", "WARN") if s in statuses), "PASS")
    counts = ", ".join(f"{statuses.count(s)} {s}" for s in ("PASS", "WARN", "FAIL"))
    return overall, counts


def build_report(results, checked_at):
    overall, counts = summarize(results)
    lines = [
        "# Data quality report", "",
        f"**{overall}** ({counts}), checked {checked_at:%Y-%m-%d %H:%M}", "",
        "Created by `python src/check_quality.py`. Do not edit by hand.", "",
        "| Status | Layer | Check | Value | Limit |",
        "| --- | --- | --- | ---: | ---: |",
    ]
    lines += [f"| {status} | {c.layer} | {c.name} | {value} | {c.limit} |"
              for c, value, status in results]
    return "\n".join(lines) + "\n"


def main():
    results = run_checks(get_client())
    for check, value, status in results:
        print(f"  {status:<5}{check.layer:<9}{check.name:<52}{value}")
    overall, counts = summarize(results)
    REPORT_PATH.write_text(build_report(results, datetime.now()), encoding="utf-8")
    print(f"Data quality: {overall} ({counts}). Report: {REPORT_PATH.as_posix()}")
    if overall == "FAIL":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
