"""Test các hàm làm sạch trong src/transform.py."""
import pandas as pd
import pytest

from src.transform import (
    filter_area_outliers,
    filter_price_outliers,
    parse_area,
    parse_count,
    parse_price,
    transform,
)


@pytest.mark.parametrize("raw, expected", [
    ("86,96 triệu/m²", 86_960_000),
    ("115.000.000 đ/m²", 115_000_000),
    ("1,2 tỷ/m²", None),
    ("abc", None),
    (None, None),
])
def test_parse_price(raw, expected):
    assert parse_price(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("46 m²", 46.0),
    ("  52 m²  ", 52.0),    # khoảng trắng thừa
    ("45.5 m²", 45.5),
    ("46 ha", None),        # đơn vị lạ
    ("46", None),           # thiếu đơn vị
    ("abc m²", None),
    (None, None),
])
def test_parse_area(raw, expected):
    assert parse_area(raw) == expected


@pytest.mark.parametrize("raw, max_value, expected", [
    ("4 phòng", None, 4),
    ("nhiều hơn 10 phòng", None, 11),
    ("Nhiều hơn 10", None, 11),
    ("5", None, 5),
    ("5.0", None, 5),
    ("45", 11, None),       # vượt giới hạn
    ("8", 11, 8),
    ("", None, None),
    (None, None, None),
])
def test_parse_count(raw, max_value, expected):
    assert parse_count(raw, max_value=max_value) == expected


def test_price_limit_depends_on_house_type():
    df = pd.DataFrame({
        "Loại hình nhà ở": ["Nhà ngõ, hẻm", "Nhà ngõ, hẻm", "Nhà ngõ, hẻm", "Nhà mặt phố, mặt tiền"],
        "price_vnd_m2": [5_000_000, 90_000_000, 500_000_000, 500_000_000],
    })
    assert filter_price_outliers(df)["price_vnd_m2"].tolist() == [90_000_000, 500_000_000]


def test_area_limits_are_inclusive():
    df = pd.DataFrame({"area_m2": [2, 10, 46, 1000, 111411]})
    assert filter_area_outliers(df)["area_m2"].tolist() == [10, 46, 1000]


def test_price_limits_are_inclusive():
    df = pd.DataFrame({
        "Loại hình nhà ở": ["Nhà ngõ, hẻm"] * 4,
        "price_vnd_m2": [9_999_999, 10_000_000, 300_000_000, 300_000_001],
    })
    assert filter_price_outliers(df)["price_vnd_m2"].tolist() == [10_000_000, 300_000_000]


def test_transform_end_to_end():
    raw = pd.DataFrame({
        "Ngày": ["2020-08-05"] * 4,
        "Địa chỉ": ["A", "A", "B", None],
        "Quận": ["Quận Ba Đình"] * 4,
        "Huyện": ["Phường Kim Mã"] * 4,
        "Loại hình nhà ở": ["Nhà ngõ, hẻm"] * 4,
        "Giấy tờ pháp lý": [None, None, "Đã có sổ", "Đã có sổ"],
        "Số tầng": ["4"] * 4,
        "Số phòng ngủ": ["3 phòng"] * 4,
        "Diện tích": ["46 m²"] * 4,
        "Giá/m2": ["86,96 triệu/m²", "86,96 triệu/m²", "1 đ/m²", "86,96 triệu/m²"],
    })
    # Dòng 2 trùng dòng 1, dòng 3 giá rác, dòng 4 thiếu địa chỉ
    out = transform(raw)
    assert len(out) == 1
    row = out.iloc[0]
    assert row["price_vnd_m2"] == 86_960_000
    assert row["area_m2"] == 46.0
    assert row["legal_status"] == "Không rõ"
