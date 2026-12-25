"""Phần 1: gọi Gemini API lần đầu, in câu trả lời, latency và số token."""
import os
import sys
import time

import requests
from dotenv import load_dotenv

API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.5-flash-lite"
TIMEOUT_SECONDS = 30


def extract_text(data):
    """Ghép phần chữ mà mô hình trả lời (bỏ qua các bước không phải model_output)."""
    texts = []
    for step in data.get("steps", []):
        if step.get("type") == "model_output":
            for block in step.get("content", []):
                if block.get("type") == "text":
                    texts.append(block["text"])
    return "".join(texts)


def main():
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        sys.exit("Thiếu GEMINI_API_KEY trong file .env")

    body = {
        "model": MODEL,
        "input": "Trả lời bằng một câu: giá 1 triệu đồng/m² gấp bao nhiêu lần giá 1 đồng/m²?",
        "store": False,  # không lưu hội thoại trên server
    }

    start = time.perf_counter()
    response = requests.post(
        API_URL,
        headers={"x-goog-api-key": api_key},
        json=body,
        timeout=TIMEOUT_SECONDS,
    )
    latency = time.perf_counter() - start

    if not response.ok:
        sys.exit(f"Lỗi HTTP {response.status_code}: {response.text[:500]}")

    data = response.json()
    usage = data.get("usage", {})
    print("Trạng thái   :", data.get("status"))
    print("Mô hình      :", data.get("model"))
    print("Trả lời      :", extract_text(data))
    print(f"Latency      : {latency:.2f} giây")
    print("Token vào    :", usage.get("total_input_tokens"))
    print("Token ra     :", usage.get("total_output_tokens"))
    print("Token suy nghĩ:", usage.get("total_thought_tokens"))


if __name__ == "__main__":
    main()