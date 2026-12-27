"""Gắn mã hành chính chính thức vào tin đăng, theo cặp (quận, phường).

Kết quả của mỗi tin nằm ở cột ward_match:
    exact      tên khớp với danh mục
    merged     phường đã sáp nhập, dùng mã của phường mới (xem ward_changes.csv)
    unmatched  không khớp: vẫn giữ tin, mã phường để trống
"""
import unicodedata

import pandas as pd

WARDS_PATH = "data/reference/hanoi_wards.csv"
CHANGES_PATH = "data/reference/ward_changes.csv"


def normalize_name(name):
    """Đưa về cùng dạng Unicode và bỏ khoảng trắng thừa.

    'Đ' hay 'ạ' có thể được lưu bằng nhiều dãy ký tự khác nhau: nhìn giống nhau nhưng so sánh lại khác.
    """
    return " ".join(unicodedata.normalize("NFC", str(name)).split())


def read_reference(path):
    # dtype=str để giữ số 0 ở đầu mã, ví dụ '00241'
    df = pd.read_csv(path, dtype=str)
    for col in ("district", "ward", "current_ward"):
        if col in df:
            df[col] = df[col].map(normalize_name)
    return df


def build_lookup(wards, changes):
    """Bảng tra cứu: mỗi cặp (quận, phường) có đúng một mã phường và cách khớp."""
    exact = wards[["district", "ward", "ward_code"]].assign(ward_match="exact")
    merged = changes.merge(
        exact.drop(columns="ward_match"),
        left_on=["district", "current_ward"], right_on=["district", "ward"],
        suffixes=("", "_new"), how="left", validate="many_to_one",
    )
    missing = merged[merged["ward_code"].isna()]
    if not missing.empty:
        raise ValueError(f"current_ward không có trong danh mục: {missing['current_ward'].tolist()}")
    lookup = pd.concat([
        exact, merged[["district", "ward", "ward_code"]].assign(ward_match="merged"),
    ])
    duplicated = lookup[lookup.duplicated(["district", "ward"])]
    if not duplicated.empty:
        raise ValueError(f"Phường bị khai báo hai lần: {duplicated['ward'].tolist()}")
    return lookup


def add_admin_codes(clean, wards, changes):
    """Thêm district_code, ward_code, ward_match. Không làm mất hay nhân đôi dòng nào."""
    out = clean.copy()
    out["district"] = out["district"].map(normalize_name)
    out["ward"] = out["ward"].map(normalize_name)

    districts = wards[["district", "district_code"]].drop_duplicates()
    out = out.merge(districts, on="district", how="left", validate="many_to_one")
    out = out.merge(
        build_lookup(wards, changes), on=["district", "ward"], how="left", validate="many_to_one"
    )
    out["ward_match"] = out["ward_match"].fillna("unmatched")
    assert len(out) == len(clean), f"Số dòng thay đổi: {len(clean)} -> {len(out)}"
    return out


def print_match_report(enriched):
    pairs = enriched.drop_duplicates(["district", "ward"])
    print("admin_units: match result (listings / wards)")
    for status in ("exact", "merged", "unmatched"):
        print(f"  {status:<10} {(enriched['ward_match'] == status).sum():>6} / "
              f"{(pairs['ward_match'] == status).sum()}")
    unmatched = enriched[enriched["ward_match"] == "unmatched"]
    if not unmatched.empty:
        print("  unmatched wards, most listings first:")
        print(unmatched.groupby(["district", "ward"]).size()
              .sort_values(ascending=False).head(20).to_string())
    print(f"  listings without district_code: {enriched['district_code'].isna().sum()}")


def enrich(clean):
    enriched = add_admin_codes(clean, read_reference(WARDS_PATH), read_reference(CHANGES_PATH))
    print_match_report(enriched)
    return enriched
