"""Tải danh mục hành chính (nguồn thứ hai) và trích các phường/xã của Hà Nội.

Chỉ cần chạy khi muốn tạo lại data/reference/hanoi_wards.csv:
    python src/fetch_admin_units.py
"""
import hashlib
import re
from pathlib import Path

import pandas as pd
import requests

# Ghim đúng một commit (bản v1.0.0). Các bản mới theo địa giới sau 1/7/2025, không còn cấp quận.
COMMIT = "6c8f1d6e77bd10d67cd203ad6a87f72e05287542"
URL = (
    "https://raw.githubusercontent.com/thanglequoc/vietnamese-provinces-database/"
    f"{COMMIT}/postgresql/ImportData_vn_units.sql"
)
SHA256 = "11f47287c54350700b928398e9c1074a77d0cb3f9528e99244418268a7df1e29"
OUT_PATH = Path("data/reference/hanoi_wards.csv")
HANOI_CODE = "01"

VALUE = r"(?:'(?:[^']|'')*'|NULL|\d+)"
ROW = re.compile(rf"\(({VALUE}(?:\s*,\s*{VALUE})*)\)")


def download():
    """Tải file và kiểm tra nội dung đúng như bản đã ghim."""
    response = requests.get(URL, timeout=60)
    response.raise_for_status()
    digest = hashlib.sha256(response.content).hexdigest()
    if digest != SHA256:
        raise ValueError(f"File nguồn đã thay đổi: sha256 = {digest}")
    return response.content.decode("utf-8")


def parse_table(sql, table):
    """Đọc mọi câu INSERT INTO <table> trong file SQL thành DataFrame."""
    rows, columns = [], None
    for block in re.findall(rf"INSERT INTO {table} \((.*?)\) VALUES(.*?);", sql, re.S):
        columns = [c.strip().strip('"') for c in block[0].split(",")]
        for match in ROW.finditer(block[1]):
            values = re.findall(VALUE, match.group(1))
            rows.append([
                None if v == "NULL" else v[1:-1].replace("''", "'") if v.startswith("'") else v
                for v in values
            ])
    return pd.DataFrame(rows, columns=columns)


def hanoi_wards(sql):
    """Ghép phường/xã với quận/huyện, chỉ giữ Hà Nội."""
    districts = parse_table(sql, "districts")
    wards = parse_table(sql, "wards")
    districts = districts[districts["province_code"] == HANOI_CODE]
    merged = wards.merge(
        districts, left_on="district_code", right_on="code",
        suffixes=("_ward", "_district"), validate="many_to_one",
    )
    return pd.DataFrame({
        "district_code": merged["code_district"],
        "district": merged["full_name_district"],
        "district_en": merged["full_name_en_district"],
        "ward_code": merged["code_ward"],
        "ward": merged["full_name_ward"],
        "ward_en": merged["full_name_en_ward"],
    }).sort_values("ward_code")


if __name__ == "__main__":
    result = hanoi_wards(download())
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUT_PATH, index=False, encoding="utf-8")
    print(f"Đã lưu {len(result)} phường/xã, {result['district_code'].nunique()} quận/huyện vào {OUT_PATH}")
