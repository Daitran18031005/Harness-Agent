"""REST API dành riêng cho trang khách hàng (Customer Portal) tại `/api/customer/...`.

Luồng xác thực & bảo mật:
- Phiên đăng nhập lưu trong SQLite `auth_sessions`, gửi qua cookie `HttpOnly` (`harness_cust_session`).
- Khi chưa đăng nhập:
  - Khung chat, lịch sử hội thoại, lịch sử đơn hàng và cài đặt cá nhân trả 401 (khung chat bị đóng băng trên UI).
  - Mục "Chính sách & Giảm giá" công khai vẫn truy cập tự do (không chứa tài liệu nội bộ / giá sàn / CT chưa bắt đầu).
- Khi khách nhập SĐT (`POST /api/customer/auth/check-phone`):
  - Đã có tài khoản web → `login`.
  - Chưa có tài khoản web nhưng có trong CRM hoặc lịch sử bộ nhớ (Hotline/Zalo/Fanpage) → `activate` (không lộ tên/lịch sử trước khi xác nhận tên + tạo mật khẩu, không cần OTP).
  - Không có trong hệ thống → `register` ("Số điện thoại này chưa đăng ký").
- Tuyệt đối không đưa mật khẩu hay số tài khoản ngân hàng vào prompt LLM, `memory_writes` hay trace.
"""
import json
import logging
import os
import re
import tempfile
import threading
import time
import unicodedata
import uuid
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Body, File, HTTPException, Query, Request, Response, UploadFile
from pydantic import BaseModel, Field

from monitoring.metrics import observe_turn
from src.channels.normalizer import InputChannel
from src.common.dates import normalize_call_date
from src.llm.cost_tracker import BudgetExceeded
from src.memory.policy_loader import load_policy_chunks
from src.tools.tool_impl import CRMTool

from .customer_store import CustomerPortalStore, DEFAULT_CUSTOMER_UI_PREFS, DEFAULT_UI_PREFS, normalize_phone
from .routes import _open_session, _pipeline
from .schemas import SessionCreate
from .scrub import scrub
from .sessions import tool_entry

logger = logging.getLogger("harness.api.customer")
router = APIRouter(prefix="/api/customer", tags=["customer"])

COOKIE_NAME = "harness_cust_session"
CODE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CATALOG_DIR = os.path.join(CODE_DIR, "BTC-Data-Vong1-TEAMS", "catalog")
DEFAULT_REF_DATE = "2026-10-15"

# Rate-limit nhẹ trong RAM cho auth endpoint (chống brute-force / dò SĐT), không ảnh hưởng lượt chat
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: Dict[str, List[float]] = defaultdict(list)
AUTH_RATE_LIMIT = 40
AUTH_RATE_WINDOW_S = 60.0

CUSTOMER_POLICY_TITLES = {
    "dieu-khoan-khuyen-mai.md": "Điều khoản khuyến mãi & giảm giá",
    "chinh-sach-doi-tra.md": "Chính sách đổi trả & hoàn tiền",
    "chinh-sach-bao-hanh.md": "Chính sách bảo hành",
    "chinh-sach-van-chuyen-thanh-toan.md": "Vận chuyển & Thanh toán (COD)",
    "faq.md": "Câu hỏi thường gặp (FAQ)",
    "thong-bao-lich-nghi.md": "Lịch nghỉ lễ & thời gian hỗ trợ",
    "bo-sung-tri-thuc.md": "Thông tin bổ sung",
}

STAFF_POLICY_TITLES = {
    **CUSTOMER_POLICY_TITLES,
    "playbook-telesale.md": "Playbook Telesale & Xử lý từ chối (Nội bộ)",
    "noi-quy-nhan-vien.md": "Nội quy nhân viên & Quy định báo giá (Nội bộ)",
    "ghi-chu-nhap-hang-NOI-BO.md": "Ghi chú nhập hàng & Giá sàn (Nội bộ)",
    "quy-trinh-cod-hoan-hang.md": "Quy trình COD & Hoàn hàng",
    "spec-gia-dung.md": "Thông số kỹ thuật — Ngành Gia dụng",
    "spec-thoi-trang-me-be.md": "Thông số kỹ thuật — Thời trang & Mẹ Bé",
}

CATEGORY_LABELS = {
    "gia-dung": "Ngành Gia dụng",
    "gia-dung/may-loc-khong-khi": "Máy lọc không khí",
    "gia-dung/may-loc-nuoc": "Máy lọc nước",
    "gia-dung/quat": "Quạt điện & Quạt tháp",
    "gia-dung/noi-chien": "Nồi chiên không dầu",
    "gia-dung/combo": "Combo gia dụng tiết kiệm",
    "gia-dung/phu-kien": "Phụ kiện & Màng lọc gia dụng",
    "thoi-trang": "Ngành Thời trang & Thể thao",
    "thoi-trang/giay": "Giày chạy bộ & Thời trang",
    "thoi-trang/ao-khoac": "Áo khoác & Giữ nhiệt",
    "thoi-trang/phu-kien": "Phụ kiện thể thao",
    "me-be": "Ngành Mẹ & Bé",
}

CATEGORY_LABELS_EN = {
    "gia-dung": "Home Appliances",
    "gia-dung/may-loc-khong-khi": "Air Purifiers",
    "gia-dung/may-loc-nuoc": "Water Purifiers",
    "gia-dung/quat": "Standing & Tower Fans",
    "gia-dung/noi-chien": "Air Fryers",
    "gia-dung/combo": "Home Value Combos",
    "gia-dung/phu-kien": "Filters & Home Accessories",
    "thoi-trang": "Fashion & Sportswear",
    "thoi-trang/giay": "Running & Lifestyle Shoes",
    "thoi-trang/ao-khoac": "Jackets & Outerwear",
    "thoi-trang/phu-kien": "Sports Accessories",
    "me-be": "Mother & Baby",
}

PRODUCT_ASSETS_DIR = os.path.join(CODE_DIR, "ui", "customer", "assets", "products")

STATUS_LABELS = {
    "created": "Chờ giao hàng",
    "shipping": "Đang giao hàng",
    "delivered": "Đã giao thành công",
    "pickup_scheduled": "Đang xử lý đổi/trả",
    "updated": "Đã cập nhật",
    "cancelled": "Đã hủy",
}

PURCHASED_STATUSES = frozenset({"delivered"})
SHIPPING_STATUSES = frozenset({"shipping", "created", "pickup_scheduled", "updated"})

OUTCOME_LABELS = {
    "chot_don": "Đã chốt đơn",
    "hen_goi_lai": "Hẹn gọi lại",
    "chuyen_may": "Chuyển chuyên viên",
    "ngat_cuoc": "Tạm dừng",
    "tu_van": "Đã tư vấn",
}

SLOT_LABELS: Dict[str, str] = {
    "customer_name": "Tên khách hàng",
    "honorific": "Cách xưng hô",
    "room_area_m2": "Diện tích phòng (m²)",
    "has_children": "Nhà có trẻ nhỏ",
    "budget_vnd": "Ngân sách dự kiến",
    "product_advised": "Sản phẩm đang tư vấn",
    "price_quoted_vnd": "Giá đã báo",
    "blocker": "Rào cản / Lý do cân nhắc",
    "order_id": "Mã đơn hàng",
    "variant_sku": "Biến thể đã chọn",
    "size": "Kích cỡ (Size)",
    "color": "Màu sắc",
    "promo_code": "Mã khuyến mãi",
    "competitor_price_vnd": "Giá đối thủ khách nêu",
    "objection": "Ý kiến phản đối",
    "shipping_address": "Địa chỉ giao hàng",
    "payment_method": "Hình thức thanh toán",
    "channels_seen": "Kênh đã liên hệ",
}

BLOCKER_LABELS: Dict[str, str] = {
    "can hoi chong": "Cần hỏi chồng / người nhà trước khi quyết",
    "so sanh gia": "Đang so sánh giá với nơi khác",
    "het hang": "Sản phẩm tạm hết hàng",
    "ambiguous_identity": "Số điện thoại dùng chung nhiều thành viên",
    "cho con gai quyet": "Chờ con gái quyết định",
    "cho con trai quyet": "Chờ con trai quyết định",
    "cho nguoi nha quyet": "Chờ người nhà quyết định",
    "can hoi vo": "Cần hỏi vợ trước khi quyết",
}

CHANNEL_LABELS: Dict[str, str] = {
    "web_chat": "Web Chat",
    "hotline": "Hotline",
    "zalo": "Zalo",
    "fanpage": "Fanpage",
}

CUSTOMER_ASR_SUFFIXES = (".wav", ".mp3", ".m4a", ".ogg", ".webm")
CUSTOMER_ASR_MAX_BYTES = 25 * 1024 * 1024

_CRM_READER = CRMTool()


# ------------------------------------------------------------------ Pydantic Schemas
class PhoneCheckRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=20)


class ActivateRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=20)
    confirm_name: str = Field(..., min_length=1, max_length=80)
    password: str = Field(..., min_length=6, max_length=128)
    email: Optional[str] = Field(None, max_length=120)


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    phone: str = Field(..., min_length=8, max_length=20)
    password: str = Field(..., min_length=6, max_length=128)
    shipping_address: str = Field(..., min_length=4, max_length=250)
    email: Optional[str] = Field(None, max_length=120)
    bank_account: Optional[str] = Field(None, max_length=40)


class LoginRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=20)
    password: str = Field(..., min_length=1, max_length=128)


class AccountUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=80)
    email: Optional[str] = Field(None, max_length=120)
    shipping_address: Optional[str] = Field(None, max_length=250)
    bank_account: Optional[str] = Field(None, max_length=40)
    ui_prefs: Optional[Dict[str, Any]] = None


class CustomerChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    channel: str = Field("web_chat", description="web_chat | hotline | zalo | fanpage")
    call_date: Optional[str] = None
    message: str = Field(..., min_length=1)
    is_audio: bool = False


class CustomerConversationCreate(BaseModel):
    channel: str = Field("web_chat")
    call_date: Optional[str] = None


class HandoffRequestBody(BaseModel):
    reason: Optional[str] = Field(None, max_length=300)


# ------------------------------------------------------------------ Helpers
def _store(request: Request) -> CustomerPortalStore:
    return request.app.state.customer_store


