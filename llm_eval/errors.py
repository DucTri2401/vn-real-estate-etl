"""Phần 7: gom các tin mà ít nhất một cách trả lời khác nhãn người gán, để phân tích lỗi.

    python -m llm_eval.errors
"""
import pandas as pd

from llm_eval.context import load_listings
from llm_eval.report import collect_methods, load_truth
from llm_eval.run_eval import RESULTS_DIR

SHOW = ["Địa chỉ", "Loại hình nhà ở", "Diện tích", "Dài", "Rộng", "Giá/m2"]


def main():
    truth = load_truth("test")
    flags, llm, _ = collect_methods("test", truth)
    table = truth[["stratum", "weight", "label", "reason", "note", "group"]].copy()
    table = table.rename(columns={"reason": "human_reason"}).join(load_listings()[SHOW])
    for name, flagged in flags.items():
        table[name] = flagged
    for name, result in llm.items():
        table[f"{name}_confidence"] = result["confidence"]
        table[f"{name}_reason"] = result["reason"]

    known = table[table["label"].notna()]
    methods = list(flags)
    wrong = known[methods].ne(known["label"].eq(1), axis=0)
    path = RESULTS_DIR / "errors_test.csv"
    known[wrong.any(axis=1)].to_csv(path, encoding="utf-8-sig")

    summary = {}
    for name in methods:
        missed = known[wrong[name] & known["label"].eq(1)]
        alarms = known[wrong[name] & known["label"].eq(0)]
        summary[name] = {
            **{f"FP {s}": n for s, n in alarms["stratum"].value_counts().items()},
            **{f"FN {s}": n for s, n in missed["stratum"].value_counts().items()},
        }
    print("Số lỗi theo tầng (FP = báo nhầm, FN = bỏ sót):")
    print(pd.DataFrame(summary).fillna(0).astype(int).sort_index().to_string())
    print(f"\nMọi cách đều sai: {int(wrong.all(axis=1).sum())} tin")
    print(f"Đã lưu {int(wrong.any(axis=1).sum())} tin vào {path}")


if __name__ == "__main__":
    main()
