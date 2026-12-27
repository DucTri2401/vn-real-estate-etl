"""Dựng star schema re_mart từ re_staging, rồi kiểm tra fact không mất hay nhân đôi tin.

Mỗi file trong sql/bigquery/mart/ tạo một bảng, chạy theo thứ tự tên file:
dimension trước, fact sau vì fact lấy khóa từ dimension.
"""
from pathlib import Path

from google.cloud import bigquery

from load_bigquery import get_client

MART_DATASET = "re_mart"
SQL_DIR = Path("sql/bigquery/mart")

CHECK_SQL = """
SELECT
  (SELECT COUNT(*) FROM re_staging.stg_listings) AS staging_rows,
  COUNT(*) AS fact_rows,
  COUNT(DISTINCT f.raw_row) AS distinct_listings,
  COUNTIF(d.date_key IS NULL) AS missing_date,
  COUNTIF(l.location_key IS NULL) AS missing_location,
  COUNTIF(h.house_type_key IS NULL) AS missing_house_type,
  COUNTIF(g.legal_status_key IS NULL) AS missing_legal_status
FROM re_mart.fact_listing AS f
LEFT JOIN re_mart.dim_date         AS d ON d.date_key = f.date_key
LEFT JOIN re_mart.dim_location     AS l ON l.location_key = f.location_key
LEFT JOIN re_mart.dim_house_type   AS h ON h.house_type_key = f.house_type_key
LEFT JOIN re_mart.dim_legal_status AS g ON g.legal_status_key = f.legal_status_key
"""


def find_problems(result):
    """Nhận một dòng kết quả của CHECK_SQL, trả về danh sách lỗi (rỗng nếu đạt)."""
    problems = []
    for name in ("fact_rows", "distinct_listings"):
        if result[name] != result["staging_rows"]:
            problems.append(f"{name} = {result[name]}, staging = {result['staging_rows']}")
    for name, count in result.items():
        if name.startswith("missing_") and count:
            problems.append(f"{name} = {count}")
    return problems


def main():
    client = get_client()
    dataset = bigquery.Dataset(f"{client.project}.{MART_DATASET}")
    dataset.location = client.location
    client.create_dataset(dataset, exists_ok=True)

    print(f"build_mart: project {client.project}")
    for path in sorted(SQL_DIR.glob("*.sql")):
        client.query(path.read_text(encoding="utf-8")).result()
        table = path.stem.split("_", 1)[1]
        count = next(iter(client.query(f"SELECT COUNT(*) AS n FROM {MART_DATASET}.{table}").result()))
        print(f"  {table:<18}{count.n:>7} rows")

    result = dict(next(iter(client.query(CHECK_SQL).result())).items())
    problems = find_problems(result)
    if problems:
        raise SystemExit("Mart check FAILED: " + "; ".join(problems))
    print(f"Mart check passed: {result['fact_rows']} listings, no missing keys.")


if __name__ == "__main__":
    main()
