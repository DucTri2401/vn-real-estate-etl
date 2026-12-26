"""Phần 5B: LLM agent, tự quyết định khi nào cần tra giá hoặc diện tích tham khảo.

Mỗi vòng: LLM yêu cầu gọi hàm -> Python chạy hàm -> gửi kết quả lại -> LLM hỏi tiếp hoặc trả lời.
"""
import json

import pandas as pd

from llm_eval.build_testset import RAW_PATH, prepare
from llm_eval.hello_llm import extract_text
from llm_eval.llm_client import build_body, cached_call
from llm_eval.parser import parse_response
from llm_eval.prompts import SYSTEM_INSTRUCTION, listing_text

MAX_CALLS = 4  # tối đa 4 lần gọi API mỗi tin, để agent không lặp mãi

AGENT_INSTRUCTION = SYSTEM_INSTRUCTION + """

You can look up reference data from other listings before answering:
- Call a tool only when it would help you decide. Obvious cases need no lookup.
- Look at n, the number of listings in the group. A group with fewer than 30 listings is unreliable, so try a wider scope.
- The reference data may contain errors, and being far from the median does not prove that a value is wrong.
- When you have enough evidence, give the final JSON answer."""

SCOPE = {
    "type": "string",
    "enum": ["same_district_and_type", "same_district", "same_type"],
    "description": "Which listings to compare with: same district and house type, "
                   "same district with any house type, or same house type in all of Hanoi.",
}
# LLM chỉ chọn phạm vi, còn Python tự biết quận và loại nhà của tin đang xét
TOOLS = [
    {
        "type": "function",
        "name": "lookup_prices",
        "description": "Price per m2 (million VND) of comparable listings: n, p10, median, p90.",
        "parameters": {"type": "object", "properties": {"scope": SCOPE}, "required": ["scope"]},
    },
    {
        "type": "function",
        "name": "lookup_areas",
        "description": "Area (m2) of comparable listings: n, p1, median, p99.",
        "parameters": {"type": "object", "properties": {"scope": SCOPE}, "required": ["scope"]},
    },
]


def load_tool_data(sample_ids):
    """Dữ liệu cho các hàm tra cứu, chỉ gồm tin NGOÀI tập dev và test."""
    raw = pd.read_csv(RAW_PATH)
    raw.index.name = "row_id"
    others = prepare(raw).drop(index=sample_ids, errors="ignore")
    others["price_million"] = others["price_vnd_m2"] / 1e6
    return others[["Quận", "Loại hình nhà ở", "price_million", "area_m2"]]


def select_group(row, data, scope):
    same_district = data["Quận"] == row["Quận"]
    same_type = data["Loại hình nhà ở"] == row["Loại hình nhà ở"]
    masks = {
        "same_district_and_type": same_district & same_type,
        "same_district": same_district,
        "same_type": same_type,
    }
    return data[masks[scope]]


def summarize(values, low, high):
    values = values.dropna()
    if values.empty:
        return {"n": 0}
    return {
        "n": len(values),
        f"p{low}": round(float(values.quantile(low / 100)), 1),
        "median": round(float(values.median()), 1),
        f"p{high}": round(float(values.quantile(high / 100)), 1),
    }


def run_tool(name, arguments, row, data):
    """Chạy hàm mà LLM yêu cầu. Yêu cầu sai thì trả lời lỗi để LLM tự sửa, không làm hỏng cả lượt."""
    scope = arguments.get("scope") if isinstance(arguments, dict) else None
    if scope not in SCOPE["enum"]:
        return {"error": f"scope must be one of {SCOPE['enum']}"}
    group = select_group(row, data, scope)
    if name == "lookup_prices":
        return summarize(group["price_million"], 10, 90)
    if name == "lookup_areas":
        return summarize(group["area_m2"], 1, 99)
    return {"error": f"unknown tool {name}"}


def ask_agent(row, data):
    """Cho agent xét một tin. Trả về kết quả cùng dạng với ask(), thêm số lần gọi và các bước tra cứu."""
    history = [{
        "type": "user_input", "content": [{"type": "text", "text": listing_text(row)}],
    }]
    records, trace = [], []

    for call_number in range(1, MAX_CALLS + 1):
        body = build_body(history)
        body["system_instruction"] = AGENT_INSTRUCTION
        body["tools"] = TOOLS
        if call_number == MAX_CALLS:  # lượt cuối: không cho tra thêm, buộc phải trả lời
            body["generation_config"]["tool_choice"] = "none"
        record = cached_call(body)
        records.append(record)

        steps = record["data"].get("steps", [])
        requests_made = [s for s in steps if s.get("type") == "function_call"]
        if not requests_made or call_number == MAX_CALLS:
            break
        # API không lưu hội thoại (store=False) nên phải gửi lại nguyên vẹn các bước trước
        history = history + steps
        for request in requests_made:
            output = run_tool(request["name"], request.get("arguments"), row, data)
            trace.append({"tool": request["name"], "arguments": request.get("arguments"),
                          "result": output})
            history.append({
                "type": "function_result", "name": request["name"], "call_id": request["id"],
                "result": [{"type": "text", "text": json.dumps(output)}],
            })

    def total(field):
        return sum(r["data"].get("usage", {}).get(field) or 0 for r in records)

    last = records[-1]["data"]
    return {
        **parse_response(extract_text(last)),
        "model": last.get("model"),
        "latency_s": round(sum(r["latency_s"] for r in records), 3),
        "attempts": sum(r["attempts"] for r in records),
        "input_tokens": total("total_input_tokens"),
        "output_tokens": total("total_output_tokens"),
        "thought_tokens": total("total_thought_tokens"),
        "from_cache": all(r["from_cache"] for r in records),
        "api_calls": len(records),
        "tool_trace": json.dumps(trace, ensure_ascii=False),
    }
