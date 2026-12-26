"""Tạo prompt A (chỉ tin đăng), B (thêm giá trung vị) và D (thêm đủ số liệu giá, diện tích).

Xem thử prompt của một tin dev, không gọi API:
    python -m llm_eval.prompts 25891 B
"""
import sys

import pandas as pd

from llm_eval.build_testset import RAW_PATH, parse_length, prepare
from llm_eval.context import load_listings
from llm_eval.label_tool import price_in_million
from src.transform import parse_area

PROMPT_VERSION = "v2"  # tăng lên mỗi khi sửa prompt, để cache không dùng nhầm kết quả cũ
MIN_GROUP_SIZE = 30

# Không có ngưỡng nào của src/transform.py ở đây: nếu có, LLM chỉ chép lại bộ lọc
SYSTEM_INSTRUCTION = """\
You check the data quality of Vietnamese real estate listings from Hanoi, posted in 2019-2020.

Decide whether the PRICE or the AREA of the listing was most likely entered wrong, or is unrealistic for this kind of house.

Rules:
- Judge the values as written. If a price or area only makes sense after correcting a typo or a unit, it is an anomaly.
- Expensive, cheap, large or rare is not the same as wrong. If the value can plausibly be real, it is not an anomaly.
- Do not assume advantages that the listing does not mention, such as an exceptional location. An alley house (Nhà ngõ, hẻm) does not have street-front value just because its address names a well-known street.
- Only price and area count. Length and width are supporting evidence only. If they contradict the area, first check whether a unit or decimal mistake in the length or width explains it, such as centimetres typed as metres. If the area and price are reasonable on their own, it is not an anomaly, however strange the length or width looks.
- If only the floors or bedrooms look wrong, it is not an anomaly.
- Missing information is not evidence of an error.

Answer in JSON with these fields:
- reason: one or two short sentences in English that cite the numbers you relied on.
- is_anomaly: true or false.
- confidence: the probability, from 0 to 1, that your is_anomaly answer is correct."""

# reason đứng trước is_anomaly để mô hình nêu căn cứ rồi mới kết luận
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "is_anomaly": {"type": "boolean"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["reason", "is_anomaly", "confidence"],
}


def format_vnd(million):
    """Viết số tiền (triệu đồng) theo đơn vị dễ đọc bằng tiếng Anh."""
    if million >= 1000:
        return f"{million / 1000:,.2f} billion VND"
    if million >= 1:
        return f"{million:,.1f} million VND"
    return f"{million * 1e6:,.0f} VND"


def value_or_missing(value):
    return value if pd.notna(value) else "(missing)"


def listing_text(row):
    """Thông tin một tin đăng, kèm vài phép tính sẵn vì LLM dễ tính nhẩm sai."""
    price = price_in_million(row["Giá/m2"])
    area = parse_area(row["Diện tích"])
    lines = [
        "LISTING",
        f"Address: {row['Địa chỉ']}",
        f"House type: {row['Loại hình nhà ở']}",
        f"Legal status: {value_or_missing(row['Giấy tờ pháp lý'])}",
        f"Floors: {value_or_missing(row['Số tầng'])}",
        f"Bedrooms: {value_or_missing(row['Số phòng ngủ'])}",
        f"Area: {row['Diện tích']}",
        f"Length: {value_or_missing(row['Dài'])}",
        f"Width: {value_or_missing(row['Rộng'])}",
        f"Price per m2: {row['Giá/m2']}",
        "",
        "COMPUTED FROM THE LISTING",
        f"Price per m2: {format_vnd(price)}",
        f"Total price (price per m2 x area): {format_vnd(price * area)}",
    ]
    length, width = parse_length(row["Dài"]), parse_length(row["Rộng"])
    if length and width:
        lines.append(f"Length x width: {length * width:,.1f} m2")
    return "\n".join(lines)


def load_reference_prices(sample_ids):
    """Giá (triệu/m²) và diện tích (m²) của các tin NGOÀI tập dev và test."""
    raw = pd.read_csv(RAW_PATH)
    raw.index.name = "row_id"
    others = prepare(raw).drop(index=sample_ids, errors="ignore")
    others["price_million"] = others["price_vnd_m2"] / 1e6
    columns = ["Quận", "Loại hình nhà ở", "price_million", "area_m2"]
    return others[columns].dropna(subset=["price_million"])


def find_group(row, prices):
    """Nhóm hẹp nhất có ít nhất MIN_GROUP_SIZE tin. Trả về (tên phạm vi, các tin trong nhóm)."""
    same_district = prices["Quận"] == row["Quận"]
    same_type = prices["Loại hình nhà ở"] == row["Loại hình nhà ở"]
    scopes = [
        ("same district and house type", same_district & same_type),
        ("same district, all house types", same_district),
        ("same house type, all of Hanoi", same_type),
    ]
    for scope, mask in scopes:
        if mask.sum() >= MIN_GROUP_SIZE:
            return scope, prices[mask]
    return None, None


def find_reference(row, prices):
    """Trung vị giá cho prompt B."""
    scope, group = find_group(row, prices)
    if group is None:
        return None
    return {"scope": scope, "median": group["price_million"].median(), "n": len(group)}


def full_reference_text(row, prices):
    """Số liệu cho prompt D: cùng loại thông tin mà agent tra được, nhưng đưa sẵn trong một lần gọi."""
    scope, group = find_group(row, prices)
    if group is None:
        return "REFERENCE\nNo comparable listings available."
    price, area = group["price_million"], group["area_m2"]
    return (
        "REFERENCE\n"
        f"{len(group)} comparable listings ({scope})\n"
        f"Price per m2 (million VND): p10 {price.quantile(0.1):.1f}, "
        f"median {price.median():.1f}, p90 {price.quantile(0.9):.1f}\n"
        f"Area (m2): p1 {area.quantile(0.01):.1f}, "
        f"median {area.median():.1f}, p99 {area.quantile(0.99):.1f}\n"
        "The reference data may contain errors, and being far from the median "
        "does not prove that a value is wrong."
    )


def reference_text(reference):
    if reference is None:
        return "REFERENCE\nNo comparable listings available."
    return (
        "REFERENCE\n"
        f"Median price per m2 of {reference['n']} comparable listings "
        f"({reference['scope']}): {reference['median']:.1f} million VND"
    )


def build_prompt(row, variant, prices=None):
    """Các prompt giống hệt nhau, B và D chỉ thêm khối REFERENCE ở cuối."""
    if variant == "A":
        return listing_text(row)
    if variant == "B":
        return listing_text(row) + "\n\n" + reference_text(find_reference(row, prices))
    if variant == "D":
        return listing_text(row) + "\n\n" + full_reference_text(row, prices)
    raise ValueError(f"Không có prompt '{variant}'")


def main():
    if len(sys.argv) != 3 or not sys.argv[1].isdigit() or sys.argv[2] not in ("A", "B", "D"):
        sys.exit(__doc__)
    row_id, variant = int(sys.argv[1]), sys.argv[2]
    listings = load_listings()
    dev = listings[listings["split"] == "dev"]
    if row_id not in dev.index:
        sys.exit(f"Mã {row_id} không thuộc tập dev. Chỉ xem và chỉnh prompt trên tập dev.")
    prices = load_reference_prices(listings.index) if variant != "A" else None
    print("\n" + SYSTEM_INSTRUCTION + "\n\n" + "-" * 60 + "\n")
    print(build_prompt(dev.loc[row_id], variant, prices))


if __name__ == "__main__":
    main()