def _fold(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (text or "").replace("đ", "d").replace("Đ", "D"))
    cleaned = "".join(c for c in nfkd if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", cleaned)).strip()


def _name_matches(input_name: str, record_name: str) -> bool:
    """So khớp tên linh hoạt: không phân biệt dấu/hoa thường, bỏ danh xưng 'anh/chị/cô/chú', khớp tên chính ('Hoa' == 'Nguyễn Thị Hoa')."""
    honorifics = {"anh", "chi", "co", "chu", "bac", "em", "ong", "ba"}
    in_toks = [t for t in _fold(input_name).split() if t not in honorifics]
    rec_toks = [t for t in _fold(record_name).split() if t not in honorifics]
    if not in_toks or not rec_toks:
        return False
    in_str, rec_str = " ".join(in_toks), " ".join(rec_toks)
    return in_str == rec_str or in_toks[-1] == rec_toks[-1] or rec_str in in_str or in_str in rec_str


def _check_rate_limit(request: Request, bucket_prefix: str) -> None:
    if os.environ.get("DISABLE_AUTH_RATE_LIMIT", "").lower() in ("1", "true", "on"):
        return
    ip = (request.client.host if request.client else None) or "local"
    if ip == "testclient":
        return
    key = f"{bucket_prefix}:{ip}"
    now = time.monotonic()
    with _RATE_LOCK:
        hits = [t for t in _RATE_BUCKETS[key] if now - t < AUTH_RATE_WINDOW_S]
        if len(hits) >= AUTH_RATE_LIMIT:
            raise HTTPException(429, "Bạn thao tác quá nhanh, vui lòng thử lại sau 1 phút.")
        hits.append(now)
        _RATE_BUCKETS[key] = hits


def _validate_phone(raw: str) -> str:
    phone = normalize_phone(raw)
    if not re.fullmatch(r"0\d{9}", phone):
        raise HTTPException(422, "Số điện thoại phải gồm 10 chữ số và bắt đầu bằng số 0.")
    return phone


def _validate_email(email: Optional[str]) -> Optional[str]:
    clean = (email or "").strip()
    if not clean:
        return None
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", clean):
        raise HTTPException(422, "Địa chỉ email không đúng định dạng.")
    return clean


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=7 * 24 * 3600,
        path="/",
    )


def _current_account(request: Request) -> Optional[Dict[str, Any]]:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        auth = request.headers.get("authorization") or ""
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
    return _store(request).get_account_by_token(token)


def _require_account(request: Request) -> Dict[str, Any]:
    acc = _current_account(request)
    if acc is None:
        raise HTTPException(401, "Hãy đăng ký / đăng nhập trước khi sử dụng.")
    return acc


def _lookup_prior_customer(request: Request, phone: str) -> Dict[str, Any]:
    """Kiểm tra khách đã từng liên hệ qua Hotline / Zalo / Fanpage chưa (CRM read-only + mcp-memory).
    Không giữ khóa pipeline lâu cho CRM read-only; trả nội bộ (KHÔNG trả thô cho client ở bước check-phone)."""
    crm = _CRM_READER.get_customer(phone=phone)
    if crm.get("found"):
        if crm.get("ambiguous"):
            return {"found": True, "ambiguous": True, "candidates": crm.get("candidates") or []}
        return {
            "found": True,
            "ambiguous": False,
            "candidates": [
                {
                    "customer_id": crm.get("customer_id"),
                    "name": crm.get("name"),
                    "honorific": crm.get("honorific"),
                }
            ],
        }
    # Không có trong CRM seed → kiểm tra bộ nhớ mcp-memory (khách từng gọi/chat qua hotline/zalo/fanpage)
    p = _pipeline(request)
    try:
        identity, brief = p.preview_brief(phone, InputChannel.HOTLINE, DEFAULT_REF_DATE)
        has_history = bool(
            brief.previous_calls_count > 0
            or (brief.customer_name and brief.customer_name != "Quý khách")
            or bool(brief.profile_facts)
        )
        if has_history and not identity.is_ambiguous:
            return {
                "found": True,
                "ambiguous": False,
                "candidates": [
                    {
                        "customer_id": identity.customer_id,
                        "name": brief.customer_name if brief.customer_name != "Quý khách" else "",
                        "honorific": brief.honorific,
                    }
                ],
            }
    except Exception:
        logger.debug("[customer_auth] không kiểm tra được preview_brief cho %s", phone[:4] + "****", exc_info=True)

    store = _store(request)
    prior_conv = store.find_active_handoff(phone)
    if prior_conv is None:
        convs = store.list_conversations(contact_id=phone, limit=1)
        prior_conv = convs[0] if convs else None
    if prior_conv is not None:
        raw_name = (prior_conv.get("customer_name") or "").strip()
        cname = "" if raw_name in ("", "Quý khách", "Khách gọi hotline") else raw_name
        return {
            "found": True,
            "ambiguous": False,
            "candidates": [
                {
                    "customer_id": prior_conv.get("customer_id"),
                    "name": cname,
                    "honorific": prior_conv.get("honorific"),
                }
            ],
        }
    return {"found": False, "ambiguous": False, "candidates": []}


def _sync_profile_to_memory(
    request: Request,
    phone: str,
    customer_id: Optional[str],
    name: Optional[str],
    shipping_address: Optional[str],
) -> Optional[str]:
    """Đồng bộ TÊN & ĐỊA CHỈ GIAO HÀNG (KHÔNG BAO GIỜ đồng bộ mật khẩu hay STK ngân hàng) vào mcp-memory."""
    p = _pipeline(request)
    with p.lock:
        try:
            if not customer_id:
                identity, _ = p.preview_brief(phone, InputChannel.WEB_CHAT, DEFAULT_REF_DATE)
                if not identity.is_ambiguous:
                    customer_id = identity.customer_id
            if not customer_id:
                return None
            p.memory.begin_turn("web_account#turn1", call_date=DEFAULT_REF_DATE, channel="web_chat")
            try:
                if name:
                    p.memory.set_profile_fact(customer_id, "customer_name", name.strip(), session_id="WEB-ACCOUNT", observed_on=DEFAULT_REF_DATE)
                if shipping_address:
                    p.memory.set_profile_fact(customer_id, "shipping_address", shipping_address.strip(), session_id="WEB-ACCOUNT", observed_on=DEFAULT_REF_DATE)
                p.memory.drain_writes()
            except Exception:
                p.memory.abort_turn()
                raise
            return customer_id
        except Exception:
            logger.debug("[customer_auth] bỏ qua sync memory cho %s", customer_id, exc_info=True)
            return customer_id


@lru_cache(maxsize=1)
def _catalog_maps() -> Dict[str, Any]:
    products_path = os.path.join(CATALOG_DIR, "products.json")
    sku_names: Dict[str, str] = {}
    ref_date = DEFAULT_REF_DATE
    if os.path.exists(products_path):
        with open(products_path, encoding="utf-8") as fh:
            data = json.load(fh)
        ref_date = data.get("reference_date") or DEFAULT_REF_DATE
        for p in data.get("products", []):
            sku_names[p["sku"]] = p["name"]
            for v in p.get("variants", []):
                bits = [str(v.get("size") or ""), str(v.get("color") or "")]
                suffix = " / ".join(b for b in bits if b)
                sku_names[v["variant_sku"]] = f"{p['name']} ({suffix})" if suffix else p["name"]
    return {"sku_names": sku_names, "reference_date": ref_date}


def _product_display(sku: Optional[str]) -> str:
    if not sku:
        return "Sản phẩm"
    return _catalog_maps()["sku_names"].get(sku, sku)


def _load_promotions_file() -> Dict[str, Any]:
    path = os.path.join(CATALOG_DIR, "promotions.json")
    if not os.path.exists(path):
        return {"reference_date": DEFAULT_REF_DATE, "promotions": []}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _format_applies_to(targets: List[str]) -> List[str]:
    names = _catalog_maps()["sku_names"]
    out = []
    for t in targets or []:
        if t == "*":
            out.append("Toàn bộ sản phẩm")
        elif t.startswith("category:"):
            cat = t.split(":", 1)[1]
            out.append(CATEGORY_LABELS.get(cat, cat))
        else:
            out.append(names.get(t, t))
    return out


def _format_conditions(promo: Dict[str, Any]) -> List[str]:
    cond = promo.get("conditions") or {}
    notes = []
    if promo.get("min_order_vnd"):
        notes.append(f"Đơn tối thiểu {int(promo['min_order_vnd']):,}đ".replace(",", "."))
    if cond.get("min_qty"):
        notes.append(f"Mua từ {cond['min_qty']} sản phẩm cùng đơn")
    if cond.get("region"):
        region_map = {"bac": "miền Bắc", "trung": "miền Trung", "nam": "miền Nam"}
        rnames = [region_map.get(r, r) for r in cond["region"]]
        notes.append("Khu vực " + ", ".join(rnames))
    if cond.get("once_per_customer"):
        notes.append("Áp dụng 1 lần / khách hàng")
    if cond.get("exclude_variant_size"):
        sizes = ", ".join(str(s) for s in cond["exclude_variant_size"])
        notes.append(f"Không áp dụng size {sizes}")
    if cond.get("requires_owned_sku"):
        notes.append(f"Yêu cầu đã từng mua {_product_display(cond['requires_owned_sku'])}")
    if promo.get("stackable"):
        notes.append("Có thể cộng dồn với ưu đãi khác")
    return notes


def _episode_to_conv(ep: Any, contact_id: str, customer_id: str) -> Dict[str, Any]:
    prod = _product_display(ep.product_advised) if ep.product_advised else None
    title = ep.customer_goal or (f"Tư vấn {prod}" if prod else f"Cuộc gọi {ep.call_date}")
    if len(title) > 44:
        title = title[:43].rstrip() + "…"
    return {
        "conversation_id": f"ep::{customer_id}::{ep.session_id}",
        "contact_id": contact_id,
        "customer_id": customer_id,
        "channel": ep.channel or "hotline",
        "call_date": ep.call_date or DEFAULT_REF_DATE,
        "title": title,
        "updated_at": ep.call_date or DEFAULT_REF_DATE,
        "created_at": ep.call_date or DEFAULT_REF_DATE,
        "ended": True,
        "source": "memory_episode",
        "outcome": OUTCOME_LABELS.get(ep.outcome or "", ep.outcome or ""),
        "summary": ep.summary or "",
        "product_name": prod,
        "price_quoted_vnd": ep.price_quoted_vnd,
        "message_count": 0,
    }


