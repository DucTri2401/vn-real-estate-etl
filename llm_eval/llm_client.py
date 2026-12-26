"""Phần 5: gọi Gemini API có timeout, thử lại, giới hạn tốc độ và cache."""
import hashlib
import json
import os
import random
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from llm_eval.hello_llm import API_URL, MODEL, extract_text
from llm_eval.parser import parse_response
from llm_eval.prompts import RESPONSE_SCHEMA, SYSTEM_INSTRUCTION

CACHE_DIR = Path("llm_eval/cache")
TIMEOUT_SECONDS = 30
MAX_ATTEMPTS = 4
SECONDS_BETWEEN_CALLS = 5  # 12 lần/phút, dưới giới hạn 15 của gói miễn phí
RETRY_STATUS = {408, 500, 502, 503, 504}

_last_call = None


class ApiError(Exception):
    """Một lần gọi thất bại sau khi đã thử lại. Có thể bỏ qua tin này và chạy tiếp."""


class StopRun(Exception):
    """Lỗi mà chạy tiếp cũng vô ích: hết lượt, sai key, sai yêu cầu."""


def wait_for_turn():
    """Giữ khoảng cách giữa hai lần gọi. Thời gian chờ này không tính vào latency."""
    global _last_call
    if _last_call is not None:
        time.sleep(max(0, _last_call + SECONDS_BETWEEN_CALLS - time.monotonic()))
    _last_call = time.monotonic()


def backoff_seconds(attempt):
    """Chờ 2, 4, 8 giây, cộng một chút ngẫu nhiên."""
    return 2 ** attempt + random.random()


def call_api(body):
    """Gửi một yêu cầu. Trả về (dữ liệu, latency của lần thành công, số lần thử)."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise StopRun("Thiếu GEMINI_API_KEY trong file .env")

    error, rate_limited = "", False
    for attempt in range(1, MAX_ATTEMPTS + 1):
        wait_for_turn()
        start = time.perf_counter()
        try:
            response = requests.post(
                API_URL, headers={"x-goog-api-key": api_key}, json=body, timeout=TIMEOUT_SECONDS
            )
            latency = time.perf_counter() - start
            if response.ok:
                return response.json(), latency, attempt
            error = f"HTTP {response.status_code}: {response.text[:300]}"
            rate_limited = response.status_code == 429
            if not rate_limited and response.status_code not in RETRY_STATUS:
                raise StopRun(error)  # 400, 401, 403, 404: thử lại cũng vô ích
        except (requests.Timeout, requests.ConnectionError, requests.JSONDecodeError) as exc:
            error, rate_limited = type(exc).__name__, False

        if attempt < MAX_ATTEMPTS:
            # 429 thường do vượt giới hạn mỗi phút nên phải chờ lâu hơn
            delay = 20 * attempt if rate_limited else backoff_seconds(attempt)
            print(f"  Lần {attempt} lỗi ({error[:80]}), thử lại sau {delay:.0f} giây")
            time.sleep(delay)

    if rate_limited:
        raise StopRun(f"Hết lượt gọi. Chạy lại sau, cache giữ kết quả đã có. {error}")
    raise ApiError(error)


def build_body(prompt):
    return {
        "model": MODEL,
        "system_instruction": SYSTEM_INSTRUCTION,
        "input": prompt,
        "response_format": {
            "type": "text", "mime_type": "application/json", "schema": RESPONSE_SCHEMA,
        },
        "generation_config": {"thinking_level": "minimal"},
        "store": False,
    }


def cached_call(body):
    """Như call_api, nhưng yêu cầu giống hệt thì đọc từ file thay vì gọi lại."""
    # Tên file là mã băm của toàn bộ yêu cầu: đổi prompt hay mô hình thì tự thành file mới
    key = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:24]
    path = CACHE_DIR / f"{key}.json"
    if path.exists():
        return {**json.loads(path.read_text(encoding="utf-8")), "from_cache": True}

    data, latency, attempts = call_api(body)
    if data.get("status") == "failed":
        raise ApiError("status = failed")
    record = {"data": data, "latency_s": round(latency, 3), "attempts": attempts}
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")  # ghi file tạm rồi đổi tên, để không có file ghi dở
    temp.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(path)
    return {**record, "from_cache": False}


def ask(prompt):
    """Hỏi LLM về một tin. Trả về kết quả đã kiểm tra kèm latency và token."""
    record = cached_call(build_body(prompt))
    data = record["data"]
    usage = data.get("usage", {})
    return {
        **parse_response(extract_text(data)),
        "model": data.get("model"),
        "latency_s": record["latency_s"],
        "attempts": record["attempts"],
        "input_tokens": usage.get("total_input_tokens"),
        "output_tokens": usage.get("total_output_tokens"),
        "thought_tokens": usage.get("total_thought_tokens"),
        "from_cache": record["from_cache"],
    }
