"""Giá và diện tích tham khảo theo quận và loại nhà, tính từ các tin NGOÀI tập dev và test."""
import pandas as pd

from llm_eval.build_testset import OUT_DIR, RAW_PATH, prepare

GROUP = ["Quận", "Loại hình nhà ở"]


def load_listings():
    """Đọc 230 tin đã lấy mẫu, giữ nguyên dạng chữ như dữ liệu gốc."""
    listings = pd.read_csv(OUT_DIR / "listings.csv", dtype=str, encoding="utf-8-sig")
    listings["row_id"] = listings["row_id"].astype(int)
    return listings.set_index("row_id")


def build_context(sample_ids):
    """Bảng tham khảo của từng nhóm quận + loại nhà: giá (triệu/m²), diện tích (m²), số tin."""
    raw = pd.read_csv(RAW_PATH)
    raw.index.name = "row_id"
    others = prepare(raw).drop(index=sample_ids, errors="ignore")
    keys = [others[c] for c in GROUP]
    price = (others["price_vnd_m2"] / 1e6).groupby(keys)
    area = others["area_m2"].groupby(keys)
    return pd.DataFrame({
        "p10": price.quantile(0.10),
        "median": price.median(),
        "p90": price.quantile(0.90),
        "n": price.count(),
        "area_p1": area.quantile(0.01),
        "area_median": area.median(),
        "area_p99": area.quantile(0.99),
    }).round(1)
