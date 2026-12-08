"""Typed live-audio normalization before the historical benchmark normalizer.

Protect complete fields before generic number parsing; never infer a missing digit,
calendar component, street name or person name from an ASR near-match.
"""
import re
from datetime import date
from .normalizer import _parse_number_run, _vocab_token

DIGITS = {"không": "0", "linh": "0", "một": "1", "mốt": "1", "hai": "2", "ba": "3",
          "bốn": "4", "tư": "4", "năm": "5", "lăm": "5", "sáu": "6", "bảy": "7", "bẩy": "7", "tám": "8", "chín": "9"}
WORDS = "|".join(sorted(set(DIGITS) | {"mười", "mươi", "trăm", "nghìn", "ngàn", "lẻ"}, key=len, reverse=True))
NUM = rf"(?:\d+|(?:{WORDS})(?:\s+(?:{WORDS}))*)"
DAY_PREFIX = r"(?:ngày\s+(?:(?:mùng|mồng)\s+)?|(?:mùng|mồng)\s+)"
DATE = re.compile(rf"\b{DAY_PREFIX}(?P<day>{NUM})\s+tháng\s+(?P<month>{NUM})\s+năm\s+(?P<year>{NUM})\b")
PARTIAL_DATE = re.compile(rf"\b{DAY_PREFIX}(?P<day>{NUM})\s+tháng\s+(?P<month>{NUM})\b")
PHONE_RUN = re.compile(r"(?<!\w)(?:" + "|".join(DIGITS) + r")(?:[\s,;.-]+(?:" + "|".join(DIGITS) + r")){8,}(?!\w)")
ORDER = re.compile(r"\b(?:mã\s+đơn\s+)(?:ô\s*đê|o\s*đê|ô\s*d|od)\s+((?:(?:" + "|".join(DIGITS) + r")\s*){4,8})(?!\w)")
ADDRESS = re.compile(rf"\b(?P<label>số nhà|số|phường|quận|tầng|hẻm|ngõ|giao về|giao tới|nhận tại|địa chỉ là)\s+(?P<number>{NUM})\b")


def number(text):
    if text.isdigit():
        return int(text)
    words = [_vocab_token(w) for w in text.split()]
    if not words or None in words:
        return None
    digit = "(?:" + "|".join(DIGITS) + ")"
    section = rf"(?:{digit}\s+trăm(?:\s+(?:linh|lẻ))?\s*)?(?:{digit}\s+mươi(?:\s+{digit})?|mười(?:\s+{digit})?|{digit})?"
    if not all(re.fullmatch(section, part.strip()) for part in re.split(r"\b(?:nghìn|ngàn)\b", text)):
        return None
    value, _ = _parse_number_run(words)
    return value


def protect_spoken_fields(text):
    restored = {}

    def protect(value):
        # Letters only: generic ITN/PII passes cannot reinterpret this token.
        key = "zzlivefield" + chr(97 + len(restored) // 26) + chr(97 + len(restored) % 26) + "zz"
        while key in text or key in restored:
            key += "z"
        restored[key] = value
        return key

    def calendar(m):
        day, month = number(m["day"]), number(m["month"])
        year = number(m.groupdict().get("year")) if m.groupdict().get("year") else None
        try:
            if m.groupdict().get("year") and (year is None or not 1000 <= year <= 9999):
                raise ValueError("unclear year")
            date(year if year is not None else 2000, month, day)
        except (ValueError, TypeError):
            return protect("[ngày chưa rõ, cần xác nhận lại]")
        return protect(f"ngày {day:02d}/{month:02d}" + (f"/{year:04d}" if year is not None else ""))

    text = DATE.sub(calendar, text)
    text = PARTIAL_DATE.sub(calendar, text)

    def phone(m):
        context = m.string[max(0, m.start() - 45):m.start()]
        if re.search(r"(?:căn cước|cccd|tài khoản|mã đơn|mã số thuế)[^.!?]{0,25}$", context):
            return m.group()
        words = re.findall(r"\w+", m.group())
        digits = "".join(DIGITS[w] for w in words)
        if not digits.startswith("0"):
            return m.group()
        if len(digits) == 10:
            return protect(digits)
        return protect("[số điện thoại chưa rõ, cần đọc lại]")

    text = PHONE_RUN.sub(phone, text)
    text = ORDER.sub(lambda m: "mã đơn " + protect("OD" + "".join(DIGITS[w] for w in m[1].split())), text)

    def address(m):
        value = number(m["number"])
        if re.match(r"\s+(?:ngày|giờ|máy|chiếc|cái|triệu|nghìn|tháng|tuần|đồng)\b", m.string[m.end():]):
            return m.group()
        # Do not consume a price or a year as an address fragment.
        if value is None or not 0 < value <= 9999 or "nghìn" in m["number"] or "ngàn" in m["number"]:
            return m.group()
        return m["label"] + " " + protect(str(value))

    text = ADDRESS.sub(address, text)
    text = re.sub(r"\b(?:b|bê)\s+hai\s+(?:b|bê)\b", lambda m: protect("B2B"), text)
    return text, restored
