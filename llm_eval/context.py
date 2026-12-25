"""Giá tham khảo theo quận và loại nhà, tính từ các tin NGOÀI tập dev và test."""
import pandas as pd

from llm_eval.build_testset import OUT_DIR, RAW_PATH, prepare

GROUP = ["Quận", "Loại hình nhà ở"]


def load_listings():
    """Đọc 230 tin đã lấy mẫu, giữ nguyên dạng chữ như dữ liệu gốc."""
    listings = pd.read_csv(OUT_DIR / "listings.csv", dtype=str, encoding="utf-8-sig")
    listings["row_id"] = listings["row_id"].astype(int)
    return listings.set_index("row_id")


def build_price_context(sample_ids):
    """Trả về bảng p10, trung vị, p90 (triệu/m²) và số tin của từng nhóm quận + loại nhà."""
    raw = pd.read_csv(RAW_PATH)
    raw.index.name = "row_id"
    others = prepare(raw).drop(index=sample_ids, errors="ignore")
    price = (others["price_vnd_m2"] / 1e6).groupby([others[c] for c in GROUP])
    return pd.DataFrame({
        "p10": price.quantile(0.10),
        "median": price.median(),
        "p90": price.quantile(0.90),
        "n": price.count(),
    }).round(1)
