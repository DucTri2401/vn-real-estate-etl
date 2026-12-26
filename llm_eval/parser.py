"""Phần 4: đọc và kiểm tra JSON do LLM trả về.

Kết quả hỏng không bị coi là "bình thường" mà được đánh dấu needs_review để người xem lại.
"""
import json


def needs_review(error):
    return {
        "status": "needs_review", "is_anomaly": None,
        "reason": None, "confidence": None, "error": error,
    }


def strip_code_fence(text):
    """Bỏ khung ```json ... ``` nếu mô hình tự thêm vào."""
    text = text.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text[3:-3].strip()
        text = text.removeprefix("json").strip()
    return text


def parse_response(text):
    """Trả về dict gồm status ('ok' hoặc 'needs_review'), is_anomaly, reason, confidence, error."""
    if not isinstance(text, str) or not text.strip():
        return needs_review("empty response")
    try:
        data = json.loads(strip_code_fence(text))
    except json.JSONDecodeError as exc:
        return needs_review(f"invalid JSON: {exc.msg}")
    if not isinstance(data, dict):
        return needs_review("JSON is not an object")

    is_anomaly = data.get("is_anomaly")
    reason = data.get("reason")
    confidence = data.get("confidence")

    if not isinstance(is_anomaly, bool):
        return needs_review("is_anomaly is not true/false")
    if not isinstance(reason, str) or not reason.strip():
        return needs_review("reason is missing")
    # bool là một loại int trong Python, nên phải loại riêng
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        return needs_review("confidence is not a number")
    if not 0 <= confidence <= 1:
        return needs_review("confidence is outside 0-1")

    return {
        "status": "ok", "is_anomaly": is_anomaly,
        "reason": reason.strip(), "confidence": float(confidence), "error": None,
    }
