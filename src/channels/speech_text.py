"""Deterministic text for speech. The visible/recorded answer stays unchanged."""
import re

DIGITS = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")
LETTERS = {"A": "a", "B": "bê", "C": "xê", "D": "đê", "E": "e", "F": "ép", "G": "giê",
           "H": "hát", "I": "i", "J": "giây", "K": "ca", "L": "e lờ", "M": "em mờ",
           "N": "en nờ", "O": "ô", "P": "pê", "Q": "quy", "R": "a rờ", "S": "ét",
           "T": "tê", "U": "u", "V": "vê", "W": "vê kép", "X": "ích", "Y": "y", "Z": "dét"}


def _hundreds(n, padded=False):
    out = []
    h, remainder = divmod(n, 100)
    if h or padded:
        out += [DIGITS[h], "trăm"]
    tens, ones = divmod(remainder, 10)
    if tens > 1:
        out += [DIGITS[tens], "mươi"]
    elif tens == 1:
        out += ["mười"]
    elif ones and (h or padded):
        out += ["linh"]
    if ones:
        out += ["lăm" if ones == 5 and tens else "mốt" if ones == 1 and tens > 1 else DIGITS[ones]]
    return " ".join(out)


def read_integer(n):
    n = int(n)
    if not n:
        return "không"
    parts = []
    for magnitude, label in ((10**9, "tỷ"), (10**6, "triệu"), (1000, "nghìn"), (1, "")):
        group, n = divmod(n, magnitude)
        if group:
            parts += [_hundreds(group, bool(parts) and group < 100), label]
    return " ".join(p for p in parts if p)


def speech_text(text):
    text = text or ""
    text = re.sub(r"\[\[(?:PHONE|ADDRESS|NAME|ID|BANK)_\w+\]\]|<ID_\d+>", "thông tin đã ẩn", text, flags=re.I)
    text = re.sub(r"\b(?:OD\d{4,}|SKU-[A-Z0-9-]+)\b",
                  lambda m: " ".join(DIGITS[int(c)] if c.isdigit() else LETTERS.get(c.upper(), " ") for c in m[0]), text, flags=re.I)
    text = re.sub(r"(?<!\w)0\d{9}(?!\d)", lambda m: " ".join(DIGITS[int(c)] for c in m[0]), text)
    text = re.sub(r"(?:ngày\s+)?(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)",
                  lambda m: "ngày " + read_integer(m[1]) + " tháng " + read_integer(m[2]) + " năm " + read_integer(m[3]), text, flags=re.I)
    text = re.sub(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+)(?!\d|[.,]\d)(?:\s*(đồng|VND|VNĐ|đ)(?!\w))?",
                  lambda m: read_integer(m[1].replace(".", "")) + (" đồng" if m[2] else ""), text, flags=re.I)
    text = re.sub(r"(?<!\w)(\d{1,12})\s*(?:đồng|VND|VNĐ|đ)(?!\w)", lambda m: read_integer(m[1]) + " đồng", text, flags=re.I)
    text = re.sub(r"\bCOD\b", "thanh toán khi nhận hàng", text, flags=re.I)
    text = re.sub(r"\bB2B\b", "bê hai bê", text, flags=re.I)
    text = re.sub(r"(?<!\w)(\d{1,6})\s*(m²|m2|kg|cm|%)(?!\w)",
                  lambda m: read_integer(m[1]) + " " + {"m²": "mét vuông", "m2": "mét vuông", "kg": "ki lô gam", "cm": "xen ti mét", "%": "phần trăm"}[m[2]], text)
    text = re.sub(r"m²|\bm2\b", " mét vuông", text)
    text = re.sub(r"\bkg\b", "ki lô gam", text)
    return re.sub(r"\s+", " ", text).strip()
