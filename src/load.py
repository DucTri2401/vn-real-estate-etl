import os

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text


def get_engine():
    """Tạo kết nối MySQL từ thông tin trong file .env."""
    load_dotenv()
    url = URL.create(
        "mysql+pymysql",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT")),
        database=os.getenv("DB_NAME"),
        query={"charset": "utf8mb4"},
    )
    return create_engine(url)


def load_lookup(engine, values, table, id_col, name_col):
    """Nạp một bảng danh mục, trả về bảng (id, tên) để tra cứu."""
    pd.DataFrame({name_col: sorted(values)}).to_sql(table, engine, if_exists="append", index=False)
    return pd.read_sql(f"SELECT {id_col}, {name_col} FROM {table}", engine)


def load(clean, engine):
    """Nạp dữ liệu sạch vào 5 bảng MySQL."""
    # 0. Xóa dữ liệu cũ (bảng con trước) để chạy lại được nhiều lần
    with engine.begin() as conn:
        for table in ["listings", "wards", "districts", "house_types", "legal_statuses"]:
            conn.execute(text(f"DELETE FROM {table}"))

    # 1. Các bảng danh mục
    (
        clean[["district", "district_code"]].drop_duplicates()
        .rename(columns={"district": "district_name"}).sort_values("district_name")
        .to_sql("districts", engine, if_exists="append", index=False)
    )
    districts = pd.read_sql("SELECT district_id, district_name FROM districts", engine)
    house_types = load_lookup(engine, clean["house_type"].unique(), "house_types", "house_type_id", "house_type_name")
    legal_statuses = load_lookup(engine, clean["legal_status"].unique(), "legal_statuses", "legal_status_id", "legal_status_name")

    # 2. Bảng wards: cần district_id, nhận diện bằng cặp (quận, phường)
    wards_df = (
        clean[["district", "ward", "ward_code", "ward_match"]].drop_duplicates()
        .merge(districts, left_on="district", right_on="district_name")
        .rename(columns={"ward": "ward_name"})[["ward_name", "district_id", "ward_code", "ward_match"]]
    )
    wards_df.to_sql("wards", engine, if_exists="append", index=False)
    wards = pd.read_sql("SELECT ward_id, ward_name, district_id FROM wards", engine)

    # 3. Bảng listings: thay tên bằng ID
    listings = (
        clean
        .merge(districts, left_on="district", right_on="district_name")
        .merge(wards, left_on=["ward", "district_id"], right_on=["ward_name", "district_id"])
        .merge(house_types, left_on="house_type", right_on="house_type_name")
        .merge(legal_statuses, left_on="legal_status", right_on="legal_status_name")
    )
    assert len(listings) == len(clean), f"Mất dòng khi ghép ID: {len(clean)} → {len(listings)}"

    cols = ["posted_date", "address", "ward_id", "house_type_id", "legal_status_id",
            "floors", "bedrooms", "area_m2", "price_vnd_m2"]
    listings[cols].to_sql("listings", engine, if_exists="append", index=False, chunksize=5000)

    print(f"load: {len(districts)} districts, {len(wards)} wards, "
          f"{len(house_types)} house types, {len(legal_statuses)} legal statuses, "
          f"{len(listings)} listings")


if __name__ == "__main__":
    clean = pd.read_csv(
        "data/clean/housing_clean.csv", parse_dates=["posted_date"],
        dtype={"district_code": str, "ward_code": str},  # giữ số 0 ở đầu mã
    )
    load(clean, get_engine())
