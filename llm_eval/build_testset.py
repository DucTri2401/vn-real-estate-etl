"""Phần 2: tạo tập dev (30 tin) và tập test (200 tin) bằng lấy mẫu phân tầng.

Chạy từ thư mục gốc của repo:  python -m llm_eval.build_testset
"""
import sys
from pathlib import Path

import pandas as pd

from src.transform import (
    MAX_PRICE_M2,
    MIN_PRICE_M2,
    filter_area_outliers,
    filter_price_outliers,
    parse_area,
    parse_price,
)

RAW_PATH = Path("data/raw/VN_housing_dataset.csv")
OUT_DIR = Path("llm_eval/data")
SEED = 42

# Tên tầng: (số tin test, số tin dev)
STRATA = {
    "flag_price_low": (25, 4),
    "flag_price_high": (35, 5),
    "flag_area": (15, 2),
    "pass_near_limit": (35, 5),
    "pass_size_mismatch": (20, 3),
    "pass_other": (70, 11),
}

# Các cột gốc mà người gán nhãn và LLM được xem
LISTING_COLUMNS = [
    "Ngày", "Địa chỉ", "Quận", "Huyện", "Loại hình nhà ở", "Giấy tờ pháp lý",
    "Số tầng", "Số phòng ngủ", "Diện tích", "Dài", "Rộng", "Giá/m2",
]
REQUIRED_COLUMNS = ["Địa chỉ", "Huyện", "Loại hình nhà ở", "Diện tích", "Giá/m2"]
# Không xét Ngày, Dài, Rộng: cùng một tin đăng lại hôm khác vẫn là tin trùng
DUPLICATE_KEY = [c for c in LISTING_COLUMNS if c not in ("Ngày", "Dài", "Rộng")]


def parse_length(value):
    """'12.75 m' -> 12.75. Trả về None nếu trống hoặc không hợp lệ."""
    if pd.isna(value):
        return None
    try:
        return float(str(value).split()[0].replace(",", "."))
    except (ValueError, IndexError):
        return None


def prepare(raw):
    """Bỏ tin thiếu dữ liệu và tin trùng, thêm các cột dạng số."""
    df = raw.dropna(subset=REQUIRED_COLUMNS)
    print(f"Bỏ {len(raw) - len(df)} tin thiếu dữ liệu bắt buộc")
    before = len(df)
    df = df.drop_duplicates(subset=DUPLICATE_KEY).copy()
    print(f"Bỏ {before - len(df)} tin trùng, còn {len(df)} tin")

    df["price_vnd_m2"] = pd.to_numeric(df["Giá/m2"].apply(parse_price))
    df["area_m2"] = pd.to_numeric(df["Diện tích"].apply(parse_area))
    df["length_m"] = pd.to_numeric(df["Dài"].apply(parse_length))
    df["width_m"] = pd.to_numeric(df["Rộng"].apply(parse_length))
    return df


def assign_strata(df):
    """Gắn mỗi tin vào đúng một tầng, dùng lại bộ lọc của src/transform.py."""
    df = df.copy()
    price_flag = ~df.index.isin(filter_price_outliers(df).index)
    area_flag = ~df.index.isin(filter_area_outliers(df).index)
    df["rule_flag"] = price_flag | area_flag

    price = df["price_vnd_m2"]
    max_price = df["Loại hình nhà ở"].map(MAX_PRICE_M2)
    near_limit = (price < 1.5 * MIN_PRICE_M2) | (price > 0.75 * max_price)
    size_ratio = df["length_m"] * df["width_m"] / df["area_m2"]
    size_mismatch = (size_ratio < 0.5) | (size_ratio > 2)

    # Gán từ ưu tiên thấp đến cao: dòng sau ghi đè dòng trước
    df["stratum"] = "pass_other"
    df.loc[near_limit, "stratum"] = "pass_near_limit"
    df.loc[size_mismatch, "stratum"] = "pass_size_mismatch"
    df.loc[area_flag, "stratum"] = "flag_area"
    df.loc[price_flag, "stratum"] = "flag_price_high"  # gồm cả đơn vị tỷ/m²
    df.loc[price_flag & (price < MIN_PRICE_M2), "stratum"] = "flag_price_low"
    return df


def sample_strata(df):
    """Lấy mẫu từng tầng, chia test/dev, tính trọng số để suy ra toàn bộ dữ liệu."""
    parts = []
    for name, (n_test, n_dev) in STRATA.items():
        group = df[df["stratum"] == name]
        need = n_test + n_dev
        if len(group) < need:
            sys.exit(f"Tầng {name} chỉ có {len(group)} tin, cần {need}. Hãy giảm số trong STRATA.")
        picked = group.sample(n=need, random_state=SEED)
        picked["split"] = ["test"] * n_test + ["dev"] * n_dev
        # Mỗi tin test đại diện cho bao nhiêu tin ngoài thực tế
        picked["weight"] = (len(group) - n_dev) / n_test
        picked.loc[picked["split"] == "dev", "weight"] = float("nan")
        parts.append(picked)
        print(f"{name:<20} có {len(group):>6} tin -> test {n_test}, dev {n_dev}")
    # Xáo trộn để thứ tự không làm lộ tầng
    return pd.concat(parts).sample(frac=1, random_state=SEED)


def main():
    if (OUT_DIR / "sample_key.csv").exists():
        sys.exit("Tập test đã tồn tại. Xóa file trong llm_eval/data nếu thật sự muốn tạo lại.")

    raw = pd.read_csv(RAW_PATH)
    raw.index.name = "row_id"  # vị trí dòng trong CSV gốc, dùng làm mã tin
    df = assign_strata(prepare(raw))
    sample = sample_strata(df)

    assert sample.index.is_unique
    assert sample["split"].value_counts().to_dict() == {"test": 200, "dev": 30}
    assert not sample.duplicated(subset=DUPLICATE_KEY).any()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # utf-8-sig để Excel hiển thị đúng tiếng Việt
    sample[["split"] + LISTING_COLUMNS].to_csv(OUT_DIR / "listings.csv", encoding="utf-8-sig")
    sample[["split", "stratum", "rule_flag", "weight"]].to_csv(
        OUT_DIR / "sample_key.csv", encoding="utf-8-sig"
    )
    print(f"Đã lưu {len(sample)} tin vào {OUT_DIR}")


if __name__ == "__main__":
    main()
