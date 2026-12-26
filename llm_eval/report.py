"""Phần 6: so sánh bộ lọc, các cách dùng LLM và cách kết hợp với nhãn do người gán.

    python -m llm_eval.report dev
    python -m llm_eval.report test
"""
import contextlib
import io
import sys
import time

import numpy as np
import pandas as pd

from llm_eval.build_testset import OUT_DIR, RAW_PATH, prepare
from llm_eval.metrics import (
    bootstrap_indices, confusion, cost_usd, f1_difference, score_interval, scores,
)
from llm_eval.prompts import PROMPT_VERSION
from llm_eval.run_eval import RESULTS_DIR
from src.transform import filter_area_outliers, filter_price_outliers

LLM_VARIANTS = ["A", "B", "C", "D"]
# Giá trả phí của gemini-3.5-flash-lite, USD cho 1 triệu token, tra tháng 12/2026.
# Thực tế chạy bằng gói miễn phí nên chi phí là ước tính.
INPUT_PRICE, OUTPUT_PRICE = 0.30, 2.50
PAIRS = [("A", "rule"), ("B", "A"), ("D", "B"), ("C", "D"), ("hybrid", "rule")]


def load_truth(split):
    """Nhãn người gán, tầng, trọng số và kết quả bộ lọc của từng tin."""
    key = pd.read_csv(OUT_DIR / "sample_key.csv", encoding="utf-8-sig").set_index("row_id")
    labels = pd.read_csv(OUT_DIR / f"labels_{split}.csv", encoding="utf-8-sig").set_index("row_id")
    truth = key[key["split"] == split].join(labels[["label", "reason", "note"]])
    if truth["reason"].isna().any():
        sys.exit(f"Còn {truth['reason'].isna().sum()} tin {split} chưa có nhãn")
    has_factor = truth["note"].fillna("").str.contains(r"\bchia10+\b")
    truth["group"] = "clear"
    truth.loc[truth["reason"].eq("price_too_high") & ~has_factor, "group"] = "judgment"
    truth.loc[truth["label"] != 1, "group"] = ""
    return truth


def load_llm(split, variant, ids):
    path = RESULTS_DIR / f"predictions_{split}_{variant}_{PROMPT_VERSION}.csv"
    if not path.exists():
        return None
    result = pd.read_csv(path, encoding="utf-8-sig").set_index("row_id").loc[ids]
    # needs_review được chuyển cho người xem, nên tính như bị đánh dấu
    result["flagged"] = result["is_anomaly"].astype(str).eq("True") | result["status"].ne("ok")
    result["cost"] = cost_usd(
        result["input_tokens"], result["output_tokens"] + result["thought_tokens"],
        INPUT_PRICE, OUTPUT_PRICE,
    )
    return result


def choose_hybrid_llm():
    """Chọn LLM cho cách kết hợp CHỈ dựa trên tập dev: ít sai nhất, hòa thì chọn cách rẻ hơn."""
    truth = load_truth("dev")
    truth = truth[truth["label"].notna()]
    candidates = []
    for variant in LLM_VARIANTS:
        result = load_llm("dev", variant, truth.index)
        if result is not None:
            errors = int((result["flagged"] != truth["label"].eq(1)).sum())
            candidates.append((errors, result["cost"].mean(), variant))
    return min(candidates)[2] if candidates else None


def rule_ms_per_listing():
    raw = pd.read_csv(RAW_PATH)
    with contextlib.redirect_stdout(io.StringIO()):
        df = prepare(raw)
        start = time.perf_counter()
        filter_price_outliers(df)
        filter_area_outliers(df)
    return (time.perf_counter() - start) * 1000 / len(df)


def percent(value, bounds=None):
    if np.isnan(value):
        return "-"
    text = f"{value:.1%}"
    return text if bounds is None else f"{text} [{bounds[0]:.0%}-{bounds[1]:.0%}]"


def collect_methods(split, truth):
    """Trả về {tên cách: mảng True/False} và kết quả gốc của các LLM."""
    flags = {"rule": truth["rule_flag"].to_numpy(dtype=bool)}
    llm = {}
    for variant in LLM_VARIANTS:
        result = load_llm(split, variant, truth.index)
        if result is not None:
            llm[variant] = result
            flags[variant] = result["flagged"].to_numpy(dtype=bool)
    chosen = choose_hybrid_llm()
    if chosen in llm:
        # Chỉ hỏi LLM về tin đáng ngờ: bị bộ lọc loại, sát ngưỡng, hoặc Dài × Rộng lệch xa
        suspicious = truth["stratum"].ne("pass_other").to_numpy()
        flags["hybrid"] = suspicious & flags[chosen]
    return flags, llm, chosen


