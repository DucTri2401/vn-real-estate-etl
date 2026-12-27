"""Test phần giải thích lý do loại trong src/rejected.py."""
import pandas as pd
import pytest

from src.rejected import explain, find_rejected
from src.transform import transform

GOOD = {
    "Ngày": "2020-08-05", "Địa chỉ": "Đường A", "Quận": "Quận Cầu Giấy",
    "Huyện": "Phường Dịch Vọng", "Loại hình nhà ở": "Nhà ngõ, hẻm",
    "Giấy tờ pháp lý": "Đã có sổ", "Số tầng": "4", "Số phòng ngủ": "3 phòng",
    "Diện tích": "40 m²", "Giá/m2": "90 triệu/m²",
}


def make_raw(*changes):
    """Mỗi phần tử là các ô khác với dòng chuẩn. Địa chỉ khác nhau để không trùng."""
    return pd.DataFrame([{**GOOD, "Địa chỉ": f"Đường {i}", **c} for i, c in enumerate(changes)])


@pytest.mark.parametrize("change, expected", [
    ({"Địa chỉ": None}, "missing_address_or_ward"),
    ({"Huyện": None}, "missing_address_or_ward"),
    ({"Giá/m2": None}, "missing_price"),
    ({"Giá/m2": "1,2 tỷ/m²"}, "unreadable_price"),
    ({"Loại hình nhà ở": None}, "missing_house_type"),
    ({"Loại hình nhà ở": "Căn hộ"}, "unknown_house_type"),
    ({"Giá/m2": "9,9 triệu/m²"}, "price_too_low"),
    ({"Giá/m2": "301 triệu/m²"}, "price_too_high"),
    ({"Diện tích": None}, "missing_or_unreadable_area"),
    ({"Diện tích": "9 m²"}, "area_out_of_range"),
])
def test_each_rule_has_its_reason(change, expected):
    raw = make_raw({}, change)
    rejected = find_rejected(raw, transform(raw))
    assert rejected["raw_row"].tolist() == [1]
    assert rejected["reason"].tolist() == [expected]


def test_first_failed_rule_wins():
    raw = make_raw({"Huyện": None, "Giá/m2": None, "Diện tích": "1 m²"})
    assert explain(raw).tolist() == ["missing_address_or_ward"]


def test_duplicate_is_found_after_cleaning():
    # Viết khác nhau nhưng cùng giá trị: 90 triệu = 90.000.000 đ
    raw = make_raw({"Địa chỉ": "X"}, {"Địa chỉ": "X", "Giá/m2": "90.000.000 đ/m²"})
    rejected = find_rejected(raw, transform(raw))
    assert rejected["raw_row"].tolist() == [1]
    assert rejected["reason"].tolist() == ["duplicate"]


def test_kept_plus_rejected_equals_raw():
    raw = make_raw({}, {"Giá/m2": None}, {}, {"Diện tích": "5000 m²"})
    clean = transform(raw)
    rejected = find_rejected(raw, clean)
    assert sorted([*clean.index, *rejected["raw_row"]]) == list(raw.index)


def test_error_when_the_two_files_disagree():
    raw = make_raw({}, {})
    clean = transform(raw).iloc[:1]     # giả lập: transform có thêm một quy tắc mới
    with pytest.raises(ValueError, match="disagree"):
        find_rejected(raw, clean)
