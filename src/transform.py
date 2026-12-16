import pandas as pd

def parse_price(value):
    """Chuyển chuỗi giá (VD: '86,96 triệu/m²') thành số VNĐ/m². Trả về None nếu không hợp lệ."""
    if pd.isna(value):
        return None
    parts = str(value).strip().split(maxsplit=1)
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

MIN_PRICE_M2 = 10_000_000
MAX_PRICE_M2 = {
    "Nhà ngõ, hẻm": 300_000_000,
    "Nhà phố liền kề": 400_000_000,
    "Nhà biệt thự": 500_000_000,
    "Nhà mặt phố, mặt tiền": 1_000_000_000,
}


def filter_price_outliers(df, price_col="price_vnd_m2", type_col="Loại hình nhà ở"):
    """Giữ các dòng có giá/m² nằm trong ngưỡng hợp lý theo từng loại nhà."""
    max_allowed = df[type_col].map(MAX_PRICE_M2)
    is_valid = (df[price_col] >= MIN_PRICE_M2) & (df[price_col] <= max_allowed)
    print(f"filter_price_outliers: kept {is_valid.sum()}, removed {(~is_valid).sum()}")
    return df[is_valid].copy()

def parse_area(value):
    """Chuyển chuỗi diện tích (VD: '46 m²') thành số m². Trả về None nếu không hợp lệ."""
    if pd.isna(value):
        return None
    parts = str(value).strip().split(maxsplit=1)
    if len(parts) != 2 or parts[1] != "m²":
        return None
    number = parts[0]
    number = number
    try:
        return float(number)
    except ValueError:
        return None

MIN_AREA_M2 = 10
MAX_AREA_M2 = 1000


def filter_area_outliers(df, area_col="area_m2"):
    """Giữ các dòng có diện tích nằm trong ngưỡng hợp lý."""
    is_valid = df[area_col].between(MIN_AREA_M2, MAX_AREA_M2)
    print(f"filter_area_outliers: kept {is_valid.sum()}, removed {(~is_valid).sum()}")
    return df[is_valid].copy()

OVER_10 = 11  # quy ước: "nhiều hơn 10" được mã hóa thành 11


def parse_count(value, max_value=None):
    """Tách số nguyên từ chuỗi như '4 phòng', '5', 'Nhiều hơn 10'.
    Trả về None nếu không hợp lệ hoặc lớn hơn max_value."""
    if pd.isna(value):
        return None
    text = str(value).strip().lower()
    if text.startswith("nhiều hơn"):
        n = OVER_10
    else:
        try:
            n = int(float(text.split()[0]))
        except (ValueError, IndexError):
            return None
    if max_value is not None and n > max_value:
        return None
    return n

COLUMN_NAMES = {
    "Ngày": "posted_date",
    "Địa chỉ": "address",
    "Quận": "district",
    "Huyện": "ward",
    "Loại hình nhà ở": "house_type",
    "Giấy tờ pháp lý": "legal_status",
}
FINAL_COLUMNS = list(COLUMN_NAMES.values()) + ["floors", "bedrooms", "area_m2", "price_vnd_m2"]


def transform(df):
    """Làm sạch toàn bộ dữ liệu thô, trả về bảng sạch sẵn sàng nạp vào database."""
    print(f"transform: input {len(df)} rows")
    out = df.copy()

    # 1. Chuyển các cột dạng chữ sang số
    out["price_vnd_m2"] = out["Giá/m2"].apply(parse_price)
    out["area_m2"] = out["Diện tích"].apply(parse_area)
    out["bedrooms"] = out["Số phòng ngủ"].apply(parse_count).astype("Int64")
    out["floors"] = out["Số tầng"].apply(parse_count, max_value=11).astype("Int64")
    out["Ngày"] = pd.to_datetime(out["Ngày"], errors="coerce")

    # 2. Xử lý ô trống
    out["Giấy tờ pháp lý"] = out["Giấy tờ pháp lý"].fillna("Không rõ")
    before = len(out)
    out = out.dropna(subset=["Địa chỉ", "Huyện"])
    print(f"transform: removed {before - len(out)} rows missing address/ward")

    # 3. Đổi tên cột sang tiếng Anh, không dấu
    out = out.rename(columns=COLUMN_NAMES)

    # 4. Lọc giá trị bất thường
    out = filter_price_outliers(out, type_col="house_type")
    out = filter_area_outliers(out)

    # 5. Giữ cột cần thiết, bỏ dòng trùng lặp
    out = out[FINAL_COLUMNS]
    before = len(out)
    out = out.drop_duplicates()
    print(f"transform: removed {before - len(out)} duplicates")

    print(f"transform: output {len(out)} rows")
    return out

