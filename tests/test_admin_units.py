"""Test việc gắn mã hành chính vào tin đăng."""
import unicodedata

import pandas as pd
import pytest

from src.admin_units import (
    CHANGES_PATH,
    WARDS_PATH,
    add_admin_codes,
    build_lookup,
    normalize_name,
    read_reference,
)
from src.fetch_admin_units import parse_table

WARDS = pd.DataFrame({
    "district_code": ["007", "007", "001"],
    "district": ["Quận Hai Bà Trưng", "Quận Hai Bà Trưng", "Quận Ba Đình"],
    "ward_code": ["00241", "00247", "00016"],
    "ward": ["Phường Nguyễn Du", "Phường Phạm Đình Hổ", "Phường Kim Mã"],
})
CHANGES = pd.DataFrame({
    "district": ["Quận Hai Bà Trưng"], "ward": ["Phường Bùi Thị Xuân"],
    "current_ward": ["Phường Nguyễn Du"],
})


def match(district, ward):
    clean = pd.DataFrame({"district": [district], "ward": [ward]})
    return add_admin_codes(clean, WARDS, CHANGES).iloc[0]


def test_exact_match():
    row = match("Quận Ba Đình", "Phường Kim Mã")
    assert (row["district_code"], row["ward_code"], row["ward_match"]) == ("001", "00016", "exact")


def test_merged_ward_gets_the_code_of_the_new_ward():
    row = match("Quận Hai Bà Trưng", "Phường Bùi Thị Xuân")
    assert (row["ward_code"], row["ward_match"]) == ("00241", "merged")
    assert row["ward"] == "Phường Bùi Thị Xuân"  # tên gốc trong tin đăng không bị sửa


def test_unmatched_ward_is_kept_with_empty_code():
    row = match("Quận Ba Đình", "Phường Không Có")
    assert row["district_code"] == "001"
    assert pd.isna(row["ward_code"])
    assert row["ward_match"] == "unmatched"


def test_ward_name_alone_is_not_enough():
    # Phường Kim Mã thuộc Ba Đình, không thuộc Hai Bà Trưng
    assert match("Quận Hai Bà Trưng", "Phường Kim Mã")["ward_match"] == "unmatched"


def test_decomposed_unicode_still_matches():
    decomposed = unicodedata.normalize("NFD", "Phường Kim Mã")
    assert decomposed != "Phường Kim Mã"
    assert match("Quận Ba Đình", decomposed)["ward_match"] == "exact"


def test_row_count_is_unchanged():
    clean = pd.DataFrame({
        "district": ["Quận Ba Đình"] * 3, "ward": ["Phường Kim Mã", "Phường Kim Mã", "Phường X"],
    })
    assert len(add_admin_codes(clean, WARDS, CHANGES)) == 3


def test_change_pointing_to_unknown_ward_is_rejected():
    with pytest.raises(ValueError, match="không có trong danh mục"):
        build_lookup(WARDS, CHANGES.assign(current_ward="Phường Sai Tên"))


def test_ward_declared_twice_is_rejected():
    with pytest.raises(ValueError, match="hai lần"):
        build_lookup(WARDS, CHANGES.assign(ward="Phường Phạm Đình Hổ"))


def test_parse_table_handles_quotes_and_null():
    sql = """INSERT INTO wards (code,"name",name_en) VALUES
     ('00001','Phúc Xá','Phuc Xa'),
     ('00002','M''Drắk',NULL);"""
    result = parse_table(sql, "wards")
    assert result["code"].tolist() == ["00001", "00002"]
    assert result["name"].tolist() == ["Phúc Xá", "M'Drắk"]
    assert pd.isna(result["name_en"].iloc[1])


def test_reference_files_are_consistent():
    wards = read_reference(WARDS_PATH)
    assert len(wards) == 579
    assert wards["district_code"].nunique() == 30
    assert wards["ward_code"].is_unique
    assert wards["ward_code"].str.fullmatch(r"\d{5}").all()
    build_lookup(wards, read_reference(CHANGES_PATH))