def _normalize_order(raw: Dict[str, Any], source: str) -> Dict[str, Any]:
    sku = raw.get("sku")
    lines_raw = raw.get("lines") or []
    lines = []
    for ln in lines_raw:
        lsku = ln.get("sku")
        lines.append({
            "sku": lsku,
            "product_name": _product_display(lsku),
            "qty": int(ln.get("qty") or 1),
            "price_vnd": ln.get("price_vnd"),
        })
    if not lines and sku:
        lines.append({
            "sku": sku,
            "product_name": raw.get("product_name") or _product_display(sku),
            "qty": int(raw.get("qty") or 1),
            "price_vnd": raw.get("price_vnd") or raw.get("total_vnd"),
        })
    total = raw.get("total_vnd")
    if total is None:
        total = raw.get("price_vnd")
    status_code = raw.get("status") or "created"
    return {
        "order_id": raw.get("order_id"),
        "sku": sku,
        "product_name": raw.get("product_name") or _product_display(sku),
        "qty": int(raw.get("qty") or len(lines) or 1),
        "total_vnd": total,
        "payment": raw.get("payment") or "COD",
        "status": status_code,
        "status_label": STATUS_LABELS.get(status_code, status_code),
        "created_on": raw.get("created_on") or raw.get("date"),
        "estimated_delivery": raw.get("estimated_delivery"),
        "tracking": raw.get("tracking"),
        "promos": list(raw.get("promos") or []),
        "lines": lines,
        "source": source,
    }


