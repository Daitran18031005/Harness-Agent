"""Hậu xử lý ASR cho cuộc gọi trực tiếp (KHÔNG thuộc bộ luật ASR đã khóa trong config/asr_rules.lock.json).

Gipformer ra CHỮ HOA, số đọc bằng chữ, tên hàng đọc theo tiếng Việt ("AI PUA Y"). Ở đây:
  1. `normalize_transcript` (đã khóa, chỉ gọi): chữ thường + ITN số/tiền/SĐT;
  2. tên sản phẩm: dò bằng `asr_entities.product_mentions` (đã khóa, chỉ gọi; khớp mờ trên config/product_aliases.json)
     rồi thay đoạn đọc sai bằng tên trong catalog ("ai pua y" → "AirPure Y").
Kết quả vừa hiện cho người gọi, vừa là câu đưa vào pipeline (đo: câu thô làm catalog.search hụt, xem api/call_routes.py).
"""
import json
import os
import re
from functools import lru_cache
from typing import Dict, List, Optional

from src.channels.asr_entities import _tokens, product_mentions
from src.channels.asr_postprocess import normalize_transcript, to_lower_vi

CATALOG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                       "BTC-Data-Vong1-TEAMS", "catalog", "products.json")


@lru_cache(maxsize=1)
def _short_names() -> Dict[str, str]:
    """SKU → tên ngắn từ thương hiệu trở đi ("Máy lọc không khí AirPure Y" → "AirPure Y")."""
    with open(CATALOG, encoding="utf-8") as fh:
        data = json.load(fh)
    items = data if isinstance(data, list) else data.get("products", [])
    out = {}
    for p in items:
        name, brand = p.get("name") or "", p.get("brand") or ""
        i = name.find(brand) if brand else -1
        out[p["sku"]] = (name[i:] if i >= 0 else name).split(" (")[0].split(" — ")[0].strip()
    return out


_DIGIT_WORDS = {"không": "0", "một": "1", "hai": "2", "ba": "3", "bốn": "4", "năm": "5", "sáu": "6", "bảy": "7", "tám": "8", "chín": "9"}
# "sai bốn mươi hai" = size 42 (Gipformer nghe "size" thành "sai"); chỉ khi ngay sau là số, để "nói sai" giữ nguyên
_SIZE_SAI = re.compile(r"\bsai(?=\s+(?:\d|không|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|mươi)\b)")


def canonical_products(text: str) -> str:
    """Thay cách đọc sai tên hàng bằng tên catalog. Không chắc khớp thì giữ nguyên câu."""
    spans = list(re.finditer(r"[\w&]+", text))
    toks: List[str] = [m.group() for m in spans]
    names = _short_names()
    hits = [(i, sku) for i, sku, score in product_mentions(text) if score >= 0.84 and sku in names]
    if not hits:
        return text
    out: List[str] = []
    pos = 0
    last_token = 0
    for i, sku in hits:
        if i < last_token:
            continue
        # độ dài đoạn khớp: cửa sổ ngắn nhất bắt đầu từ i mà product_mentions vẫn nhận ra đúng SKU
        n = next((k for k in range(1, 8) if i + k <= len(toks)
                  and any(p == 0 and s == sku and score >= 0.84 for p, s, score in product_mentions(" ".join(toks[i:i + k])))), 0)
        if not n:
            continue
        end_token = i + n
        # "ran lai MỘT" → "RunLite 1": số đọc ngay sau đã nằm trong tên thì bỏ, khỏi thành "RunLite 1 một"
        if end_token < len(toks) and _DIGIT_WORDS.get(toks[end_token].lower()) == names[sku].split()[-1]:
            end_token += 1
        start, end = spans[i].start(), spans[end_token - 1].end()
        out += [text[pos:start], names[sku]]
        pos = end
        last_token = end_token
    out.append(text[pos:])
    return "".join(out)


def clean_live_transcript(raw: str, contact_id: str, call_date: Optional[str] = None) -> str:
    if not (raw or "").strip():
        return ""
    text = _SIZE_SAI.sub("size", to_lower_vi(raw))
    from .spoken_fields import protect_spoken_fields
    text, restore = protect_spoken_fields(text)
    text = normalize_transcript(text, contact_id, call_date).normalized_text or text
    for key, value in restore.items():
        text = text.replace(key, value)
    return canonical_products(text)