def print_and_collect(split, truth, flags, llm, chosen):
    known = truth["label"].notna().to_numpy()  # bỏ tin "không chắc"
    actual = truth.loc[known, "label"].eq(1).to_numpy()
    group = truth.loc[known, "group"].to_numpy()
    weights = truth.loc[known, "weight"].to_numpy()
    indices = bootstrap_indices(truth.loc[known, "stratum"])
    weighted = split == "test"

    rows = []
    for name, all_flags in flags.items():
        flagged = all_flags[known]
        s = scores(actual, flagged)
        ci = {m: score_interval(m, actual, flagged, indices) for m in ("precision", "recall", "f1")}
        row = {"method": name, **{k: int(v) for k, v in confusion(actual, flagged).items()}, **s}
        for m, (low, high) in ci.items():
            row[f"{m}_low"], row[f"{m}_high"] = low, high
        for g in ("clear", "judgment"):
            row[f"recall_{g}"] = float(flagged[group == g].mean()) if (group == g).any() else np.nan
        if weighted:
            w = scores(actual, flagged, weights)
            for m in ("precision", "recall"):
                row[f"real_{m}"] = w[m]
                row[f"real_{m}_low"], row[f"real_{m}_high"] = score_interval(
                    m, actual, flagged, indices, weights)
        for label, value in (("unsure_as_normal", False), ("unsure_as_anomaly", True)):
            full_actual = np.where(known, truth["label"].eq(1), value)
            row[f"f1_{label}"] = scores(full_actual, all_flags)["f1"]
        source = llm.get(chosen if name == "hybrid" else name)
        if source is not None:
            share = 1.0
            if name == "hybrid":
                suspicious = truth["stratum"].ne("pass_other")
                share = (truth.loc[suspicious, "weight"].sum() / truth["weight"].sum()
                         if weighted else np.nan)
            else:
                row["latency_p50_s"] = source["latency_s"].quantile(0.5)
                row["latency_p95_s"] = source["latency_s"].quantile(0.95)
                row["needs_review"] = int(source["status"].ne("ok").sum())
            row["llm_share"] = share
            row["cost_per_1000_usd"] = source["cost"].mean() * 1000 * share
        elif name == "rule":
            row["latency_p50_s"] = rule_ms_per_listing() / 1000
            row["cost_per_1000_usd"], row["llm_share"] = 0.0, 0.0
        rows.append(row)
    table = pd.DataFrame(rows).set_index("method")

    print(f"\nTập {split}: {known.sum()} tin có nhãn ({actual.sum()} bất thường), "
          f"bỏ {(~known).sum()} tin không chắc")
    print("hybrid dùng LLM:", chosen)
    print("\n1. KẾT QUẢ TRÊN MẪU [khoảng tin cậy 95%]")
    print(pd.DataFrame({
        "TP/FP/FN/TN": [f"{r.tp}/{r.fp}/{r.fn}/{r.tn}" for r in table.itertuples()],
        **{m: [percent(r[m], (r[f"{m}_low"], r[f"{m}_high"])) for _, r in table.iterrows()]
           for m in ("precision", "recall", "f1")},
    }, index=table.index).to_string())
    print(f"\n2. RECALL THEO NHÓM: lỗi rõ ràng {(group == 'clear').sum()} tin, "
          f"cần phán đoán {(group == 'judgment').sum()} tin")
    print(table[["recall_clear", "recall_judgment"]].map(percent).to_string())
    if weighted:
        print("\n3. ƯỚC TÍNH TRÊN TOÀN BỘ DỮ LIỆU (đã nhân trọng số)")
        rate = weights[actual].sum() / weights.sum()
        print(f"Tỷ lệ bất thường ước tính: {rate:.1%}")
        print(pd.DataFrame({
            m: [percent(r[f"real_{m}"], (r[f"real_{m}_low"], r[f"real_{m}_high"]))
                for _, r in table.iterrows()] for m in ("precision", "recall")
        }, index=table.index).to_string())
    print("\n4. TỐC ĐỘ VÀ CHI PHÍ")
    columns = ["latency_p50_s", "latency_p95_s", "llm_share", "cost_per_1000_usd"]
    print(table.reindex(columns=columns).round(6).to_string())
    print("\n5. CHÊNH LỆCH F1 (khoảng tin cậy chứa 0 thì chưa thể nói bên nào hơn)")
    for first, second in PAIRS:
        if first in flags and second in flags:
            d, (low, high) = f1_difference(actual, flags[first][known], flags[second][known], indices)
            print(f"  {first} - {second}: {d:+.3f} [{low:+.3f}, {high:+.3f}]")
    print("\n6. CONFIDENCE CÓ ĐÁNG TIN KHÔNG? (tỷ lệ đúng / số tin)")
    for name, result in llm.items():
        ok = known & result["status"].eq("ok").to_numpy()
        correct = pd.Series(result["flagged"].to_numpy()[ok] == truth["label"].eq(1).to_numpy()[ok])
        level = pd.cut(result["confidence"].to_numpy()[ok], [-0.01, 0.85, 0.94, 1.0],
                       labels=["<=0.85", "0.86-0.94", ">=0.95"])
        parts = correct.groupby(level, observed=True).agg(["mean", "size"])
        print(f"  {name}: " + ", ".join(f"{i}: {r['mean']:.0%}/{int(r['size'])}" for i, r in parts.iterrows()))
    print("\n7. F1 NẾU TÍNH CẢ TIN KHÔNG CHẮC")
    print(table[["f1_unsure_as_normal", "f1_unsure_as_anomaly"]].round(3).to_string())
    return table


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("dev", "test"):
        sys.exit(__doc__)
    split = sys.argv[1]
    truth = load_truth(split)
    flags, llm, chosen = collect_methods(split, truth)
    table = print_and_collect(split, truth, flags, llm, chosen)
    path = RESULTS_DIR / f"metrics_{split}.csv"
    table.round(6).to_csv(path, encoding="utf-8-sig")
    print(f"\nĐã lưu {path}")


if __name__ == "__main__":
    main()
