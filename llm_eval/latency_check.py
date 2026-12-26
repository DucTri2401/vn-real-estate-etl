"""Đo lại latency của prompt A và B trong cùng điều kiện, xen kẽ nhau, không dùng cache.

Cần thiết vì trên tập test A chạy bằng gói miễn phí, còn B, C, D chạy bằng gói trả phí.
Chỉ đo thời gian, không thay đổi kết quả dự đoán.

    python -m llm_eval.latency_check
"""
import pandas as pd

from llm_eval.context import load_listings
from llm_eval.llm_client import build_body, call_api
from llm_eval.prompts import build_prompt, load_reference_prices
from llm_eval.run_eval import RESULTS_DIR


def main():
    listings = load_listings()
    dev = listings[listings["split"] == "dev"]
    prices = load_reference_prices(listings.index)
    rows = []
    for i, (row_id, row) in enumerate(dev.iterrows()):
        order = ("A", "B") if i % 2 == 0 else ("B", "A")  # đổi thứ tự để không bên nào luôn chạy trước
        for variant in order:
            _, latency, attempts = call_api(build_body(build_prompt(row, variant, prices)))
            rows.append({"row_id": row_id, "variant": variant,
                         "latency_s": round(latency, 3), "attempts": attempts})
        print(f"{i + 1}/{len(dev)}")
    result = pd.DataFrame(rows)
    path = RESULTS_DIR / "latency_check.csv"
    result.to_csv(path, index=False, encoding="utf-8-sig")
    print(result.groupby("variant")["latency_s"].quantile([0.5, 0.95]).unstack().round(2))
    print(f"Đã lưu {path}")


if __name__ == "__main__":
    main()
