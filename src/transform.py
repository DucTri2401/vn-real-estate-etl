import pandas as pd

def parse_price(value):
    """Chuyển chuỗi giá (VD: '86,96 triệu/m²') thành số VNĐ/m². Trả về None nếu không hợp lệ."""
    if pd.isna(value):
        return None
    parts = str(value).split(maxsplit=1)
    if len(parts) != 2:
        return None
    number, unit = parts

    if unit == 'triệu/m²':
        number = number.replace(',', '.')
        multiplier = 1_000_000
    elif unit == "đ/m²":
        number = number.replace('.', '')
        multiplier = 1
    else:
        return None

    try:
        return round(float(number) * multiplier)
    except ValueError:
        return None


if __name__ == "__main__":
    assert parse_price('86,96 triệu/m²') == 86_960_000
    assert parse_price('115.000.000 đ/m²') == 115_000_000
    assert parse_price('1,2 tỷ/m²') is None
    assert parse_price('abv') is None
    assert parse_price(None) is None
    print("All tests passed.")