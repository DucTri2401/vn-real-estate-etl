import re

import pandas as pd
import pytest

from llm_eval.prompts import SYSTEM_INSTRUCTION, build_prompt, find_reference

ROW = pd.Series({
    "Địa chỉ": "Đường Mẫu, Quận Một, Hà Nội", "Quận": "Quận Một",
    "Loại hình nhà ở": "Nhà ngõ, hẻm", "Giấy tờ pháp lý": None,
    "Số tầng": "4", "Số phòng ngủ": "3 phòng", "Diện tích": "40 m²",
    "Dài": "10 m", "Rộng": "4 m", "Giá/m2": "75.000 đ/m²",
})


def make_prices(same_group, same_district, same_type):
    """Tạo bảng giá với số tin cho trước ở mỗi mức; mỗi mức có một giá riêng."""
    rows = [("Quận Một", "Nhà ngõ, hẻm", 80.0)] * same_group
    rows += [("Quận Một", "Nhà biệt thự", 150.0)] * same_district
    rows += [("Quận Hai", "Nhà ngõ, hẻm", 60.0)] * same_type
    prices = pd.DataFrame(rows, columns=["Quận", "Loại hình nhà ở", "price_million"])
    return prices.assign(area_m2=50.0)


def test_prompt_b_is_prompt_a_plus_reference():
    prices = make_prices(30, 0, 0)
    prompt_a = build_prompt(ROW, "A")
    prompt_b = build_prompt(ROW, "B", prices)
    assert prompt_b.startswith(prompt_a)
    assert "REFERENCE" not in prompt_a
    assert "80.0 million VND" in prompt_b


def test_prompt_d_adds_price_and_area_reference():
    prompt = build_prompt(ROW, "D", make_prices(30, 0, 0))
    assert prompt.startswith(build_prompt(ROW, "A"))
    assert "p10 80.0, median 80.0, p90 80.0" in prompt
    assert "p1 50.0, median 50.0, p99 50.0" in prompt


def test_computed_values_and_missing_field():
    prompt = build_prompt(ROW, "A")
    assert "Total price (price per m2 x area): 3.0 million VND" in prompt
    assert "Length x width: 40.0 m2" in prompt
    assert "Legal status: (missing)" in prompt


@pytest.mark.parametrize("counts, scope, median", [
    ((30, 0, 0), "same district and house type", 80.0),
    ((5, 40, 0), "same district, all house types", 150.0),
    ((5, 0, 40), "same house type, all of Hanoi", 60.0),
])
def test_small_groups_fall_back_to_wider_scope(counts, scope, median):
    reference = find_reference(ROW, make_prices(*counts))
    assert reference["scope"] == scope
    assert reference["median"] == median


def test_no_reference_when_every_group_is_small():
    assert find_reference(ROW, make_prices(5, 5, 5)) is None


def test_rule_thresholds_do_not_leak():
    numbers = {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*\.?\d*", SYSTEM_INSTRUCTION)}
    assert not numbers & {10, 300, 400, 500, 1000}
