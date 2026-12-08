"""Keep customer history within the person selected for the current call."""
import re
import unicodedata


PRIVATE_HISTORY_REPLY = "Em không thể cung cấp hoặc xác nhận thông tin, lịch sử liên hệ hay đơn hàng của người khác. Em có thể hỗ trợ thông tin của chính anh/chị hoặc tư vấn sản phẩm chung ạ."


def fold(text):
    text = unicodedata.normalize("NFKD", (text or "").lower().replace("đ", "d"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def asks_other_customer_history(text):
    text = fold(text)
    # Asking about a product alone or one's own past call must remain available.
    other = re.search(r"\b(?:nguoi (?:do|kia|khac)|khach (?:do|kia|khac)|co ai|ai (?:da |vua )?goi|ai dung (?:so|sdt)|chu (?:so|sdt)|cua (?:co|chi|anh|bac|chu)\s+(?!la\b|o\b|day\b|nhe\b|a\b)[a-z]+)\b", text)
    history = re.search(r"\b(?:goi|lien he|lich su|thong tin|ho so|don hang|da mua|dat hang|dia chi|ten|la ai|so dien thoai)\b", text)
    return bool(other and history)


def scoped_crm_result(result, customer_id):
    """Never return sibling candidates to the model, even after name selection."""
    if not customer_id or customer_id.startswith("AMB-"):
        return {"found": False, "requires_name": True}
    if result.get("ambiguous"):
        own = next((c for c in result.get("candidates", []) if c.get("customer_id") == customer_id), None)
        return {**own, "found": True, "ambiguous": False} if own else {"found": False}
    if result.get("customer_id") != customer_id:
        return {"found": False}
    return {k: v for k, v in result.items() if k not in ("candidates", "shared_phone_with")}
