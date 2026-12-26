"""Test client bằng server giả: không cần API key và không tốn lượt gọi."""
import json

import pytest
import requests

from llm_eval import llm_client


class FakeResponse:
    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self.ok = status_code < 400
        self.text = "fake error"
        self._data = data

    def json(self):
        return self._data


ANSWER = json.dumps({"reason": "Total price is 113 VND.", "is_anomaly": True, "confidence": 0.99})
GOOD = FakeResponse(200, {
    "status": "completed", "model": "fake-model",
    "steps": [{"type": "model_output", "content": [{"type": "text", "text": ANSWER}]}],
    "usage": {"total_input_tokens": 400, "total_output_tokens": 50, "total_thought_tokens": 0},
})


@pytest.fixture
def fake_api(monkeypatch, tmp_path):
    """Trả lần lượt các phản hồi trong replies và ghi lại các lần gọi."""
    replies, calls = [], []

    def fake_post(url, **kwargs):
        calls.append(kwargs)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    monkeypatch.setattr(llm_client.requests, "post", fake_post)
    monkeypatch.setattr(llm_client.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(llm_client, "CACHE_DIR", tmp_path)
    return replies, calls


def test_success_returns_answer_and_tokens(fake_api):
    replies, calls = fake_api
    replies.append(GOOD)
    result = llm_client.ask("listing")
    assert result["status"] == "ok"
    assert result["is_anomaly"] is True
    assert result["input_tokens"] == 400
    assert calls[0]["timeout"] == llm_client.TIMEOUT_SECONDS


def test_same_prompt_uses_cache(fake_api):
    replies, calls = fake_api
    replies.append(GOOD)
    first = llm_client.ask("listing")
    second = llm_client.ask("listing")
    assert len(calls) == 1
    assert (first["from_cache"], second["from_cache"]) == (False, True)
    assert second["latency_s"] == first["latency_s"]


def test_different_prompt_is_not_cached(fake_api):
    replies, calls = fake_api
    replies.extend([GOOD, GOOD])
    llm_client.ask("listing 1")
    llm_client.ask("listing 2")
    assert len(calls) == 2


@pytest.mark.parametrize("failure", [
    FakeResponse(503), FakeResponse(429), requests.Timeout(), requests.ConnectionError(),
])
def test_temporary_error_is_retried(fake_api, failure):
    replies, _ = fake_api
    replies.extend([failure, GOOD])
    assert llm_client.ask("listing")["attempts"] == 2


def test_bad_request_is_not_retried(fake_api):
    replies, calls = fake_api
    replies.append(FakeResponse(400))
    with pytest.raises(llm_client.StopRun):
        llm_client.ask("listing")
    assert len(calls) == 1


def test_quota_exhausted_stops_the_run(fake_api):
    replies, _ = fake_api
    replies.extend([FakeResponse(429)] * llm_client.MAX_ATTEMPTS)
    with pytest.raises(llm_client.StopRun):
        llm_client.ask("listing")


def test_failed_call_is_not_cached(fake_api, tmp_path):
    replies, _ = fake_api
    replies.extend([FakeResponse(503)] * llm_client.MAX_ATTEMPTS)
    with pytest.raises(llm_client.ApiError):
        llm_client.ask("listing")
    assert list(tmp_path.iterdir()) == []


def test_api_key_is_never_written_to_cache(fake_api, tmp_path):
    replies, _ = fake_api
    replies.append(GOOD)
    llm_client.ask("listing")
    assert all("fake-key" not in f.read_text(encoding="utf-8") for f in tmp_path.iterdir())
