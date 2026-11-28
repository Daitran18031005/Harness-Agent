"""Cơ chế cải tiến 2 — Sổ bài học (Reflection có người duyệt).

Vòng: ca trượt ổn định trên bộ HELD-OUT (SAMPLE-* ngoài 277 kịch bản đánh giá) → LLM phản tỉnh đề xuất bài học tổng quát
(scripts/reflect_lessons.py) → người duyệt → chỉ bài `approved` được nạp vào system prompt khi LESSONS=on.
Bài học nằm ở PHẦN TĨNH của system prompt nên không phá prompt cache."""
import json
import os
import re

LESSONS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "lessons", "lessons.json")
# Bài học không được chứa định danh kịch bản / giá cụ thể: tránh học thuộc đáp án
_LEAK = re.compile(r"\b(SC|SAMPLE|TEST|HOS|OOD|SEC)-[\w-]+|\d[\d.,]*\s*(đ|vnd|k\b|nghìn|triệu)", re.I)


def leaks(text: str) -> bool:
    return bool(_LEAK.search(text or ""))


def load_approved(path: str = LESSONS_PATH):
    if os.environ.get("LESSONS", "off").lower() != "on" or not os.path.exists(path):
        return []
    items = json.load(open(path, encoding="utf-8"))
    return [x for x in items if x.get("status") == "approved" and not leaks(x.get("lesson", ""))]


def prompt_block(path: str = LESSONS_PATH) -> str:
    items = load_approved(path)
    if not items:
        return ""
    return " BÀI HỌC ĐÃ DUYỆT TỪ CÁC CUỘC GỌI TRƯỚC (áp dụng khi đúng tình huống): " + " ".join(f"({i + 1}) {x['lesson']}" for i, x in enumerate(items))
