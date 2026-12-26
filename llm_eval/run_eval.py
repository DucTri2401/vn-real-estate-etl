"""Chạy LLM trên một tập và lưu kết quả vào llm_eval/results.

    python -m llm_eval.run_eval dev A
    python -m llm_eval.run_eval dev B
    python -m llm_eval.run_eval dev C            # agent
    python -m llm_eval.run_eval dev D            # số liệu như agent, nhưng chỉ một lần gọi
    python -m llm_eval.run_eval test A --final   # chỉ chạy khi đã chốt prompt
"""
import json
import sys
from pathlib import Path

import pandas as pd

from llm_eval.agent import ask_agent, load_tool_data
from llm_eval.build_testset import OUT_DIR
from llm_eval.context import load_listings
from llm_eval.label_tool import load_labels
from llm_eval.llm_client import ApiError, StopRun, ask
from llm_eval.parser import needs_review
from llm_eval.prompts import PROMPT_VERSION, build_prompt, load_reference_prices

RESULTS_DIR = Path("llm_eval/results")


def run(split, variant):
    listings = load_listings()
    rows = listings[listings["split"] == split]
    if variant == "C":
        data = load_tool_data(listings.index)
    else:
        data = load_reference_prices(listings.index) if variant in ("B", "D") else None

    results = []
    for i, (row_id, row) in enumerate(rows.iterrows(), start=1):
        try:
            if variant == "C":
                result = ask_agent(row, data)
            else:
                result = ask(build_prompt(row, variant, data))
        except ApiError as exc:
            result = needs_review(f"API error: {exc}")
        except StopRun as exc:
            sys.exit(f"\nDừng ở tin {i}/{len(rows)}: {exc}")
        results.append(
            {"row_id": row_id, "variant": variant, "prompt_version": PROMPT_VERSION, **result}
        )
        source = "cache" if result.get("from_cache") else f"{result.get('latency_s', '-')} giây"
        print(f"[{split} {variant}] {i}/{len(rows)}  mã {row_id}  {result['status']}  {source}")
    return pd.DataFrame(results)


def print_agent_usage(results):
    """Agent đã gọi API và tra cứu bao nhiêu lần?"""
    traces = results["tool_trace"].dropna().apply(json.loads)
    tools = pd.Series([step["tool"] for trace in traces for step in trace], dtype=object)
    print("Số lần gọi API mỗi tin:", results["api_calls"].value_counts().sort_index().to_dict())
    print("Số tin không cần tra cứu:", int(traces.apply(len).eq(0).sum()))
    print("Số lần dùng từng hàm:", tools.value_counts().to_dict())


def print_disagreements(results):
    """So với nhãn dev để tìm chỗ cần chỉnh prompt."""
    labels = load_labels(OUT_DIR / "labels_dev.csv")
    checked = 0
    different = []
    for r in results.itertuples():
        label = labels.get(r.row_id, {}).get("label", "")
        if label == "" or r.status != "ok":  # nhãn "không chắc" hoặc kết quả hỏng
            continue
        checked += 1
        if r.is_anomaly != (label == "1"):
            different.append((r, labels[r.row_id]))
    false_alarms = sum(r.is_anomaly for r, _ in different)
    print(f"\nSo được {checked} tin, khác nhãn của bạn {len(different)} tin "
          f"(báo nhầm {false_alarms}, bỏ sót {len(different) - false_alarms})")
    for r, label in different:
        note = f" ({label['note']})" if label["note"] else ""
        print(f"\nMã {r.row_id}: bạn chọn {label['reason']}{note}, "
              f"LLM nói is_anomaly={r.is_anomaly}, confidence={r.confidence}\n  {r.reason}")


def main():
    args = sys.argv[1:]
    final = "--final" in args
    args = [a for a in args if a != "--final"]
    if len(args) != 2 or args[0] not in ("dev", "test") or args[1] not in ("A", "B", "C", "D"):
        sys.exit(__doc__)
    split, variant = args
    if split == "test" and not final:
        sys.exit("Tập test chỉ chạy một lần khi đã chốt prompt. Nếu đã sẵn sàng, thêm --final")

    results = run(split, variant)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"predictions_{split}_{variant}_{PROMPT_VERSION}.csv"
    results.to_csv(path, index=False, encoding="utf-8-sig")

    print(f"\nĐã lưu {path}")
    print("Trạng thái:", results["status"].value_counts().to_dict())
    if results["status"].eq("ok").any():
        print("Latency trung vị:", round(results["latency_s"].median(), 2), "giây")
        print("Token trung bình (vào / ra / suy nghĩ):",
              *(round(results[c].mean()) for c in ("input_tokens", "output_tokens", "thought_tokens")))
    if variant == "C" and "tool_trace" in results:
        print_agent_usage(results)
    if split == "dev":
        print_disagreements(results)


if __name__ == "__main__":
    main()
