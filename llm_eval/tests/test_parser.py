import json

import pytest

from llm_eval.parser import parse_response

GOOD = {"reason": "Total price is only 2.5 million VND.", "is_anomaly": True, "confidence": 0.95}


def test_valid_response():
    result = parse_response(json.dumps(GOOD))
    assert result["status"] == "ok"
    assert result["is_anomaly"] is True
    assert result["confidence"] == 0.95
    assert result["error"] is None


def test_false_is_a_valid_answer():
    result = parse_response(json.dumps({**GOOD, "is_anomaly": False}))
    assert result["status"] == "ok"
    assert result["is_anomaly"] is False


def test_code_fence_is_removed():
    result = parse_response("```json\n" + json.dumps(GOOD) + "\n```")
    assert result["status"] == "ok"


@pytest.mark.parametrize("confidence", [0, 1, 0.5])
def test_confidence_boundaries(confidence):
    assert parse_response(json.dumps({**GOOD, "confidence": confidence}))["status"] == "ok"


@pytest.mark.parametrize("text", [
    None,
    "",
    "   ",
    "This listing looks normal.",
    '{"reason": "cut off", "is_ano',
    "[1, 2, 3]",
    json.dumps({"reason": "no other fields"}),
    json.dumps({**GOOD, "is_anomaly": "true"}),
    json.dumps({**GOOD, "is_anomaly": 1}),
    json.dumps({**GOOD, "reason": "  "}),
    json.dumps({**GOOD, "confidence": "high"}),
    json.dumps({**GOOD, "confidence": True}),
    json.dumps({**GOOD, "confidence": 95}),
    json.dumps({**GOOD, "confidence": -0.1}),
    json.dumps({**GOOD, "confidence": float("nan")}),
])
def test_bad_response_needs_review(text):
    result = parse_response(text)
    assert result["status"] == "needs_review"
    assert result["is_anomaly"] is None  # không bao giờ tự coi là bình thường
    assert result["error"]