def _sanitize_ui_prefs(prefs: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if prefs is None:
        return None
    allowed_fonts = {"system", "clean", "serif", "mono"}
    allowed_sizes = {"sm", "md", "lg", "xl"}
    allowed_bgs = {"pure_black", "charcoal", "midnight", "plum", "light", "custom"}
    allowed_langs = {"vi", "en"}
    out: Dict[str, Any] = {}
    if isinstance(prefs.get("accent"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", prefs["accent"]):
        out["accent"] = prefs["accent"]
    if prefs.get("font_family") in allowed_fonts:
        out["font_family"] = prefs["font_family"]
    if prefs.get("font_size") in allowed_sizes:
        out["font_size"] = prefs["font_size"]
    if prefs.get("chat_bg") in allowed_bgs:
        out["chat_bg"] = prefs["chat_bg"]
    if isinstance(prefs.get("custom_bg"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", prefs["custom_bg"]):
        out["custom_bg"] = prefs["custom_bg"]
    if prefs.get("lang") in allowed_langs:
        out["lang"] = prefs["lang"]
    return out


# ------------------------------------------------------------------ AUTH ENDPOINTS
@router.get("/auth/me")
def auth_me(request: Request) -> Dict[str, Any]:
    acc = _current_account(request)
    if acc is None:
        return {
            "authenticated": False,
            "account": None,
            "reference_date": _catalog_maps()["reference_date"],
            "default_ui_prefs": DEFAULT_CUSTOMER_UI_PREFS,
        }
    return {
        "authenticated": True,
        "account": acc,
        "reference_date": _catalog_maps()["reference_date"],
    }


@router.post("/auth/check-phone")
def auth_check_phone(body: PhoneCheckRequest, request: Request) -> Dict[str, Any]:
    """Bước 1: kiểm tra SĐT. KHÔNG trả tên/địa chỉ/lịch sử của khách trước khi đăng nhập hoặc xác minh tên."""
    _check_rate_limit(request, "check")
    phone = _validate_phone(body.phone)
    store = _store(request)
    if store.get_account_by_phone(phone):
        return {
            "status": "login",
            "phone": phone,
            "message": "Số điện thoại đã có tài khoản. Vui lòng nhập mật khẩu để đăng nhập.",
        }
    prior = _lookup_prior_customer(request, phone)
    if prior["found"]:
        return {
            "status": "activate",
            "phone": phone,
            "is_ambiguous": prior["ambiguous"],
            "message": (
                "Hệ thống tìm thấy lịch sử liên hệ trước đây của số điện thoại này. "
                "Vui lòng xác nhận tên của bạn và tạo mật khẩu để tiếp tục trò chuyện."
            ),
        }
    return {
        "status": "register",
        "phone": phone,
        "message": "Số điện thoại này chưa đăng ký. Bạn có muốn tạo tài khoản mới không?",
    }


@router.post("/auth/activate")
def auth_activate(body: ActivateRequest, request: Request, response: Response) -> Dict[str, Any]:
    """Kích hoạt tài khoản web cho khách đã từng gọi điện / chat Zalo / Fanpage (xác nhận tên + tạo mật khẩu + email tùy chọn)."""
    _check_rate_limit(request, "activate")
    phone = _validate_phone(body.phone)
    email = _validate_email(body.email)
    store = _store(request)
    if store.get_account_by_phone(phone):
        raise HTTPException(409, "Số điện thoại này đã được kích hoạt tài khoản. Vui lòng đăng nhập.")
    prior = _lookup_prior_customer(request, phone)
    if not prior["found"]:
        raise HTTPException(404, "Số điện thoại này chưa có lịch sử trong hệ thống. Vui lòng đăng ký tài khoản mới.")

    candidates = prior["candidates"]
    matched = None
    for cand in candidates:
        cname = cand.get("name") or ""
        if not cname or _name_matches(body.confirm_name, cname):
            matched = cand
            break
    if matched is None:
        raise HTTPException(403, "Tên xác nhận chưa khớp với hồ sơ đã liên hệ trước đó. Vui lòng kiểm tra lại.")

    final_name = matched.get("name") or body.confirm_name.strip()
    acc = store.create_account(
        phone=phone,
        password=body.password,
        name=final_name,
        honorific=matched.get("honorific"),
        email=email,
        customer_id=matched.get("customer_id"),
        channel="web_chat",
    )
    sid = store.create_auth_session(acc["account_id"])
    _set_auth_cookie(response, sid)
    return {"authenticated": True, "account": acc}


@router.post("/auth/register")
def auth_register(body: RegisterRequest, request: Request, response: Response) -> Dict[str, Any]:
    """Đăng ký tài khoản mới: Tên, SĐT, Mật khẩu, Địa chỉ giao hàng, Email (tùy chọn), Tài khoản ngân hàng (tùy chọn)."""
    _check_rate_limit(request, "register")
    phone = _validate_phone(body.phone)
    email = _validate_email(body.email)
    store = _store(request)
    if store.get_account_by_phone(phone):
        raise HTTPException(409, "Số điện thoại này đã được đăng ký. Vui lòng đăng nhập.")
    prior = _lookup_prior_customer(request, phone)
    if prior["found"]:
        raise HTTPException(409, "Số điện thoại này đã có lịch sử liên hệ trước đó. Vui lòng dùng mục kích hoạt tài khoản.")

    cid = _sync_profile_to_memory(request, phone, None, body.name, body.shipping_address)
    acc = store.create_account(
        phone=phone,
        password=body.password,
        name=body.name.strip(),
        email=email,
        shipping_address=body.shipping_address.strip(),
        bank_account=body.bank_account,
        customer_id=cid,
        channel="web_chat",
    )
    sid = store.create_auth_session(acc["account_id"])
    _set_auth_cookie(response, sid)
    return {"authenticated": True, "account": acc}


@router.post("/auth/login")
def auth_login(body: LoginRequest, request: Request, response: Response) -> Dict[str, Any]:
    _check_rate_limit(request, "login")
    phone = _validate_phone(body.phone)
    store = _store(request)
    acc = store.authenticate(phone, body.password)
    if acc is None:
        raise HTTPException(401, "Số điện thoại hoặc mật khẩu không đúng.")
    sid = store.create_auth_session(acc["account_id"])
    _set_auth_cookie(response, sid)
    # tài khoản seed/tạo ngoài luồng đăng ký chưa có địa chỉ trong bộ nhớ → agent không xác nhận được "giao địa chỉ cũ"; không ghi đè địa chỉ khách đã nói trong chat
    cid = acc.get("customer_id")
    if cid and acc.get("shipping_address") and not _pipeline(request).memory.get_profile_facts(cid).get("shipping_address"):
        _sync_profile_to_memory(request, phone, cid, None, acc["shipping_address"])
    return {"authenticated": True, "account": acc}


@router.post("/auth/logout")
def auth_logout(request: Request, response: Response) -> Dict[str, Any]:
    token = request.cookies.get(COOKIE_NAME)
    _store(request).delete_auth_session(token)
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"authenticated": False}


@router.patch("/account")
def update_my_account(body: AccountUpdateRequest, request: Request) -> Dict[str, Any]:
    acc = _require_account(request)
    email = _validate_email(body.email) if body.email is not None else None
    prefs = _sanitize_ui_prefs(body.ui_prefs)
    updated = _store(request).update_account(
        acc["account_id"],
        name=body.name,
        email=email if body.email is not None else None,
        shipping_address=body.shipping_address,
        bank_account=body.bank_account,
        ui_prefs=prefs,
    )
    if updated is None:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    if body.name is not None or body.shipping_address is not None:
        new_cid = _sync_profile_to_memory(request, updated["phone"], updated.get("customer_id"), updated["name"], updated.get("shipping_address"))
        if new_cid and new_cid != updated.get("customer_id"):
            updated = _store(request).update_account(acc["account_id"], customer_id=new_cid) or updated
    return {"account": updated}


# ------------------------------------------------------------------ CONVERSATIONS & CHAT (AUTH REQUIRED)
@router.get("/conversations")
def list_customer_conversations(
    request: Request,
    call_date: Optional[str] = Query(None),
) -> Dict[str, Any]:
    acc = _require_account(request)
    store = _store(request)
    phone = acc["phone"]
    cid = acc.get("customer_id")

    items = store.list_conversations(contact_id=phone, customer_id=cid, limit=40)
    # Gộp lịch sử cuộc gọi trước đây (Hotline/Zalo/Fanpage) từ mcp-memory
    if cid:
        try:
            tl = _pipeline(request).timeline(cid)
            episodes = tl.get("episodes") or []
            known_keys = {(it.get("call_date"), it.get("channel")) for it in items}
            for ep in reversed(episodes):
                if (ep.call_date, ep.channel) not in known_keys:
                    items.append(_episode_to_conv(ep, phone, cid))
        except Exception:
            logger.debug("[customer] không tải được episodes từ timeline cho %s", cid, exc_info=True)
    scrubbed_items = []
    for it in items:
        orig_cid = it.get("conversation_id")
        orig_sid = it.get("session_id")
        sc = scrub(it)
        if orig_cid is not None:
            sc["conversation_id"] = orig_cid
        if orig_sid is not None:
            sc["session_id"] = orig_sid
        scrubbed_items.append(sc)
    return {"conversations": scrubbed_items}


@router.post("/conversations")
def create_customer_conversation(body: CustomerConversationCreate, request: Request) -> Dict[str, Any]:
    acc = _require_account(request)
    cdate = normalize_call_date(body.call_date) if body.call_date else _catalog_maps()["reference_date"]
    if cdate is None:
        raise HTTPException(422, "call_date không hợp lệ (cần YYYY-MM-DD)")
    conv = _store(request).create_conversation(
        contact_id=acc["phone"],
        channel=body.channel,
        call_date=cdate,
        customer_id=acc.get("customer_id"),
        customer_name=acc.get("name"),
        honorific=acc.get("honorific"),
    )
    return {"conversation": scrub(conv)}


@router.get("/conversations/{conversation_id:path}")
def get_customer_conversation(conversation_id: str, request: Request) -> Dict[str, Any]:
    acc = _require_account(request)
    if conversation_id.startswith("ep::"):
        parts = conversation_id.split("::", 2)
        if len(parts) != 3:
            raise HTTPException(404, "Không tìm thấy cuộc trò chuyện")
        cid, sess_id = parts[1], parts[2]
        if cid != acc.get("customer_id"):
            raise HTTPException(403, "Bạn không có quyền xem lịch sử cuộc gọi này.")
        tl = _pipeline(request).timeline(cid)
        ep = next((e for e in (tl.get("episodes") or []) if e.session_id == sess_id), None)
        if ep is None:
            raise HTTPException(404, "Không tìm thấy lịch sử cuộc gọi")
        conv = _episode_to_conv(ep, acc["phone"], cid)
        summary_lines = []
        if ep.customer_goal:
            summary_lines.append(f"Nhu cầu: {ep.customer_goal}")
        if ep.product_advised:
            summary_lines.append(f"Sản phẩm đã tư vấn: {_product_display(ep.product_advised)}")
        if ep.price_quoted_vnd:
            summary_lines.append(f"Giá đã báo: {int(ep.price_quoted_vnd):,}đ".replace(",", "."))
        if ep.summary:
            summary_lines.append(f"Tóm tắt: {ep.summary}")
        conv["messages"] = [
            {
                "id": 1,
                "role": "assistant",
                "content": "\n".join(summary_lines) or "Lịch sử cuộc tư vấn trước đây của bạn đã được lưu trong hệ thống.",
                "created_at": ep.call_date or "",
            }
        ]
        return {"conversation": scrub(conv)}

    conv = _store(request).get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện")
    if conv["contact_id"] != acc["phone"] and (not acc.get("customer_id") or conv.get("customer_id") != acc.get("customer_id")):
        raise HTTPException(403, "Bạn không có quyền xem cuộc trò chuyện này.")
    # Khách đã xác thực xem lại chính hội thoại của mình: giữ nguyên nội dung tin nhắn (chỉ che CCCD/STK 9-14 số không phải SĐT),
    # không che nhầm SĐT trong câu đọc lại đơn của chính khách, và ẩn gợi ý/brief nội bộ của nhân viên.
    msgs = conv.pop("messages", [])
    orig_cid = conv.get("conversation_id")
    orig_sid = conv.get("session_id")
    conv.pop("handoff_brief", None)
    conv.pop("last_suggestion", None)
    conv.pop("last_call_brief", None)
    safe_conv = scrub(conv)
    if orig_cid is not None:
        safe_conv["conversation_id"] = orig_cid
    if orig_sid is not None:
        safe_conv["session_id"] = orig_sid
    pii_strict = re.compile(r"(?<!\d)(?!0\d{9}(?!\d))\d{9,14}(?!\d)")
    safe_conv["messages"] = [{**m, "content": pii_strict.sub("[ĐÃ BẢO MẬT]", m.get("content") or "")} for m in msgs]
    return {"conversation": safe_conv}


@router.delete("/conversations/{conversation_id}")
def delete_customer_conversation(conversation_id: str, request: Request) -> Dict[str, Any]:
    acc = _require_account(request)
    if conversation_id.startswith("ep::"):
        raise HTTPException(400, "Lịch sử cuộc gọi tổng đài đã chốt không thể xóa tại đây")
    conv = _store(request).get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện")
    if conv["contact_id"] != acc["phone"] and (not acc.get("customer_id") or conv.get("customer_id") != acc.get("customer_id")):
        raise HTTPException(403, "Bạn không có quyền xóa cuộc trò chuyện này.")
    _store(request).delete_conversation(conversation_id)
    return {"deleted": True, "conversation_id": conversation_id}


def _record_created_orders(store: CustomerPortalStore, tool_calls: List[Dict[str, Any]], contact_id: str, customer_id: Optional[str], call_date: str) -> None:
    for tc in tool_calls or []:
        name = tc.get("name") or tc.get("tool")
        args = tc.get("args") or {}
        res = tc.get("result") or {}
        if not isinstance(res, dict) or res.get("error"):
            continue
        if name == "order.create" and res.get("order_id"):
            lines = args.get("lines") or []
            sku = args.get("sku") or (lines[0].get("sku") if lines else None)
            qty = int(args.get("qty") or sum(int(l.get("qty") or 1) for l in lines) or 1)
            store.upsert_order(
                order_id=res["order_id"],
                contact_id=contact_id,
                customer_id=customer_id,
                sku=sku,
                product_name=_product_display(sku),
                qty=qty,
                total_vnd=res.get("total_vnd") or args.get("price_vnd"),
                payment=args.get("payment") or "COD",
                status=res.get("status") or "created",
                created_on=args.get("on") or call_date,
                estimated_delivery=res.get("estimated_delivery"),
                promos=[args["promo_code"]] if args.get("promo_code") else [],
                details={"lines": lines, "needs_confirmation_call": bool(res.get("needs_confirmation_call"))},
            )
        elif name == "order.update" and res.get("order_id"):
            store.upsert_order(
                order_id=res["order_id"],
                contact_id=contact_id,
                customer_id=customer_id,
                sku=res.get("new_variant_sku"),
                product_name=_product_display(res.get("new_variant_sku")) if res.get("new_variant_sku") else None,
                status=res.get("status") or "updated",
                details={"last_update": scrub(res)},
            )


def _detect_handoff_tool_call(tool_calls: List[Dict[str, Any]]) -> Optional[Tuple[str, Dict[str, Any]]]:
    """Phát hiện tool `handoff.transfer` thành công trong lượt chạy của Agent Core."""
    for tc in tool_calls or []:
        name = tc.get("name") or tc.get("tool")
        res = tc.get("result") or {}
        if name == "handoff.transfer" and isinstance(res, dict) and not res.get("error") and res.get("ticket_id"):
            args = tc.get("args") or {}
            tool_brief = args.get("brief") if isinstance(args.get("brief"), dict) else {}
            return str(res["ticket_id"]), tool_brief
    return None


def build_handoff_brief_snapshot(
    request: Request,
    contact: str,
    channel: InputChannel,
    call_date: str,
    account: Optional[Dict[str, Any]] = None,
    tool_brief: Optional[Dict[str, Any]] = None,
    call_brief_dict: Optional[Dict[str, Any]] = None,
    extra_reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Tổng hợp snapshot Call Brief + lý do hand-off để lưu DB cho nhân viên bán hàng."""
    cb = dict(call_brief_dict or {})
    if not cb:
        p = _pipeline(request)
        try:
            _, b = p.preview_brief(contact, channel, call_date)
            cb = b.to_dict()
        except Exception:
            cb = {}

    tb = dict(tool_brief or {})
    sku = tb.get("product_advised") or cb.get("product_advised")
    acc = account or {}
    snap = {
        **cb,
        "phone": contact,
        "customer_name": (acc.get("name") or tb.get("customer_name") or cb.get("customer_name") or "Quý khách"),
        "honorific": (acc.get("honorific") or cb.get("honorific") or "anh/chị"),
        "product_advised": sku,
        "product_name": _product_display(sku) if sku else None,
        "price_quoted_vnd": tb.get("price_quoted_vnd") or cb.get("price_quoted_vnd"),
        "escalation_reason": extra_reason or tb.get("escalation_reason") or cb.get("blocker") or "Cần nhân viên hỗ trợ trực tiếp",
        "conversation_summary": tb.get("conversation_summary") or "",
        "open_questions": list(tb.get("open_questions") or []),
        "next_action": tb.get("next_action") or "Nhân viên tiếp nhận và hỗ trợ trực tiếp khách hàng",
        "shipping_address": acc.get("shipping_address") or (cb.get("profile_facts") or {}).get("shipping_address") or "",
        "email": acc.get("email") or "",
    }
    return snap


def _collect_turn_tool_entries(p: Any, start_idx: int, result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Thu thập toàn bộ tool MCP đã chạy trong lượt (audit_log) + các tool ngoài MCP (vd search_policy), đã che PII."""
    entries = [tool_entry(a) for a in p.mcp_gateway.audit_log[start_idx:]]
    remaining_mcp: Dict[str, int] = {}
    for e in entries:
        t = e.get("tool") or ""
        remaining_mcp[t] = remaining_mcp.get(t, 0) + 1
    now_iso = datetime.now().isoformat(timespec="seconds")
    for tc in result.get("tool_calls") or []:
        tname = tc.get("name") or tc.get("tool")
        if not tname:
            continue
        if remaining_mcp.get(tname, 0) > 0:
            remaining_mcp[tname] -= 1
            continue
        entries.append(scrub({
            "call_id": None,
            "timestamp": now_iso,
            "tool": tname,
            "caller": "LLMOrchestrator",
            "args": tc.get("args") or {},
            "result": tc.get("result") or {},
            "duration_ms": None,
        }))
    return entries


def _enrich_customer_call_brief(raw_brief: Dict[str, Any], acc: Dict[str, Any]) -> Dict[str, Any]:
    """Chuẩn hóa Call Brief kèm tên sản phẩm và nhãn tiếng Việt dễ đọc (ẩn mật khẩu/STK)."""
    b = dict(raw_brief or {})
    sku = b.get("product_advised") or (b.get("profile_facts") or {}).get("product_advised")
    blocker = b.get("blocker") or (b.get("profile_facts") or {}).get("blocker")
    must_not_ask = list(dict.fromkeys(b.get("must_not_ask") or []))
    must_carry_over = list(dict.fromkeys(b.get("must_carry_over") or []))
    return {
        **b,
        "phone": acc.get("phone") or b.get("phone") or "",
        "customer_name": (
            b.get("customer_name")
            if b.get("customer_name") not in (None, "", "Quý khách")
            else (acc.get("name") or "Quý khách")
        ),
        "honorific": b.get("honorific") or acc.get("honorific") or "anh/chị",
        "shipping_address": (b.get("profile_facts") or {}).get("shipping_address") or b.get("shipping_address") or acc.get("shipping_address") or "",
        "product_advised": sku,
        "product_name": _product_display(sku) if sku else None,
        "blocker": blocker,
        "blocker_label": BLOCKER_LABELS.get(blocker or "", blocker or ""),
        "fact_labels": SLOT_LABELS,
        "known_location": (b.get("profile_facts") or {}).get("known_location") or (b.get("history_context") or {}).get("known_location") or "",
        "must_not_ask": must_not_ask,
        "must_not_ask_items": [{"key": k, "label": SLOT_LABELS.get(k, k)} for k in must_not_ask],
        "must_carry_over": must_carry_over,
        "must_carry_over_items": [{"key": k, "label": SLOT_LABELS.get(k, k)} for k in must_carry_over],
    }


@router.post("/chat")
def customer_chat(body: CustomerChatRequest, request: Request) -> Dict[str, Any]:
    return run_customer_turn(request, _require_account(request), body)


def run_customer_turn(request: Request, acc: Dict[str, Any], body: CustomerChatRequest) -> Dict[str, Any]:
    """Một lượt khách nhắn — dùng chung cho web chat và các kênh ngoài (Zalo, Facebook; acc không có account_id)."""
    p = _pipeline(request)
    store = _store(request)
    sessions = request.app.state.sessions

    cdate = normalize_call_date(body.call_date) if body.call_date else _catalog_maps()["reference_date"]
    if cdate is None:
        raise HTTPException(422, "call_date không hợp lệ (cần YYYY-MM-DD)")
    try:
        ch = InputChannel(body.channel)
    except ValueError:
        raise HTTPException(422, f"channel phải thuộc {[c.value for c in InputChannel]}")

    contact = acc["phone"]
    conv = None
    if body.conversation_id and not body.conversation_id.startswith("ep::"):
        conv = store.get_conversation(body.conversation_id)
        if conv is None:
            raise HTTPException(404, "Không tìm thấy cuộc trò chuyện")
        if conv["contact_id"] != contact and (not acc.get("customer_id") or conv.get("customer_id") != acc.get("customer_id")):
            raise HTTPException(403, "Bạn không có quyền truy cập cuộc trò chuyện này.")
        cdate = conv["call_date"]
        handoff_via_web = bool((conv.get("handoff_brief") or {}).get("handoff_via_web"))
        if not (handoff_via_web and body.channel == "web_chat"):
            ch = InputChannel(conv["channel"])

    if conv is None:
        # Khách đăng nhập lại / mở chat mới khi đang chờ nhân viên → nối vào phiếu đang mở, không tạo cuộc mới
        conv = store.find_active_handoff(contact, acc.get("customer_id"))
    # Nếu phiên đã chuyển sang nhân viên bán hàng (hand-off đang diễn ra), chỉ lưu tin khách và chờ nhân viên trả lời
    if conv is not None and conv.get("handoff_status") == "active":
        saved_user = store.add_message(
            conv["conversation_id"],
            "user",
            body.message,
            session_id=conv.get("session_id"),
            customer_id=conv.get("customer_id") or acc.get("customer_id"),
            customer_name=acc.get("name"),
            honorific=acc.get("honorific"),
            sender_name=acc.get("name"),
        )
        return {
            "conversation_id": conv["conversation_id"],
            "session_id": conv.get("session_id"),
            "title": saved_user["title"],
            "customer_id": conv.get("customer_id") or acc.get("customer_id"),
            "customer_name": acc.get("name"),
            "honorific": acc.get("honorific"),
            "turn_num": None,
            "handoff_status": "active",
            "handoff_ticket_id": conv.get("handoff_ticket_id"),
            "handoff_active": True,
            "answer": None,
            "tool_calls_count": 0,
            "created_at": saved_user["created_at"],
        }

    sess = sessions.get(conv["session_id"]) if (conv and conv.get("session_id")) else None
    if sess is None or sess.ended:
        sess = _open_session(request, SessionCreate(contact_id=contact, channel=ch.value, call_date=cdate))
        if conv is not None:
            store.update_session(conv["conversation_id"], sess.session_id, ended=False)

    if conv is None:
        conv = store.create_conversation(
            contact_id=contact,
            channel=ch.value,
            call_date=cdate,
            session_id=sess.session_id,
            customer_id=acc.get("customer_id") or sess.customer_id,
            customer_name=acc.get("name"),
            honorific=acc.get("honorific"),
        )

    if body.is_audio:
        from .call_routes import _reask_unclear_audio
        reask = _reask_unclear_audio(request, conv, body.message)
        if reask:
            return reask

    with p.lock:
        start = len(p.mcp_gateway.audit_log)
        try:
            result = p.handle_incoming_request(
                body.message,
                sess.contact_id,
                ch,
                is_audio=body.is_audio,
                call_date=sess.call_date,
                scenario_id="CUSTOMER-PORTAL",
                call_name=sess.call_name,
                turn_num=sess.turn_num + 1,
            )
        except BudgetExceeded:
            raise HTTPException(402, "Hệ thống tạm chạm hạn mức xử lý demo — vui lòng thử lại sau.")
        except Exception as e:
            logger.exception("[customer_api] lượt %s#%s lỗi", sess.call_name, sess.turn_num + 1)
            raise HTTPException(500, f"Xin lỗi, hệ thống gặp sự cố tạm thời ({type(e).__name__}).")

        sess.turn_num += 1
        sess.customer_id = result.get("customer_id") or sess.customer_id
        if ch == InputChannel.HOTLINE:
            resolved_brief = result.get("call_brief") or {}
            acc = {"phone": contact,
                   "name": resolved_brief.get("customer_name") or "Quý khách",
                   "honorific": resolved_brief.get("honorific") or "anh/chị"}
        turn_entries = _collect_turn_tool_entries(p, start, result)
        sess.tool_log += turn_entries
        try:
            observe_turn(request.app.state.metrics, result["trace"], source="api", config="full")
        except Exception:
            logger.warning("[customer_api] không ghi được số đo giám sát", exc_info=True)

        if sess.customer_id and re.fullmatch(r"0\d{9}", contact):
            store.upsert_customer(contact, customer_id=sess.customer_id, display_name=acc.get("name"), honorific=acc.get("honorific"))
        if sess.customer_id and not acc.get("customer_id") and acc.get("account_id"):
            store.update_account(acc["account_id"], customer_id=sess.customer_id)

        store.add_message(
            conv["conversation_id"],
            "user",
            body.message,
            session_id=sess.session_id,
            customer_id=sess.customer_id,
            customer_name=acc.get("name"),
            honorific=acc.get("honorific"),
            sender_name=acc.get("name"),
        )
        saved_bot = store.add_message(
            conv["conversation_id"],
            "assistant",
            result["answer"],
            session_id=sess.session_id,
            customer_id=sess.customer_id,
            customer_name=acc.get("name"),
            honorific=acc.get("honorific"),
            sender_name="Trợ lý AI",
        )
        store.add_tool_logs(conv["conversation_id"], sess.turn_num, turn_entries)
        store.add_turn_trace(conv["conversation_id"], sess.turn_num, result.get("trace") or {}, turn_entries)
        try:
            from .incident_routes import scan_and_record_conversation_gaps

            scan_and_record_conversation_gaps(store, conv["conversation_id"])
        except Exception:
            logger.warning("[customer_api] quét knowledge gap sau lượt lỗi", exc_info=True)
        try:
            _, latest_brief = p.preview_brief(sess.contact_id, ch, sess.call_date, call_name=sess.call_name)
            brief_dict = latest_brief.to_dict()
        except Exception:
            brief_dict = result.get("call_brief") or {}
        store.save_call_brief(conv["conversation_id"], _enrich_customer_call_brief(brief_dict, acc))
        _record_created_orders(store, result.get("tool_calls") or [], contact, sess.customer_id, sess.call_date)

        handoff_hit = _detect_handoff_tool_call(result.get("tool_calls") or [])
        handoff_status = conv.get("handoff_status") or "none"
        handoff_ticket_id = conv.get("handoff_ticket_id")
        if handoff_hit:
            handoff_ticket_id, tool_brief = handoff_hit
            snap = build_handoff_brief_snapshot(
                request,
                contact,
                ch,
                sess.call_date,
                account=acc,
                tool_brief=tool_brief,
                call_brief_dict=result.get("call_brief"),
            )
            reason = (tool_brief or {}).get("escalation_reason") or "Chuyển nhân viên bán hàng hỗ trợ trực tiếp"
            if ch == InputChannel.HOTLINE:
                snap["handoff_via_web"] = True
                handoff_sys_text = (
                    f"Đã chuyển từ cuộc gọi Hotline sang chat trực tiếp với nhân viên trên web "
                    f"(Mã phiếu {handoff_ticket_id}). Khách hàng đăng nhập trang web bằng SĐT để tiếp tục trao đổi."
                )
            else:
                handoff_sys_text = (
                    f"Đã chuyển sang nhân viên bán hàng (Mã phiếu {handoff_ticket_id}). "
                    "Nhân viên sẽ trực tiếp trò chuyện với bạn tại đây."
                )
            store.start_handoff(conv["conversation_id"], handoff_ticket_id, reason, snap)
            store.add_message(
                conv["conversation_id"],
                "system",
                handoff_sys_text,
                sender_name="Hệ thống",
            )
            sess.ended = True
            handoff_status = "active"

    return {
        "conversation_id": conv["conversation_id"],
        "session_id": sess.session_id,
        "title": saved_bot["title"],
        "customer_id": sess.customer_id,
        "customer_name": acc.get("name"),
        "honorific": acc.get("honorific"),
        "turn_num": sess.turn_num,
        "answer": result["answer"],
        "handoff_status": handoff_status,
        "handoff_ticket_id": handoff_ticket_id,
        "handoff_active": handoff_status == "active",
        "tool_calls_count": len(turn_entries),
        "created_at": saved_bot["created_at"],
    }


@router.post("/asr")
def customer_asr(request: Request, file: UploadFile = File(...)) -> Dict[str, Any]:
    """Nhận file audio (.wav/.mp3/.m4a/.ogg/.webm): ưu tiên ASR offline (`offline_asr`), fallback OpenAI Whisper (`whisper-1`) khi có API key."""
    account = _require_account(request)
    from src.channels import offline_asr

    suffix = os.path.splitext(file.filename or "")[1].lower()
    if suffix not in CUSTOMER_ASR_SUFFIXES:
        raise HTTPException(415, f"Chỉ hỗ trợ định dạng {' / '.join(CUSTOMER_ASR_SUFFIXES)}")
    data = file.file.read(CUSTOMER_ASR_MAX_BYTES + 1)
    if len(data) > CUSTOMER_ASR_MAX_BYTES:
        raise HTTPException(413, f"File quá lớn (tối đa {CUSTOMER_ASR_MAX_BYTES // 1024 // 1024} MB)")
    if not data:
        raise HTTPException(422, "File audio rỗng.")

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(data)
        tmp_path = tmp.name

    text = ""
    backend = ""
    try:
        if offline_asr.is_available():
            text = (offline_asr.transcribe_audio(tmp_path) or "").strip()
            backend = f"offline:{offline_asr._backend_name()}"
        else:
            api_key = os.environ.get("OPENAI_API_KEY", "").strip()
            if not api_key:
                raise HTTPException(
                    503,
                    "ASR chưa khả dụng: thiếu model offline trong model_ASR/ và chưa cấu hình OPENAI_API_KEY.",
                )
            try:
                from openai import OpenAI

                client = OpenAI(api_key=api_key)
                with open(tmp_path, "rb") as audio_fh:
                    tr = client.audio.transcriptions.create(model="whisper-1", file=audio_fh, language="vi")
                text = (getattr(tr, "text", None) or "").strip()
                backend = "openai-whisper"
            except HTTPException:
                raise
            except Exception as e:
                logger.warning("[customer_asr] OpenAI whisper-1 lỗi: %s", type(e).__name__)
                raise HTTPException(502, f"Không nhận dạng được audio qua OpenAI Whisper ({type(e).__name__}).")
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    if not text:
        raise HTTPException(422, "Không nhận ra lời nói trong file audio — hãy thử file rõ hơn hoặc nhập tay.")
    from src.channels.live_asr import clean_live_transcript
    raw_text = text
    text = clean_live_transcript(raw_text, account["phone"], _catalog_maps()["reference_date"])
    return {"text": text, "raw_text": raw_text, "backend": backend, "filename": file.filename or f"audio{suffix}"}


@router.get("/inspector")
def get_customer_inspector(
    request: Request,
    conversation_id: Optional[str] = Query(None),
) -> Dict[str, Any]:
    """Trả vết các tool đã gọi (đã lưu trong SQLite) và Call Brief của khách hàng đang đăng nhập."""
    acc = _require_account(request)
    store = _store(request)
    p = _pipeline(request)
    phone = acc["phone"]
    cid = acc.get("customer_id")

    selected_conv: Optional[Dict[str, Any]] = None
    if conversation_id and conversation_id.strip() and not conversation_id.startswith("ep::"):
        selected_conv = store.get_conversation(conversation_id.strip())
        if selected_conv is None:
            raise HTTPException(404, "Không tìm thấy cuộc trò chuyện.")
        if selected_conv["contact_id"] != phone and (not cid or selected_conv.get("customer_id") != cid):
            raise HTTPException(403, "Bạn không có quyền xem dữ liệu cuộc trò chuyện này.")
        tool_logs = store.list_tool_logs(conversation_id=selected_conv["conversation_id"], limit=200)
    else:
        tool_logs = store.list_tool_logs(contact_id=phone, customer_id=cid, limit=200)
        all_convs = store.list_conversations(contact_id=phone, customer_id=cid, limit=1)
        if all_convs:
            selected_conv = store.get_conversation(all_convs[0]["conversation_id"])

    saved_brief = (selected_conv or {}).get("last_call_brief") or {}
    cdate = (selected_conv or {}).get("call_date") or _catalog_maps()["reference_date"]
    try:
        ch = InputChannel((selected_conv or {}).get("channel") or acc.get("channel") or "web_chat")
    except ValueError:
        ch = InputChannel.WEB_CHAT

    live_brief: Dict[str, Any] = {}
    recent_episodes: List[Dict[str, Any]] = []
    with p.lock:
        try:
            identity, brief_obj = p.preview_brief(phone, ch, cdate)
            live_brief = brief_obj.to_dict()
            cid = cid or identity.customer_id
        except Exception:
            logger.debug("[customer_inspector] preview_brief failed", exc_info=True)
        if cid:
            try:
                tl = p.timeline(cid)
                for ep in reversed((tl.get("episodes") or [])[-5:]):
                    recent_episodes.append({
                        "session_id": ep.session_id,
                        "call_date": ep.call_date,
                        "channel": CHANNEL_LABELS.get(ep.channel or "", ep.channel or ""),
                        "customer_goal": ep.customer_goal or "",
                        "product_name": _product_display(ep.product_advised) if ep.product_advised else None,
                        "price_quoted_vnd": ep.price_quoted_vnd,
                        "outcome": OUTCOME_LABELS.get(ep.outcome or "", ep.outcome or ""),
                        "summary": ep.summary or "",
                    })
            except Exception:
                recent_episodes = []

    merged_brief = {**saved_brief, **{k: v for k, v in live_brief.items() if v not in (None, "", [], {})}}
    call_brief = _enrich_customer_call_brief(merged_brief, acc)

    ok_calls = sum(1 for t in tool_logs if not t.get("has_error"))
    error_calls = sum(1 for t in tool_logs if t.get("has_error"))
    total_ms = round(sum(float(t.get("duration_ms") or 0.0) for t in tool_logs), 1)

    return {
        "conversation_id": selected_conv["conversation_id"] if selected_conv else None,
        "conversation_title": selected_conv["title"] if selected_conv else None,
        "call_brief": call_brief,
        "tool_logs": tool_logs,
        "summary": {
            "total_calls": len(tool_logs),
            "ok_calls": ok_calls,
            "error_calls": error_calls,
            "total_duration_ms": total_ms,
        },
        "recent_episodes": recent_episodes,
    }


@router.post("/conversations/{conversation_id}/request-handoff")
def request_customer_handoff(
    conversation_id: str,
    request: Request,
    body: Optional[HandoffRequestBody] = Body(default=None),
) -> Dict[str, Any]:
    """Khách hàng chủ động bấm 'Gặp nhân viên' để chuyển cuộc trò chuyện sang nhân viên bán hàng."""
    acc = _require_account(request)
    store = _store(request)
    if conversation_id.startswith("ep::"):
        raise HTTPException(400, "Lịch sử cuộc gọi đã chốt không thể chuyển tiếp trực tiếp.")
    conv = store.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện")
    if conv["contact_id"] != acc["phone"] and (not acc.get("customer_id") or conv.get("customer_id") != acc.get("customer_id")):
        raise HTTPException(403, "Bạn không có quyền truy cập cuộc trò chuyện này.")

    if conv.get("handoff_status") != "active":
        conv = store.find_active_handoff(acc["phone"], acc.get("customer_id")) or conv
    if conv.get("handoff_status") == "active":
        return {
            "conversation_id": conv["conversation_id"],
            "handoff_status": "active",
            "handoff_ticket_id": conv.get("handoff_ticket_id"),
            "handoff_reason": conv.get("handoff_reason") or "",
            "system_message": None,
        }

    p = _pipeline(request)
    sessions = request.app.state.sessions
    sess = sessions.get(conv["session_id"]) if conv.get("session_id") else None
    ch = InputChannel(conv.get("channel") or "web_chat")
    cdate = conv.get("call_date") or DEFAULT_REF_DATE

    with p.lock:
        _, brief_obj = p.preview_brief(acc["phone"], ch, cdate)
        if sess and not sess.ended:
            p.end_call(sess.contact_id, trigger="handoff")
            sess.ended = True

    ticket_id = "HT-" + uuid.uuid4().hex[:6].upper()
    reason = (body.reason.strip() if body and body.reason else "") or "Khách hàng yêu cầu trao đổi trực tiếp với nhân viên bán hàng"
    snap = build_handoff_brief_snapshot(
        request,
        acc["phone"],
        ch,
        cdate,
        account=acc,
        call_brief_dict=brief_obj.to_dict(),
        extra_reason=reason,
    )
    store.start_handoff(conversation_id, ticket_id, reason, snap)
    sys_msg = store.add_message(
        conversation_id,
        "system",
        f"Đã chuyển sang nhân viên bán hàng (Mã phiếu {ticket_id}). Nhân viên sẽ trực tiếp trò chuyện với bạn tại đây.",
        sender_name="Hệ thống",
    )
    return {
        "conversation_id": conversation_id,
        "handoff_status": "active",
        "handoff_ticket_id": ticket_id,
        "handoff_reason": reason,
        "system_message": sys_msg,
    }


@router.post("/conversations/{conversation_id}/end")
def end_customer_conversation(conversation_id: str, request: Request) -> Dict[str, Any]:
    acc = _require_account(request)
    store = _store(request)
    conv = store.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện")
    if conv["contact_id"] != acc["phone"] and (not acc.get("customer_id") or conv.get("customer_id") != acc.get("customer_id")):
        raise HTTPException(403, "Bạn không có quyền kết thúc cuộc trò chuyện này.")
    p = _pipeline(request)
    sessions = request.app.state.sessions
    sess = sessions.get(conv["session_id"]) if conv.get("session_id") else None
    finalized = False
    with p.lock:
        if sess and not sess.ended:
            res = p.end_call(sess.contact_id, trigger="end")
            sess.ended = True
            finalized = bool(res.get("finalized"))
    if conv.get("handoff_status") == "active":
        store.end_handoff(conversation_id)
        store.add_message(
            conversation_id,
            "system",
            "Khách hàng đã kết thúc phiên trò chuyện.",
            sender_name="Hệ thống",
        )
    else:
        store.mark_ended(conversation_id)
    try:
        from .incident_routes import scan_and_record_conversation_gaps

        scan_and_record_conversation_gaps(store, conversation_id)
    except Exception:
        logger.warning("[customer_api] quét knowledge gap khi kết thúc phiên lỗi", exc_info=True)
    return {"conversation_id": conversation_id, "ended": True, "finalized": finalized}


def merge_customer_orders(
    request: Request,
    phone: Optional[str] = None,
    customer_id: Optional[str] = None,
    order_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Gộp đơn hàng thật từ CRM (`order.status`) và `portal_orders`."""
    p = _pipeline(request)
    store = _store(request)
    merged: Dict[str, Dict[str, Any]] = {}

    if phone or order_id:
        args: Dict[str, Any] = {}
        if order_id and order_id.strip():
            args["order_id"] = order_id.strip()
        if phone and phone.strip():
            args["customer_phone"] = phone.strip()
        with p.lock:
            crm_res = p.mcp_gateway.execute_tool("order.status", args, caller="HarnessOrchestrator")
        for raw in crm_res.get("orders") or []:
            norm = _normalize_order(raw, source="crm")
            if norm.get("order_id"):
                merged[norm["order_id"]] = norm

    saved_rows = (
        store.list_orders(contact_id=phone, customer_id=customer_id)
        if (phone or customer_id) and not order_id
        else store.list_all_orders(phone=phone, customer_id=customer_id, order_id=order_id)
    )
    for saved in saved_rows:
        norm = _normalize_order(
            {
                "order_id": saved["order_id"],
                "sku": saved["sku"],
                "product_name": saved["product_name"],
                "qty": saved["qty"],
                "total_vnd": saved["total_vnd"],
                "payment": saved["payment"],
                "status": saved["status"],
                "created_on": saved["created_on"],
                "estimated_delivery": saved["estimated_delivery"],
                "promos": saved["promos"],
                "lines": (saved.get("details") or {}).get("lines") or [],
            },
            source="portal_db",
        )
        if norm.get("order_id") and norm["order_id"] not in merged:
            merged[norm["order_id"]] = norm

    orders = sorted(merged.values(), key=lambda x: x.get("created_on") or "", reverse=True)
    if order_id and order_id.strip():
        q_oid = order_id.strip().lower()
        orders = [o for o in orders if q_oid in (o.get("order_id") or "").lower()]
    return orders


# ------------------------------------------------------------------ ORDERS (AUTH REQUIRED — SCOPED TO LOGGED-IN ACCOUNT)
@router.get("/orders")
def get_customer_orders(
    request: Request,
    order_id: Optional[str] = Query(None),
    status_group: str = Query("all", description="all | purchased | shipping"),
) -> Dict[str, Any]:
    """Lấy lịch sử đơn hàng CỦA CHÍNH TÀI KHOẢN ĐANG ĐĂNG NHẬP từ DB (mcp-crm + portal_orders)."""
    acc = _require_account(request)
    orders = merge_customer_orders(
        request,
        phone=acc["phone"],
        customer_id=acc.get("customer_id"),
        order_id=order_id,
    )

    purchased_count = sum(1 for o in orders if o.get("status") in PURCHASED_STATUSES)
    shipping_count = sum(1 for o in orders if o.get("status") in SHIPPING_STATUSES)

    if status_group == "purchased":
        orders = [o for o in orders if o.get("status") in PURCHASED_STATUSES]
    elif status_group == "shipping":
        orders = [o for o in orders if o.get("status") in SHIPPING_STATUSES]

    return {
        "orders": scrub(orders),
        "total": len(orders),
        "counts": {
            "all": purchased_count + shipping_count,
            "purchased": purchased_count,
            "shipping": shipping_count,
        },
    }


def query_promotions_and_policies(
    on_date: Optional[str] = None,
    include_expired: bool = False,
    include_internal: bool = False,
) -> Dict[str, Any]:
    """Lấy khuyến mãi & chính sách đang hiệu lực; `include_internal=True` mở thêm tài liệu nội bộ cho nhân viên."""
    raw_promos = _load_promotions_file()
    ref_date = raw_promos.get("reference_date") or DEFAULT_REF_DATE
    eff_date = normalize_call_date(on_date) if on_date else ref_date
    if eff_date is None:
        raise HTTPException(422, "on_date không hợp lệ (cần YYYY-MM-DD)")

    promotions = []
    for pr in raw_promos.get("promotions", []):
        start, end = pr.get("start") or "", pr.get("end") or ""
        if start and eff_date < start:
            continue
        is_active = (not start or start <= eff_date) and (not end or eff_date <= end)
        if not is_active and not include_expired:
            continue
        promotions.append({
            "promo_code": pr["promo_code"],
            "name": pr["name"],
            "type": pr.get("type"),
            "discount_vnd": pr.get("discount_vnd") or 0,
            "discount_percent": pr.get("discount_percent") or 0,
            "gift_name": _product_display(pr.get("gift_sku")) if pr.get("gift_sku") else None,
            "applies_to": _format_applies_to(pr.get("applies_to") or []),
            "conditions": _format_conditions(pr),
            "start": start,
            "end": end,
            "stackable": bool(pr.get("stackable")),
            "active": is_active,
        })
    promotions.sort(key=lambda x: (not x["active"], x["end"] or "9999-99-99"))

    hidden_chunks = {"[KM-02]", "[KM-06]"}
    titles_map = STAFF_POLICY_TITLES if include_internal else CUSTOMER_POLICY_TITLES
    docs: Dict[str, Dict[str, Any]] = {}
    for chunk in load_policy_chunks():
        is_internal_chunk = chunk.access != "public" or chunk.chunk_id in hidden_chunks
        low_content = chunk.content.lower()
        if "giá sàn nội bộ" in low_content or "không công bố cho khách" in low_content:
            is_internal_chunk = True
        if chunk.doc_name in ("noi-quy-nhan-vien.md", "playbook-telesale.md", "ghi-chu-nhap-hang-NOI-BO.md"):
            is_internal_chunk = True

        if not include_internal and is_internal_chunk:
            continue
        if chunk.doc_name not in titles_map:
            continue
        if not (chunk.effective_from <= eff_date <= chunk.effective_to):
            continue
        title, _, body = chunk.content.partition(". ")
        group_access = "internal" if chunk.doc_name not in CUSTOMER_POLICY_TITLES else "public"
        d = docs.setdefault(
            chunk.doc_name,
            {
                "doc_name": chunk.doc_name,
                "title": titles_map[chunk.doc_name],
                "version": chunk.version,
                "effective_from": chunk.effective_from,
                "access": group_access,
                "items": [],
            },
        )
        d["items"].append({
            "chunk_id": chunk.chunk_id,
            "heading": title.strip(),
            "body": body.strip() or title.strip(),
            "access": "internal" if is_internal_chunk else "public",
        })

    order_docs = list(titles_map.keys())
    policy_groups = sorted(docs.values(), key=lambda d: order_docs.index(d["doc_name"]) if d["doc_name"] in order_docs else 99)

    return {
        "on_date": eff_date,
        "reference_date": ref_date,
        "promotions": promotions,
        "policies": policy_groups,
    }


# ------------------------------------------------------------------ PUBLIC PROMOTIONS & POLICIES (NO AUTH REQUIRED)
@router.get("/promotions-policies")
def get_promotions_and_policies(
    on_date: Optional[str] = Query(None),
    include_expired: bool = Query(False),
) -> Dict[str, Any]:
    """Lấy chương trình giảm giá & chính sách công khai đang hiệu lực từ dữ liệu thật của hệ thống."""
    return query_promotions_and_policies(on_date=on_date, include_expired=include_expired, include_internal=False)


def _load_products_file() -> Dict[str, Any]:
    path = os.path.join(CATALOG_DIR, "products.json")
    if not os.path.exists(path):
        return {"reference_date": DEFAULT_REF_DATE, "products": []}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _product_image_map() -> Dict[str, str]:
    mpath = os.path.join(PRODUCT_ASSETS_DIR, "manifest.json")
    if not os.path.exists(mpath):
        return {}
    try:
        with open(mpath, encoding="utf-8") as fh:
            raw = json.load(fh)
    except Exception:
        return {}
    out: Dict[str, str] = {}
    for sku, meta in (raw or {}).items():
        fname = (meta or {}).get("file") if isinstance(meta, dict) else None
        if fname and os.path.exists(os.path.join(PRODUCT_ASSETS_DIR, fname)):
            out[sku] = f"/ui/customer/assets/products/{fname}"
    return out


def _promo_matches_product(promo: Dict[str, Any], sku: str, category: str) -> bool:
    for tgt in promo.get("applies_to") or []:
        if tgt == "*" or tgt == sku:
            return True
        if tgt.startswith("category:"):
            c = tgt.split(":", 1)[1]
            if category == c or category.startswith(c + "/"):
                return True
    return False


def _customer_owned_skus(request: Request, acc: Optional[Dict[str, Any]]) -> set:
    if not acc:
        return set()
    owned = set()
    try:
        orders = merge_customer_orders(request, phone=acc["phone"], customer_id=acc.get("customer_id"))
        for o in orders:
            if o.get("status") != "delivered":
                continue
            if o.get("sku"):
                owned.add(o["sku"])
            for ln in o.get("lines") or []:
                if ln.get("sku"):
                    owned.add(ln["sku"])
    except Exception:
        logger.debug("[customer_products] skip owned sku lookup", exc_info=True)
    return owned


def _promo_badge_pair(pr: Dict[str, Any], sku_names: Dict[str, str]) -> Tuple[str, str]:
    ptype = pr.get("type") or ""
    if ptype == "fixed":
        amt_k = int(round((pr.get("discount_vnd") or 0) / 1000))
        return f"Giảm {amt_k:,}k".replace(",", "."), f"-{amt_k}k VND"
    if ptype == "percent":
        pct = int(pr.get("discount_percent") or 0)
        return f"Giảm {pct}%", f"-{pct}% off"
    if ptype == "gift":
        gname = sku_names.get(pr.get("gift_sku") or "", "Quà tặng")
        return f"Tặng {gname}", "Free Gift"
    if ptype == "percent_second_item":
        pct = int(pr.get("discount_percent") or 50)
        return f"Giảm {pct}% máy thứ 2", f"{pct}% off 2nd item"
    if ptype == "freeship":
        cond = pr.get("conditions") or {}
        if "nam" in (cond.get("region") or []):
            return "Miễn ship miền Nam", "Free South VN Ship"
        if pr.get("min_order_vnd"):
            return f"Freeship đơn ≥{int(pr['min_order_vnd'] // 1000)}k", f"Free Ship ≥{int(pr['min_order_vnd'] // 1000)}k"
        return "Miễn phí vận chuyển", "Free Shipping"
    if ptype == "freecod":
        return "Miễn phí COD", "Free COD Fee"
    return pr.get("name") or pr.get("promo_code") or "Ưu đãi", pr.get("promo_code") or "Offer"


@router.get("/products")
def get_customer_products(
    request: Request,
    category: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    deals_only: bool = Query(False),
    on_date: Optional[str] = Query(None),
) -> Dict[str, Any]:
    """Danh mục sản phẩm công khai lấy từ catalog DB, tính giá giảm + giá gốc gạch ngang + % giảm & chính sách áp dụng."""
    raw_catalog = _load_products_file()
    raw_promos = _load_promotions_file()
    ref_date = raw_promos.get("reference_date") or raw_catalog.get("reference_date") or DEFAULT_REF_DATE
    eff_date = normalize_call_date(on_date) if on_date else ref_date
    if eff_date is None:
        raise HTTPException(422, "on_date không hợp lệ (cần YYYY-MM-DD)")

    acc = _current_account(request)
    owned_skus = _customer_owned_skus(request, acc)
    img_map = _product_image_map()
    sku_names = _catalog_maps()["sku_names"]

    active_promos = [
        pr
        for pr in raw_promos.get("promotions", [])
        if (not pr.get("start") or pr["start"] <= eff_date) and (not pr.get("end") or eff_date <= pr["end"])
    ]
    sku_prices = {p["sku"]: int(p.get("list_price_vnd") or 0) for p in raw_catalog.get("products", [])}

    all_active_products: List[Dict[str, Any]] = []
    dept_counts: Dict[str, int] = defaultdict(int)
    subcat_counts: Dict[str, int] = defaultdict(int)

    for raw_p in raw_catalog.get("products", []):
        attrs = raw_p.get("attributes") or {}
        if attrs.get("discontinued"):
            continue
        sku = raw_p["sku"]
        cat = raw_p.get("category") or "khac"
        dept = cat.split("/", 1)[0]
        dept_counts[dept] += 1
        subcat_counts[cat] += 1

        list_price = int(raw_p.get("list_price_vnd") or 0)
        original_price = list_price
        sale_price = list_price
        discount_vnd = 0
        discount_percent = 0
        applied_promo_code: Optional[str] = None
        deal_badge_vi = ""
        deal_badge_en = ""

        # Combo tiết kiệm sẵn theo saving_vnd trong attributes (vd: SKU-BDL-AIR, SKU-BDL-MOM)
        saving_vnd = int(attrs.get("saving_vnd") or 0)
        if saving_vnd > 0:
            original_price = list_price + saving_vnd
            sale_price = list_price
            discount_vnd = saving_vnd
            discount_percent = int(round(discount_vnd * 100 / original_price)) if original_price else 0
            applied_promo_code = "COMBO"
            deal_badge_vi = f"Combo -{discount_percent}%"
            deal_badge_en = f"Bundle -{discount_percent}%"

        matching_promos = [pr for pr in active_promos if _promo_matches_product(pr, sku, cat)]
        eligible_direct: List[Tuple[int, Dict[str, Any]]] = []
        promo_badges: List[Dict[str, Any]] = []

        for pr in matching_promos:
            cond = pr.get("conditions") or {}
            req_owned = cond.get("requires_owned_sku")
            is_eligible = (not req_owned) or (req_owned in owned_skus)
            ptype = pr.get("type") or ""
            vi_badge, en_badge = _promo_badge_pair(pr, sku_names)
            gift_val = sku_prices.get(pr.get("gift_sku") or "", 0)
            promo_badges.append({
                "promo_code": pr["promo_code"],
                "name": pr["name"],
                "type": ptype,
                "badge_vi": vi_badge,
                "badge_en": en_badge,
                "gift_sku": pr.get("gift_sku"),
                "gift_name": _product_display(pr.get("gift_sku")) if pr.get("gift_sku") else None,
                "gift_value_vnd": gift_val,
                "start": pr.get("start"),
                "end": pr.get("end"),
                "stackable": bool(pr.get("stackable")),
                "eligible": is_eligible,
                "conditions": _format_conditions(pr),
            })
            if not is_eligible:
                continue
            if ptype == "fixed":
                eligible_direct.append((min(list_price, int(pr.get("discount_vnd") or 0)), pr))
            elif ptype == "percent":
                eligible_direct.append((int(round(list_price * float(pr.get("discount_percent") or 0) / 100.0)), pr))

        if eligible_direct and not saving_vnd:
            best_disc, best_pr = max(eligible_direct, key=lambda x: x[0])
            if best_disc > 0:
                original_price = list_price
                sale_price = max(0, list_price - best_disc)
                discount_vnd = best_disc
                discount_percent = int(round(best_disc * 100 / original_price)) if original_price else 0
                applied_promo_code = best_pr["promo_code"]
                deal_badge_vi = f"-{discount_percent}% · {best_pr['promo_code']}"
                deal_badge_en = f"-{discount_percent}% off"
        elif not deal_badge_vi:
            highlight = next(
                (pb for pb in promo_badges if pb["type"] in ("gift", "percent_second_item", "fixed", "percent")),
                None,
            )
            if highlight:
                deal_badge_vi = highlight["badge_vi"]
                deal_badge_en = highlight["badge_en"]

        variants = raw_p.get("variants") or []
        total_stock = sum(int(v.get("stock") or 0) for v in variants) if variants else int(raw_p.get("stock") or 0)

        all_active_products.append({
            "sku": sku,
            "name": raw_p["name"],
            "brand": raw_p.get("brand") or "",
            "category": cat,
            "department": dept,
            "category_label_vi": CATEGORY_LABELS.get(cat, cat),
            "category_label_en": CATEGORY_LABELS_EN.get(cat, cat),
            "department_label_vi": CATEGORY_LABELS.get(dept, dept),
            "department_label_en": CATEGORY_LABELS_EN.get(dept, dept),
            "list_price_vnd": list_price,
            "original_price_vnd": original_price,
            "sale_price_vnd": sale_price,
            "discount_vnd": discount_vnd,
            "discount_percent": discount_percent,
            "has_discount": discount_vnd > 0,
            "applied_promo_code": applied_promo_code,
            "deal_badge_vi": deal_badge_vi,
            "deal_badge_en": deal_badge_en,
            "promos": promo_badges,
            "stock": total_stock,
            "variants": variants,
            "attributes": attrs,
            "warranty_months": attrs.get("warranty_months"),
            "image_url": img_map.get(sku, ""),
        })

    # Lọc theo ngành hàng / tìm kiếm / ưu đãi
    filtered = all_active_products
    if category and category.strip() and category.strip() != "all":
        cat_f = category.strip()
        filtered = [p for p in filtered if p["category"] == cat_f or p["category"].startswith(cat_f + "/")]
    if q and q.strip():
        needle = _fold(q.strip())
        filtered = [
            p
            for p in filtered
            if needle in _fold(
                " ".join([
                    p["sku"],
                    p["name"],
                    p["brand"],
                    p["category_label_vi"],
                    p["category_label_en"],
                    str((p.get("attributes") or {}).get("features") or ""),
                ])
            )
        ]
    if deals_only:
        filtered = [
            p
            for p in filtered
            if p["has_discount"]
            or any(pb["type"] in ("gift", "percent_second_item", "fixed", "percent") for pb in p["promos"])
        ]

    # Cây ngành hàng cho sidebar bên trái
    dept_order = ["gia-dung", "thoi-trang", "me-be"]
    subcat_order = [
        "gia-dung/may-loc-khong-khi",
        "gia-dung/may-loc-nuoc",
        "gia-dung/quat",
        "gia-dung/noi-chien",
        "gia-dung/combo",
        "gia-dung/phu-kien",
        "thoi-trang/giay",
        "thoi-trang/ao-khoac",
        "thoi-trang/phu-kien",
        "me-be",
    ]
    categories_tree = [
        {
            "key": "all",
            "parent": None,
            "label_vi": "Tất cả sản phẩm",
            "label_en": "All Products",
            "count": len(all_active_products),
        }
    ]
    for d in dept_order:
        if dept_counts.get(d, 0) <= 0:
            continue
        categories_tree.append({
            "key": d,
            "parent": None,
            "label_vi": CATEGORY_LABELS.get(d, d),
            "label_en": CATEGORY_LABELS_EN.get(d, d),
            "count": dept_counts[d],
        })
        for sc in subcat_order:
            if (sc == d or sc.startswith(d + "/")) and subcat_counts.get(sc, 0) > 0 and sc != d:
                categories_tree.append({
                    "key": sc,
                    "parent": d,
                    "label_vi": CATEGORY_LABELS.get(sc, sc),
                    "label_en": CATEGORY_LABELS_EN.get(sc, sc),
                    "count": subcat_counts[sc],
                })

    pol_data = query_promotions_and_policies(on_date=eff_date, include_expired=False, include_internal=False)
    return {
        "reference_date": ref_date,
        "on_date": eff_date,
        "total": len(filtered),
        "total_catalog": len(all_active_products),
        "categories": categories_tree,
        "products": filtered,
        "store_policies": pol_data.get("policies") or [],
    }
