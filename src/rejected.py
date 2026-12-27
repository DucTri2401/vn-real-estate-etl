"""Ghi lại các dòng bị loại khi làm sạch, kèm lý do.

Quy tắc lọc vẫn nằm ở transform.py. File này chỉ giải thích kết quả của nó:
nếu hai bên không khớp nhau, chương trình báo lỗi thay vì ghi sai lý do.
"""
import pandas as pd

from transform import (
    COLUMN_NAMES,
    FINAL_COLUMNS,
    MAX_AREA_M2,
    MAX_PRICE_M2,
    MIN_AREA_M2,
    MIN_PRICE_M2,
    parse_area,
    parse_count,
    parse_price,
)


def explain(raw):
    """Trả về lý do loại đầu tiên của từng dòng thô, None nếu dòng được giữ."""
    price = raw["Giá/m2"].apply(parse_price).astype("float64")
    area = raw["Diện tích"].apply(parse_area).astype("float64")
    house_type = raw["Loại hình nhà ở"]

    # Cùng thứ tự với transform(): dòng dính nhiều lỗi thì tính cho lỗi đầu tiên.
    rules = [
        ("missing_address_or_ward", raw["Địa chỉ"].isna() | raw["Huyện"].isna()),
        ("missing_price", raw["Giá/m2"].isna()),
        ("unreadable_price", price.isna()),               # VD: đơn vị 'tỷ/m²'
        ("missing_house_type", house_type.isna()),
        ("unknown_house_type", ~house_type.isin(list(MAX_PRICE_M2))),
        ("price_too_low", price < MIN_PRICE_M2),
        ("price_too_high", price > house_type.map(MAX_PRICE_M2).astype("float64")),
        ("missing_or_unreadable_area", area.isna()),
        ("area_out_of_range", ~area.between(MIN_AREA_M2, MAX_AREA_M2)),
    ]
    reason = pd.Series(None, index=raw.index, dtype="object")
    for name, failed in rules:
        reason[reason.isna() & failed] = name

    # Trùng lặp: so trên giá trị đã làm sạch, chỉ giữa các dòng qua được mọi quy tắc.
    tidy = raw.rename(columns=COLUMN_NAMES).assign(
        posted_date=pd.to_datetime(raw["Ngày"], errors="coerce"),
        legal_status=raw["Giấy tờ pháp lý"].fillna("Không rõ"),
        floors=raw["Số tầng"].apply(parse_count, max_value=11).astype("Int64"),
        bedrooms=raw["Số phòng ngủ"].apply(parse_count).astype("Int64"),
        area_m2=area,
        price_vnd_m2=price,
    )
    passed = tidy.loc[reason.isna(), FINAL_COLUMNS]
    reason[passed.index[passed.duplicated()]] = "duplicate"
    return reason


def find_rejected(raw, clean):
    """Trả về các dòng thô không có trong clean, thêm cột raw_row và reason.

    clean phải là kết quả trực tiếp của transform(raw), vì cần index gốc.
    """
    reason = explain(raw)
    dropped = ~raw.index.isin(clean.index)
    disagree = int((dropped != reason.notna()).sum())
    if disagree:
        raise ValueError(
            f"{disagree} rows: rejected.py and transform.py disagree. "
            "Did a cleaning rule change in only one of them?"
        )
    out = raw[dropped].copy()
    out.insert(0, "raw_row", out.index)
    out.insert(1, "reason", reason[dropped])
    return out


def print_rejected_report(raw, clean, rejected):
    print(f"rejected: {len(raw)} raw = {len(clean)} kept + {len(rejected)} rejected")
    for name, count in rejected["reason"].value_counts().items():
        print(f"  {name:<27}{count:>6}")
