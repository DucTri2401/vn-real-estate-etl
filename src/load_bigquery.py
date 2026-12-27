"""Nạp dữ liệu thô và dữ liệu sạch lên BigQuery.

    re_raw.listings          file Kaggle, giữ nguyên chữ
    re_staging.stg_listings  tin đã làm sạch, có mã hành chính
    re_staging.stg_rejected  tin bị loại, kèm lý do

Mỗi lần chạy thay toàn bộ bảng (WRITE_TRUNCATE): chạy lại không nhân đôi dữ liệu, và
sandbox không cho INSERT/UPDATE/DELETE.

Đăng nhập bằng `gcloud auth application-default login`. Không có file key nào trong repo.
"""
import io
import os

import pandas as pd
from dotenv import load_dotenv
from google.cloud import bigquery

from main import CLEAN_PATH, RAW_PATH, REJECTED_PATH

RAW_DATASET = "re_raw"
STAGING_DATASET = "re_staging"
NULL = r"\N"    # viết rõ ô trống, để không lẫn với chuỗi rỗng

RAW_COLUMNS = {
    "Ngày": "posted_date",
    "Địa chỉ": "address",
    "Quận": "district",
    "Huyện": "ward",
    "Loại hình nhà ở": "house_type",
    "Giấy tờ pháp lý": "legal_status",
    "Số tầng": "floors",
    "Số phòng ngủ": "bedrooms",
    "Diện tích": "area",
    "Dài": "length",
    "Rộng": "width",
    "Giá/m2": "price_per_m2",
}

RAW_SCHEMA = [("raw_row", "INT64", "REQUIRED")] + [
    (name, "STRING", "NULLABLE") for name in RAW_COLUMNS.values()
]
REJECTED_SCHEMA = [RAW_SCHEMA[0], ("reason", "STRING", "REQUIRED"), *RAW_SCHEMA[1:]]
CLEAN_SCHEMA = [
    ("raw_row", "INT64", "REQUIRED"),
    ("posted_date", "DATE", "NULLABLE"),
    ("address", "STRING", "REQUIRED"),
    ("district", "STRING", "REQUIRED"),
    ("ward", "STRING", "REQUIRED"),
    ("house_type", "STRING", "REQUIRED"),
    ("legal_status", "STRING", "REQUIRED"),
    ("floors", "INT64", "NULLABLE"),
    ("bedrooms", "INT64", "NULLABLE"),
    ("area_m2", "FLOAT64", "REQUIRED"),
    ("price_vnd_m2", "INT64", "REQUIRED"),
    ("district_code", "STRING", "NULLABLE"),
    ("ward_code", "STRING", "NULLABLE"),
    ("ward_match", "STRING", "REQUIRED"),
]


def read_tables():
    """Đọc 3 file CSV, trả về {tên bảng: (dữ liệu, schema)}."""
    raw = pd.read_csv(RAW_PATH, dtype=str).rename(columns=RAW_COLUMNS)
    raw.insert(0, "raw_row", raw.index)
    rejected = pd.read_csv(REJECTED_PATH, dtype=str).rename(columns=RAW_COLUMNS)
    clean = pd.read_csv(CLEAN_PATH, dtype={"district_code": str, "ward_code": str})
    return {
        f"{RAW_DATASET}.listings": (raw, RAW_SCHEMA),
        f"{STAGING_DATASET}.stg_listings": (clean, CLEAN_SCHEMA),
        f"{STAGING_DATASET}.stg_rejected": (rejected, REJECTED_SCHEMA),
    }


def to_csv_bytes(df, schema):
    """Chuyển bảng thành CSV đúng thứ tự cột của schema. Thiếu cột thì báo lỗi."""
    columns = [name for name, _, _ in schema]
    missing = [c for c in columns if c not in df]
    if missing:
        raise ValueError(f"Thiếu cột {missing}. Chạy lại `python src/main.py` trước.")
    out = df[columns].copy()
    for name, kind, _ in schema:
        if kind == "INT64":     # pandas lưu 95000000 thành 95000000.0, BigQuery không nhận
            out[name] = pd.to_numeric(out[name]).astype("Int64")
    return out.to_csv(index=False, na_rep=NULL, lineterminator="\n").encode("utf-8")


def load_table(client, table, df, schema):
    """Thay toàn bộ một bảng, rồi so số dòng trên BigQuery với số dòng đã gửi."""
    config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.CSV,
        schema=[bigquery.SchemaField(name, kind, mode=mode) for name, kind, mode in schema],
        skip_leading_rows=1,
        null_marker=NULL,
        allow_quoted_newlines=True,     # địa chỉ có thể chứa dấu xuống dòng
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )
    table_id = f"{client.project}.{table}"
    data = to_csv_bytes(df, schema)
    client.load_table_from_file(io.BytesIO(data), table_id, job_config=config).result()

    loaded = client.get_table(table_id).num_rows
    if loaded != len(df):
        raise RuntimeError(f"{table}: gửi {len(df)} dòng, BigQuery có {loaded}")
    print(f"  {table:<26}{loaded:>7} rows  {len(data) / 1e6:>5.1f} MB")


def get_client():
    load_dotenv()
    project = os.getenv("BQ_PROJECT")
    if not project:
        raise SystemExit("Thiếu BQ_PROJECT trong file .env")
    return bigquery.Client(project=project, location=os.getenv("BQ_LOCATION", "asia-southeast1"))


def main():
    client = get_client()
    tables = read_tables()

    raw, clean, rejected = (len(df) for df, _ in tables.values())
    if raw != clean + rejected:
        raise SystemExit(f"{raw} raw != {clean} clean + {rejected} rejected. "
                         "Chạy lại `python src/main.py` trước.")

    for name in (RAW_DATASET, STAGING_DATASET):
        dataset = bigquery.Dataset(f"{client.project}.{name}")
        dataset.location = client.location
        client.create_dataset(dataset, exists_ok=True)

    print(f"load_bigquery: project {client.project}, location {client.location}")
    for table, (df, schema) in tables.items():
        load_table(client, table, df, schema)
    print("BigQuery load finished.")


if __name__ == "__main__":
    main()