if __name__ == "__main__":
    assert parse_price("86,96 triệu/m²") == 86_960_000
    assert parse_price("115.000.000 đ/m²") == 115_000_000
    assert parse_price("1,2 tỷ/m²") is None
    assert parse_price("abc") is None
    assert parse_price(None) is None

    test_df = pd.DataFrame({
        "Loại hình nhà ở": ["Nhà ngõ, hẻm", "Nhà ngõ, hẻm", "Nhà ngõ, hẻm", "Nhà mặt phố, mặt tiền"],
        "price_vnd_m2":    [5_000_000,      90_000_000,     500_000_000,    500_000_000],
    })

    result = filter_price_outliers(test_df)
    assert len(result) == 2
    assert sorted(result["price_vnd_m2"]) == [90_000_000, 500_000_000]

    # parse_area
    assert parse_area("46 m²") == 46.0                 # trường hợp bình thường
    assert parse_area("  52 m²  ") == 52.0             # có khoảng trắng thừa
    assert parse_area("45.5 m²") == 45.5               # CHỈ GIỮ nếu dấu chấm là phần thập phân
    assert parse_area("46 ha") is None                 # đơn vị lạ
    assert parse_area("46") is None                    # thiếu đơn vị
    assert parse_area("abc m²") is None                # phần số không hợp lệ
    assert parse_area(None) is None                    # ô trống

    # filter_area_outliers
    area_df = pd.DataFrame({"area_m2": [2, 10, 46, 1000, 111411]})
    result = filter_area_outliers(area_df)
    assert sorted(result["area_m2"]) == [10, 46, 1000]

    # parse_count
    assert parse_count("4 phòng") == 4
    assert parse_count("nhiều hơn 10 phòng") == 11
    assert parse_count("Nhiều hơn 10") == 11          # viết hoa
    assert parse_count("5") == 5
    assert parse_count("5.0") == 5
    assert parse_count("45", max_value=11) is None    # vượt giới hạn
    assert parse_count("8", max_value=11) == 8        # trong giới hạn
    assert parse_count("") is None                    # chuỗi rỗng
    assert parse_count(None) is None

    # transform (end-to-end trên dữ liệu nhỏ)
    raw_df = pd.DataFrame({
        "Ngày":            ["2020-08-05"] * 4,
        "Địa chỉ":         ["A", "A", "B", None],
        "Quận":            ["Quận Ba Đình"] * 4,
        "Huyện":           ["Phường Kim Mã"] * 4,
        "Loại hình nhà ở": ["Nhà ngõ, hẻm"] * 4,
        "Giấy tờ pháp lý": [None, None, "Đã có sổ", "Đã có sổ"],
        "Số tầng":         ["4"] * 4,
        "Số phòng ngủ":    ["3 phòng"] * 4,
        "Diện tích":       ["46 m²"] * 4,
        "Giá/m2":          ["86,96 triệu/m²", "86,96 triệu/m²", "1 đ/m²", "86,96 triệu/m²"],
    })
    out = transform(raw_df)
    assert len(out) == 1
    row = out.iloc[0]
    assert row["price_vnd_m2"] == 86_960_000
    assert row["area_m2"] == 46.0
    assert row["legal_status"] == "Không rõ"
    print("All tests passed!")