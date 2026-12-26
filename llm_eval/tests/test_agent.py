"""Test agent bằng LLM giả: kiểm tra vòng lặp gọi hàm, không tốn lượt gọi API."""
import json

import pandas as pd
import pytest

from llm_eval import agent

ROW = pd.Series({
    "Địa chỉ": "Đường Mẫu", "Quận": "Quận Một", "Loại hình nhà ở": "Nhà ngõ, hẻm",
    "Giấy tờ pháp lý": None, "Số tầng": None, "Số phòng ngủ": None,
    "Diện tích": "40 m²", "Dài": None, "Rộng": None, "Giá/m2": "80 triệu/m²",
})
DATA = pd.DataFrame({
    "Quận": ["Quận Một"] * 3 + ["Quận Hai"],
    "Loại hình nhà ở": ["Nhà ngõ, hẻm"] * 2 + ["Nhà biệt thự", "Nhà ngõ, hẻm"],
    "price_million": [80.0, 100.0, 200.0, 60.0],
    "area_m2": [40.0, 50.0, 300.0, 30.0],
})
ANSWER = json.dumps({"reason": "Close to the median.", "is_anomaly": False, "confidence": 0.9})


def tool_call(name="lookup_prices", scope="same_district_and_type", call_id="c1"):
    return {"type": "function_call", "id": call_id, "name": name, "arguments": {"scope": scope}}


def final_answer():
    return {"type": "model_output", "content": [{"type": "text", "text": ANSWER}]}


@pytest.fixture
def fake_llm(monkeypatch):
    """Mỗi phần tử của replies là danh sách steps cho một lần gọi."""
    replies, bodies = [], []

    def fake_call(body):
        bodies.append(json.loads(json.dumps(body)))
        return {
            "data": {"model": "fake", "steps": replies.pop(0),
                     "usage": {"total_input_tokens": 100, "total_output_tokens": 10}},
            "latency_s": 1.0, "attempts": 1, "from_cache": False,
        }

    monkeypatch.setattr(agent, "cached_call", fake_call)
    return replies, bodies


def test_answer_without_lookup(fake_llm):
    replies, _ = fake_llm
    replies.append([final_answer()])
    result = agent.ask_agent(ROW, DATA)
    assert result["status"] == "ok"
    assert result["api_calls"] == 1
    assert json.loads(result["tool_trace"]) == []


def test_lookup_then_answer(fake_llm):
    replies, bodies = fake_llm
    thought = {"type": "thought", "signature": "abc"}
    replies.extend([[thought, tool_call()], [final_answer()]])
    result = agent.ask_agent(ROW, DATA)

    sent = bodies[1]["input"]
    assert sent[1:3] == [thought, tool_call()]  # các bước cũ được gửi lại nguyên vẹn
    assert sent[3]["type"] == "function_result"
    assert sent[3]["call_id"] == "c1"
    assert json.loads(sent[3]["result"][0]["text"])["median"] == 90.0
    assert result["api_calls"] == 2
    assert result["latency_s"] == 2.0
    assert result["input_tokens"] == 200


def test_two_lookups_in_one_turn(fake_llm):
    replies, bodies = fake_llm
    replies.extend([[tool_call(), tool_call("lookup_areas", call_id="c2")], [final_answer()]])
    result = agent.ask_agent(ROW, DATA)
    assert [s["call_id"] for s in bodies[1]["input"] if s["type"] == "function_result"] == ["c1", "c2"]
    assert len(json.loads(result["tool_trace"])) == 2


def test_agent_cannot_loop_forever(fake_llm):
    replies, bodies = fake_llm
    replies.extend([[tool_call()]] * agent.MAX_CALLS)
    result = agent.ask_agent(ROW, DATA)
    assert result["api_calls"] == agent.MAX_CALLS
    assert bodies[-1]["generation_config"]["tool_choice"] == "none"
    assert result["status"] == "needs_review"


@pytest.mark.parametrize("scope, expected_n", [
    ("same_district_and_type", 2), ("same_district", 3), ("same_type", 3),
])
def test_scope_selects_the_right_listings(scope, expected_n):
    assert agent.run_tool("lookup_prices", {"scope": scope}, ROW, DATA)["n"] == expected_n


@pytest.mark.parametrize("name, arguments", [
    ("lookup_prices", {"scope": "all_vietnam"}),
    ("lookup_prices", None),
    ("delete_everything", {"scope": "same_type"}),
])
def test_invalid_tool_request_returns_error(name, arguments):
    assert "error" in agent.run_tool(name, arguments, ROW, DATA)
