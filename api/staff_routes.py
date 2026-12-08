"""REST API dành riêng cho trang nhân viên bán hàng (Sales Staff Hand-Off Portal) tại `/api/staff/...`.

Hỗ trợ:
- Liệt kê & lọc các cuộc trò chuyện hand-off từ khách hàng (`active` | `ended` | `all`), kèm tổng quan & tin nhắn cuối.
- Xem toàn bộ lịch sử trò chuyện 2 chiều + Call Brief đầy đủ (tên, SĐT, kênh, ngữ cảnh, sản phẩm đang tư vấn,
  tồn kho/giá/bảo hành tra sẵn hôm nay, rào cản, slot cấm hỏi lại, cảnh báo hết hạn, lịch sử đa kênh, các cuộc trước).
- Nhắn tin trực tiếp với khách hàng (`POST /reply`) và chốt kết thúc hỗ trợ (`POST /end`).
- Gợi ý trả lời từ Agent (`POST /suggest`) dùng `LLMClient.complete_json` (che PII trước khi gọi OpenAI, tự dự phòng
  rule-based nếu không có LLM hoặc chạm trần chi phí demo).
- Tra cứu đơn hàng (`GET /orders`), tra cứu khuyến mãi & chính sách bao gồm tài liệu nội bộ (`GET /promotions-policies`).
- Seed idempotent 2 cuộc hand-off mẫu (`POST /demo/seed`).
"""
import json
import logging
import os
import re
import tempfile
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Body, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.channels.normalizer import InputChannel
from src.llm.client import LLMUnavailable
from src.llm.cost_tracker import BudgetExceeded
from src.memory.policy_loader import load_policy_chunks
from src.tools.tool_impl import CRMTool

from .customer_routes import (
    BLOCKER_LABELS,
    CHANNEL_LABELS,
    DEFAULT_REF_DATE,
    OUTCOME_LABELS,
    SLOT_LABELS,
    _catalog_maps,
    _check_rate_limit,
    _product_display,
    _sanitize_ui_prefs,
    _validate_email,
    build_handoff_brief_snapshot,
    merge_customer_orders,
    query_promotions_and_policies,
)
from .customer_store import CustomerPortalStore, DEFAULT_UI_PREFS, normalize_phone
from .routes import _pipeline

logger = logging.getLogger("harness.api.staff")
router = APIRouter(prefix="/api/staff", tags=["staff"])

STAFF_COOKIE_NAME = "harness_staff_session"
DEMO_STAFF_CREDS = {
    "username": "sale01",
    "password": "sale1234",
    "display_name": "Nguyễn Minh Quân",
    "role_title": "Chuyên viên Tư vấn & Hand-off",
    "email": "sale01@shop.vn",
}
DEMO_CUSTOMER_CREDS = {
    "phone": "0984726714",
    "password": "khach123",
    "name": "Hoa",
    "honorific": "chị",
    "customer_id": "C001",
    "shipping_address": "45 Nguyễn Huệ, Quận 1, TP.HCM",
    "email": "hoa.demo@email.com",
}

_CRM_READER = CRMTool()
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)\d{8,10}(?!\d)")


# ------------------------------------------------------------------ Schemas
class StaffLoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=60)
    password: str = Field(..., min_length=4, max_length=128)


class StaffAccountUpdateRequest(BaseModel):
    display_name: Optional[str] = Field(None, min_length=1, max_length=80)
    email: Optional[str] = Field(None, max_length=120)
    ui_prefs: Optional[Dict[str, Any]] = None


class StaffReplyRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=3000)
    staff_name: Optional[str] = Field(None, max_length=80)


class StaffEndRequest(BaseModel):
    staff_name: Optional[str] = Field(None, max_length=80)
    resolution_note: Optional[str] = Field(None, max_length=400)


class StaffSuggestRequest(BaseModel):
    staff_question: Optional[str] = Field(None, max_length=300)
    force: bool = True


class StaffDemoCallRequest(BaseModel):
    sample_id: str = Field("D01", description="D01 | D02 | D03 | D04")
    use_live_asr: bool = Field(True, description="Chạy ASR thật (offline_asr / OpenAI Whisper) trên file audio mẫu nếu khả dụng")


# ------------------------------------------------------------------ Helpers & Staff Auth
def _store(request: Request) -> CustomerPortalStore:
    return request.app.state.customer_store


def _set_staff_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=STAFF_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=7 * 24 * 3600,
        path="/",
    )


def _current_staff(request: Request) -> Optional[Dict[str, Any]]:
    token = request.cookies.get(STAFF_COOKIE_NAME)
    if not token:
        auth = request.headers.get("authorization") or ""
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
    return _store(request).get_staff_by_token(token)


def _require_staff(request: Request) -> Dict[str, Any]:
    staff = _current_staff(request)
    if staff is None:
        raise HTTPException(401, "Vui lòng đăng nhập tài khoản nhân viên để tiếp tục.")
    return staff


def _display_name(honorific: Optional[str], name: Optional[str]) -> str:
    n = (name or "").strip() or "Quý khách"
    h = (honorific or "").strip()
    if h and n != "Quý khách":
        return f"{h[0].upper() + h[1:]} {n}"
    return n


def _mask_pii_for_llm(text: str, phone: str, address: str) -> str:
    out = str(text or "")
    if phone:
        out = out.replace(phone, "[SĐT_KHÁCH]")
    if address and len(address.strip()) >= 6:
        out = out.replace(address.strip(), "[ĐỊA_CHỈ_KHÁCH]")
    return _PHONE_RE.sub("[SĐT_KHÁCH]", out)


def _format_channel_facts(facts_by_channel: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    formatted: Dict[str, Dict[str, Any]] = {}
    for ch_key, facts in (facts_by_channel or {}).items():
        if not isinstance(facts, dict):
            continue
        clean: Dict[str, Any] = {}
        for k, v in facts.items():
            if k == "product_advised" and isinstance(v, str):
                clean["product_name"] = _product_display(v)
            clean[k] = v
        formatted[ch_key] = clean
    return formatted


def _build_staff_brief_context(request: Request, conv: Dict[str, Any]) -> Dict[str, Any]:
    """Dựng Call Brief tổng hợp + lịch sử episode + tóm tắt đơn cho sidebar phải trang nhân viên."""
    p = _pipeline(request)
    store = _store(request)
    phone = conv["contact_id"]
    cdate = conv.get("call_date") or DEFAULT_REF_DATE
    try:
        ch = InputChannel(conv.get("channel") or "web_chat")
    except ValueError:
        ch = InputChannel.WEB_CHAT

    saved_brief = dict(conv.get("handoff_brief") or {})
    live_dict: Dict[str, Any] = {}
    episodes_raw: List[Any] = []
    cid = conv.get("customer_id")

    with p.lock:
        try:
            identity, brief_obj = p.preview_brief(phone, ch, cdate)
            live_dict = brief_obj.to_dict()
            cid = cid or identity.customer_id
        except Exception:
            logger.debug("[staff] preview_brief failed for conversation %s", conv.get("conversation_id"), exc_info=True)
        if cid:
            try:
                tl = p.timeline(cid)
                episodes_raw = list(tl.get("episodes") or [])
            except Exception:
                episodes_raw = []

    crm_info: Dict[str, Any] = {}
    try:
        crm = _CRM_READER.get_customer(phone=phone)
        if crm.get("found") and not crm.get("ambiguous"):
            crm_info = {
                "customer_id": crm.get("customer_id"),
                "name": crm.get("name"),
                "honorific": crm.get("honorific"),
                "tier": crm.get("tier"),
                "region": crm.get("region"),
            }
            cid = cid or crm.get("customer_id")
    except Exception:
        pass

    account_safe = store.get_public_account_by_phone(phone) or {}
    merged = {**saved_brief, **{k: v for k, v in live_dict.items() if v not in (None, "", [], {})}}

    profile_facts = dict(saved_brief.get("profile_facts") or {})
    profile_facts.update(live_dict.get("profile_facts") or {})

    name = (
        merged.get("customer_name")
        if merged.get("customer_name") not in (None, "", "Quý khách")
        else (conv.get("customer_name") or account_safe.get("name") or crm_info.get("name") or "Quý khách")
    )
    honorific = merged.get("honorific") or conv.get("honorific") or account_safe.get("honorific") or crm_info.get("honorific") or "anh/chị"
    shipping_address = (
        account_safe.get("shipping_address")
        or merged.get("shipping_address")
        or profile_facts.get("shipping_address")
        or ""
    )

    sku = merged.get("product_advised") or profile_facts.get("product_advised")
    variant_sku = profile_facts.get("variant_sku") or merged.get("variant_sku")
    blocker = merged.get("blocker") or profile_facts.get("blocker")

    must_not_ask = list(dict.fromkeys(merged.get("must_not_ask") or []))
    must_carry_over = list(dict.fromkeys(merged.get("must_carry_over") or []))
    channels_seen = list(dict.fromkeys([*(merged.get("channels_seen") or []), conv.get("channel") or "web_chat"]))

    orders = merge_customer_orders(request, phone=phone, customer_id=cid)
    open_orders = [o for o in orders if o.get("status") in ("created", "shipping", "pickup_scheduled", "updated")]

    call_brief = {
        "customer_id": cid or merged.get("customer_id") or "",
        "customer_name": name,
        "honorific": honorific,
        "display_name": _display_name(honorific, name),
        "phone": phone,
        "email": account_safe.get("email") or merged.get("email") or "",
        "shipping_address": shipping_address,
        "crm_tier": crm_info.get("tier") or "",
        "channel": conv.get("channel") or "web_chat",
        "channel_label": CHANNEL_LABELS.get(conv.get("channel") or "web_chat", conv.get("channel") or "web_chat"),
        "channels_seen": channels_seen,
        "previous_calls_count": int(merged.get("previous_calls_count") or len(episodes_raw) or 0),
        "last_call_date": merged.get("last_call_date"),
        "product_advised": sku,
        "product_name": _product_display(sku) if sku else (saved_brief.get("product_name") or None),
        "variant_sku": variant_sku,
        "variant_name": _product_display(variant_sku) if variant_sku else None,
        "price_quoted_vnd": merged.get("price_quoted_vnd"),
        "promo_code": merged.get("promo_code") or profile_facts.get("promo_code"),
        "promo_expiry": merged.get("promo_expiry") or profile_facts.get("promo_expiry"),
        "promo_active": bool(merged.get("promo_active", True)),
        "blocker": blocker,
        "blocker_label": BLOCKER_LABELS.get(blocker or "", blocker or ""),
        "escalation_reason": conv.get("handoff_reason") or merged.get("escalation_reason") or "Khách cần nhân viên hỗ trợ trực tiếp",
        "conversation_summary": merged.get("conversation_summary") or "",
        "open_questions": list(merged.get("open_questions") or []),
        "next_action": merged.get("next_action") or "Tiếp nhận trao đổi trực tiếp và chốt nhu cầu cho khách",
        "suggested_opening": merged.get("suggested_opening") or "",
        "stale_warnings": list(dict.fromkeys(merged.get("stale_warnings") or [])),
        "must_not_ask": must_not_ask,
        "must_not_ask_items": [{"key": k, "label": SLOT_LABELS.get(k, k)} for k in must_not_ask],
        "must_carry_over": must_carry_over,
        "must_carry_over_items": [{"key": k, "label": SLOT_LABELS.get(k, k)} for k in must_carry_over],
        "profile_facts": profile_facts,
        "facts_by_channel": _format_channel_facts(merged.get("facts_by_channel") or {}),
        "precomputed": merged.get("precomputed"),
        "crm_known": bool(merged.get("crm_known") or crm_info),
    }

    recent_episodes = []
    for ep in reversed(episodes_raw[-5:]):
        prod = _product_display(ep.product_advised) if ep.product_advised else None
        recent_episodes.append({
            "session_id": ep.session_id,
            "call_date": ep.call_date,
            "channel": CHANNEL_LABELS.get(ep.channel or "", ep.channel or ""),
            "customer_goal": ep.customer_goal or "",
            "product_advised": ep.product_advised,
            "product_name": prod,
            "price_quoted_vnd": ep.price_quoted_vnd,
            "blocker": BLOCKER_LABELS.get(ep.blocker or "", ep.blocker or ""),
            "outcome": OUTCOME_LABELS.get(ep.outcome or "", ep.outcome or ""),
            "summary": ep.summary or "",
        })

    return {
        "call_brief": call_brief,
        "recent_episodes": recent_episodes,
        "orders_summary": {
            "total": len(orders),
            "active_count": len(open_orders),
            "recent": orders[:4],
        },
    }


# Tên khóa rõ nghĩa cho LLM: 'room_area_m2' là diện tích TỐI ĐA máy đáp ứng (FAQ-01), LLM từng đọc ngược thành "từ 30m² trở lên".
_ATTR_VI = {"room_area_m2": "phu_hop_phong_toi_da_m2", "warranty_months": "bao_hanh_thang", "max_weight_kg": "tai_trong_toi_da_kg",
            "child_safe_lock": "co_khoa_tre_em", "stages": "so_loi_loc", "return_days": "so_ngay_doi_tra", "material": "chat_lieu",
            "features": "tinh_nang"}
_COLOR_VI = {"den": "đen", "trang": "trắng", "xam": "xám", "xanh": "xanh", "do": "đỏ", "hong": "hồng", "be": "be", "nau": "nâu"}


def _fold_vi(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", (s or "").replace("đ", "d").replace("Đ", "D"))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).lower().split())


def _loose_mentions(text: str) -> List[Tuple[str, str]]:
    """Dự phòng khi bộ nhận diện tên chặt không bắt được: khớp HÃNG/MẪU ("Karofi", "Philips") hoặc LOẠI ("nồi chiên không dầu").
    Hãng khớp được ưu tiên; chỉ khớp loại mà ra quá 3 mẫu thì coi là mơ hồ, không trả gì (Copilot gợi ý hỏi lại mẫu)."""
    from api.customer_routes import CATALOG_DIR
    with open(os.path.join(CATALOG_DIR, "products.json"), encoding="utf-8") as fh:
        products = json.load(fh).get("products", [])
    t = f" {_fold_vi(text)} "
    brand, kind = [], []
    for pr in products:
        name = pr["name"]
        if "NGỪNG BÁN" in name or pr["sku"].startswith(("SKU-BDL", "SKU-AP-FLT", "SKU-XM-FLT")):
            continue
        words = name.split()
        cut = next((i for i, w in enumerate(words) if i > 0 and (w[:1].isupper() or w[:1].isdigit())), len(words))
        kind_phrase, model = _fold_vi(" ".join(words[:cut])), [_fold_vi(w) for w in words[cut:] if len(w) >= 4 and not w[:1].isdigit()]
        if any(f" {m} " in t for m in model):
            brand.append(pr["sku"])
        elif kind_phrase and f" {kind_phrase}" in t:
            kind.append(pr["sku"])
    return [(s, "name") for s in brand[:3]] if brand else ([(s, "category") for s in kind] if len(kind) <= 3 else [])


def _catalog_facts(p, texts: List[str], eff_date: str, extra_sku: Optional[str] = None) -> List[Dict[str, Any]]:
    """Sản phẩm nhắc tới trong hội thoại → dữ liệu THẬT từ catalog/báo giá (màu, size, giá, KM, thuộc tính) để Copilot không tự bịa."""
    from src.harness.orchestrator import product_mentions
    matched = {extra_sku: "name"} if extra_sku else {}
    for t in texts:
        found = [(sku, "name") for _, sku, score in sorted(product_mentions(t or ""), key=lambda m: -m[2]) if score >= 0.8] or _loose_mentions(t or "")
        for s, how in found:
            matched.setdefault(s, how)
    facts = []
    for sku, how in list(matched.items())[:3]:
        items = (p.mcp_gateway.execute_tool("catalog.search", {"sku": sku}, caller="StaffCopilot").get("items") or [])
        if not items:
            continue
        it = items[0]
        variants = it.get("variants") or []
        q = p.mcp_gateway.execute_tool("pricing.get_quote", {"sku": sku, "on": eff_date}, caller="StaffCopilot")
        facts.append({
            "sku": sku, "name": it.get("name"), "matched_by": how, "list_price_vnd": it.get("list_price_vnd"),
            "final_price_vnd": q.get("final_price_vnd"),
            "promos": [x.get("promo_code") for x in q.get("applied_promos") or [] if x.get("discount_vnd") or x.get("type") != "freecod"],
            "colors": sorted({_COLOR_VI.get(v.get("color"), v.get("color")) for v in variants if v.get("color")}),
            "sizes": sorted({v.get("size") for v in variants if v.get("size") is not None}),
            "attributes": {_ATTR_VI.get(k, k): v for k, v in (it.get("attributes") or {}).items()},
        })
    return facts


def _collect_policy_hints(request: Request, query_text: str, eff_date: str) -> List[Dict[str, str]]:
    """Lấy tối đa 4 đoạn chính sách/nội bộ phù hợp nhất để hỗ trợ gợi ý trả lời."""
    p = _pipeline(request)
    hints: List[Dict[str, str]] = []
    seen_ids = set()

    if query_text.strip():
        try:
            with p.lock:
                public_chunks = p.memory.query_policy(query_text, on_date=eff_date) or []
            for ch in public_chunks[:3]:
                cid = ch.get("chunk_id") or ""
                if cid and cid not in seen_ids:
                    seen_ids.add(cid)
                    hints.append({
                        "chunk_id": cid,
                        "doc_name": ch.get("doc_name") or "",
                        "access": "public",
                        "content": str(ch.get("content") or "")[:450],
                    })
        except Exception:
            logger.debug("[staff] query_policy skipped during suggestion", exc_info=True)

    tokens = [t for t in re.findall(r"[a-zA-ZÀ-ỹ0-9]{3,}", query_text.lower()) if t not in {"khach", "hang", "cua", "cho", "minh", "nhe"}]
    internal_docs = {"noi-quy-nhan-vien.md", "playbook-telesale.md", "ghi-chu-nhap-hang-NOI-BO.md", "dieu-khoan-khuyen-mai.md"}
    scored = []
    for chunk in load_policy_chunks():
        if chunk.chunk_id in seen_ids:
            continue
        if chunk.doc_name not in internal_docs:
            continue
        if not (chunk.effective_from <= eff_date <= chunk.effective_to):
            continue
        low = chunk.content.lower()
        score = sum(1 for tk in tokens if tk in low)
        if chunk.chunk_id in ("[KM-02]", "[KM-06]"):
            score += 1
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda x: x[0], reverse=True)
    for _, ch in scored[:2]:
        hints.append({
            "chunk_id": ch.chunk_id,
            "doc_name": ch.doc_name,
            "access": "internal" if (ch.access != "public" or ch.chunk_id in ("[KM-02]", "[KM-06]")) else "public",
            "content": ch.content[:450],
        })
    return hints[:4]


def _build_rule_based_suggestion(
    call_brief: Dict[str, Any],
    messages: List[Dict[str, Any]],
    staff_question: Optional[str],
    policy_hints: List[Dict[str, str]],
    channel_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """Sinh gợi ý phản hồi rõ ràng, bám sát Call Brief khi không dùng LLM hoặc dự phòng."""
    addr = call_brief.get("display_name") or call_brief.get("honorific") or "anh/chị"
    addr_low = f"{call_brief.get('honorific', 'anh/chị')} {call_brief['customer_name']}" if call_brief.get("customer_name") not in (None, "", "Quý khách") else (call_brief.get("honorific") or "anh/chị")
    prod = call_brief.get("product_name") or "sản phẩm mình đang quan tâm"
    pre = call_brief.get("precomputed") or {}
    pr = pre.get("price") or {}
    st = pre.get("stock") or {}

    price_val = pr.get("final_price_vnd") or call_brief.get("price_quoted_vnd")
    price_txt = f"{int(price_val):,}đ".replace(",", ".") if isinstance(price_val, (int, float)) and price_val else ""
    warranty = pre.get("warranty_months")
    stock_txt = "còn sẵn hàng" if st.get("in_stock") else ("tạm hết hàng" if st else "")
    promos_txt = ", ".join(pr.get("promos") or [])
    if pr.get("freeship") and "miễn phí vận chuyển" not in promos_txt:
        promos_txt = ", ".join(x for x in (promos_txt, "miễn phí vận chuyển") if x)

    last_user_msg = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
    blocker = call_brief.get("blocker") or ""
    reason = call_brief.get("escalation_reason") or ""

    reminders: List[str] = []
    if call_brief.get("must_not_ask_items"):
        known_labels = ", ".join(it["label"] for it in call_brief["must_not_ask_items"])
        reminders.append(f"Không hỏi mở lại thông tin đã biết: {known_labels}.")
    if call_brief.get("stale_warnings"):
        reminders.extend(call_brief["stale_warnings"])
    if price_txt:
        reminders.append(f"Giá bán chuẩn hệ thống hôm nay: {price_txt}" + (f" ({promos_txt})" if promos_txt else "") + " — giữ đúng giá niêm yết, không tự giảm ngoài chính sách.")
    if call_brief.get("shipping_address"):
        reminders.append(f"Đã có địa chỉ giao hàng lưu sẵn: {call_brief['shipping_address']} (chỉ xác nhận lại khi chốt đơn).")
    if not reminders:
        reminders.append("Xưng hô đúng ngôi, đối chiếu giá/khuyến mãi hôm nay trước khi xác nhận lên đơn.")

    suggestions: List[Dict[str, str]] = []

    fact_bits = [b for b in (stock_txt, f"giá {price_txt}" if price_txt else "", promos_txt, f"bảo hành {warranty} tháng" if warranty else "") if b]
    fact_sentence = f" Hiện tại {prod} bên em {', '.join(fact_bits)}." if fact_bits else ""

    suggestions.append({
        "label": "Tiếp nhận trực tiếp & Xác nhận tiếp nối",
        "reply": (
            f"Dạ em chào {addr_low}, em là nhân viên tư vấn trực tiếp tiếp nhận hỗ trợ mình từ phiên vừa rồi ạ.{fact_sentence} "
            f"Em hỗ trợ giải đáp chi tiết phần mình đang quan tâm để mình yên tâm quyết định nhé ạ."
        ).strip(),
    })

    if "gia" in blocker or "so sánh" in last_user_msg.lower() or "đắt" in last_user_msg.lower() or "giảm" in last_user_msg.lower():
        suggestions.append({
            "label": "Giữ giá chuẩn & Nhấn mạnh quyền lợi bảo hành",
            "reply": (
                f"Dạ {addr_low} yên tâm ạ, {prod} bên em là hàng chính hãng đầy đủ tem bảo hành"
                + (f" {warranty} tháng" if warranty else "")
                + (f", giá niêm yết {price_txt}" if price_txt else "")
                + (f" và đang có ưu đãi {promos_txt}" if promos_txt else "")
                + ". Bên em hỗ trợ kiểm hàng khi nhận và đổi trả theo chính sách nên mình hoàn toàn yên tâm về hậu mãi ạ."
            ),
        })
    else:
        suggestions.append({
            "label": "Đề xuất chốt đơn & Xác nhận giao nhận",
            "reply": (
                f"Nếu {addr_low} thấy phù hợp, em có thể hỗ trợ lên đơn {prod} luôn trong hôm nay"
                + (f" về địa chỉ {call_brief['shipping_address']}" if call_brief.get("shipping_address") else "")
                + ". Mình muốn thanh toán khi nhận hàng (COD) hay chuyển khoản cho tiện ạ?"
            ),
        })

    if staff_question and staff_question.strip():
        hint_snip = policy_hints[0]["content"][:220] if policy_hints else ""
        suggestions.append({
            "label": f"Theo yêu cầu: {staff_question.strip()[:45]}",
            "reply": (
                f"Dạ về phần {addr_low} hỏi, bên em xin thông tin rõ để mình nắm: "
                + (hint_snip if hint_snip else f"sản phẩm {prod} áp dụng đúng chính sách hiện hành của hệ thống hôm nay ạ. Mình cần em kiểm tra thêm chi tiết nào nữa không ạ?")
            ),
        })

    analysis_parts = [f"Khách {addr} đang trao đổi về {prod}."]
    if reason:
        analysis_parts.append(f"Lý do chuyển máy: {reason}.")
    if last_user_msg:
        analysis_parts.append(f"Tin mới nhất của khách: \"{last_user_msg[:120]}\".")

    return {
        "source": "rule_based",
        "channel_mode": channel_mode or ("voice_call" if call_brief.get("channel") == "hotline" else "text_chat"),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "staff_question": (staff_question or "").strip() or None,
        "analysis": " ".join(analysis_parts),
        "reminders": reminders[:5],
        "suggestions": suggestions[:3],
        "policy_refs": [{"chunk_id": h["chunk_id"], "doc_name": h["doc_name"], "access": h["access"]} for h in policy_hints],
    }


def seed_demo_accounts(store: CustomerPortalStore) -> Dict[str, Any]:
    """Tạo sẵn 2 tài khoản demo (1 nhân viên + 1 khách hàng) một cách idempotent."""
    created: List[str] = []
    if store.get_staff_by_username(DEMO_STAFF_CREDS["username"]) is None:
        store.create_staff_account(
            username=DEMO_STAFF_CREDS["username"],
            password=DEMO_STAFF_CREDS["password"],
            display_name=DEMO_STAFF_CREDS["display_name"],
            role_title=DEMO_STAFF_CREDS["role_title"],
            email=DEMO_STAFF_CREDS["email"],
        )
        created.append(f"staff:{DEMO_STAFF_CREDS['username']}")

    if store.get_account_by_phone(DEMO_CUSTOMER_CREDS["phone"]) is None:
        store.create_account(
            phone=DEMO_CUSTOMER_CREDS["phone"],
            password=DEMO_CUSTOMER_CREDS["password"],
            name=DEMO_CUSTOMER_CREDS["name"],
            honorific=DEMO_CUSTOMER_CREDS["honorific"],
            email=DEMO_CUSTOMER_CREDS["email"],
            shipping_address=DEMO_CUSTOMER_CREDS["shipping_address"],
            customer_id=DEMO_CUSTOMER_CREDS["customer_id"],
            channel="web_chat",
        )
        created.append(f"customer:{DEMO_CUSTOMER_CREDS['phone']}")

    return {"created": created, "staff_username": DEMO_STAFF_CREDS["username"], "customer_phone": DEMO_CUSTOMER_CREDS["phone"]}


def seed_demo_handoffs(store: CustomerPortalStore, pipeline: Any = None, reset: bool = False) -> Dict[str, Any]:
    """Tạo sẵn 2 cuộc trò chuyện hand-off mẫu (1 đang diễn ra xanh lá, 1 đã kết thúc xám nhạt) một cách idempotent."""
    created: List[str] = []
    if reset:
        for cid in ("conv_demo_handoff_hoa", "conv_demo_handoff_oanh"):
            store.delete_conversation(cid)

    if store.get_conversation("conv_demo_handoff_hoa") is None:
        brief_hoa: Dict[str, Any] = {
            "customer_id": "C001",
            "customer_name": "Hoa",
            "honorific": "chị",
            "phone": "0984726714",
            "previous_calls_count": 1,
            "last_call_date": "2026-10-15",
            "product_advised": "SKU-AP-Y",
            "product_name": _product_display("SKU-AP-Y"),
            "price_quoted_vnd": 5200000,
            "promo_code": "AIR-OCT",
            "promo_active": True,
            "blocker": "can hoi chong",
            "escalation_reason": "Khách muốn hỏi nhân viên về lịch giao lắp cuối tuần & gói bảo hành mở rộng",
            "next_action": "Xác nhận lịch giao lắp cuối tuần + tư vấn gói bảo hành mở rộng 12 tháng (8%)",
            "must_not_ask": ["room_area_m2", "has_children", "budget_vnd", "product_advised"],
            "must_carry_over": ["product_advised", "price_quoted_vnd", "room_area_m2", "blocker"],
            "profile_facts": {
                "room_area_m2": 25.0,
                "has_children": True,
                "budget_vnd": 5000000,
                "product_advised": "SKU-AP-Y",
                "price_quoted_vnd": 5200000,
                "blocker": "can hoi chong",
            },
            "channels_seen": ["hotline", "web_chat"],
            "shipping_address": "TP.HCM (chờ xác nhận địa chỉ cụ thể)",
        }
        if pipeline is not None:
            try:
                _, b = pipeline.preview_brief("0984726714", InputChannel.WEB_CHAT, DEFAULT_REF_DATE)
                brief_hoa = {**brief_hoa, **{k: v for k, v in b.to_dict().items() if v not in (None, "", [], {})}}
                brief_hoa["product_name"] = _product_display(brief_hoa.get("product_advised"))
            except Exception:
                pass

        store.create_conversation(
            contact_id="0984726714",
            channel="web_chat",
            call_date=DEFAULT_REF_DATE,
            customer_id="C001",
            customer_name="Hoa",
            honorific="chị",
            title="Hỗ trợ giao lắp AirPure Y cuối tuần",
            conversation_id="conv_demo_handoff_hoa",
        )
        store.add_message(
            "conv_demo_handoff_hoa",
            "user",
            "Chị bàn với ông xã rồi, bên em giao lắp AirPure Y vào thứ 7 được không? Với chị muốn hỏi kỹ gói bảo hành mở rộng.",
            customer_id="C001",
            customer_name="Hoa",
            honorific="chị",
            sender_name="Chị Hoa",
        )
        store.add_message(
            "conv_demo_handoff_hoa",
            "assistant",
            "Dạ em chào chị Hoa, để nhân viên tư vấn bên em trao đổi trực tiếp và chốt khung giờ giao lắp cuối tuần chính xác cho mình nhé ạ.",
            customer_id="C001",
            customer_name="Hoa",
            honorific="chị",
            sender_name="Trợ lý AI",
        )
        store.start_handoff(
            "conv_demo_handoff_hoa",
            ticket_id="HT-DEMO-01",
            reason="Khách muốn nhân viên chốt lịch giao lắp cuối tuần & giải thích gói bảo hành mở rộng",
            brief_dict=brief_hoa,
        )
        store.add_message(
            "conv_demo_handoff_hoa",
            "system",
            "Đã chuyển sang nhân viên bán hàng (Mã phiếu HT-DEMO-01).",
            sender_name="Hệ thống",
        )
        store.add_message(
            "conv_demo_handoff_hoa",
            "user",
            "Alo nhân viên ơi, thứ 7 giao trước 11h trưa được không em?",
            customer_id="C001",
            customer_name="Hoa",
            honorific="chị",
            sender_name="Chị Hoa",
        )
        created.append("conv_demo_handoff_hoa")

    if store.get_conversation("conv_demo_handoff_oanh") is None:
        brief_oanh: Dict[str, Any] = {
            "customer_id": "C031",
            "customer_name": "Oanh",
            "honorific": "chị",
            "phone": "0985003703",
            "previous_calls_count": 1,
            "last_call_date": "2026-10-15",
            "product_advised": "SKU-AP-Y",
            "product_name": _product_display("SKU-AP-Y"),
            "price_quoted_vnd": 5200000,
            "escalation_reason": "Khách cần nhân viên kiểm tra bảo hành đơn OD188213",
            "next_action": "Đã xác nhận tình trạng đơn OD188213 và hướng dẫn thu cũ đổi mới",
            "must_not_ask": ["product_advised"],
            "must_carry_over": ["order_id", "product_advised"],
            "profile_facts": {"order_id": "OD188213", "product_advised": "SKU-AP-Y"},
            "channels_seen": ["hotline", "zalo"],
        }
        store.create_conversation(
            contact_id="0985003703",
            channel="zalo",
            call_date=DEFAULT_REF_DATE,
            customer_id="C031",
            customer_name="Oanh",
            honorific="chị",
            title="Kiểm tra bảo hành đơn OD188213",
            conversation_id="conv_demo_handoff_oanh",
        )
        store.add_message(
            "conv_demo_handoff_oanh",
            "user",
            "Chị muốn gặp nhân viên kiểm tra phiếu bảo hành của đơn OD188213 nhé.",
            customer_id="C031",
            customer_name="Oanh",
            honorific="chị",
            sender_name="Chị Oanh",
        )
        store.start_handoff(
            "conv_demo_handoff_oanh",
            ticket_id="HT-DEMO-02",
            reason="Khách cần nhân viên xác nhận phiếu bảo hành đơn OD188213",
            brief_dict=brief_oanh,
            assigned_staff_name=DEMO_STAFF_CREDS["display_name"],
        )
        store.add_message(
            "conv_demo_handoff_oanh",
            "staff",
            "Dạ em đã kiểm tra đơn OD188213 của chị Oanh còn hạn bảo hành chính hãng 24 tháng theo số SĐT đặt hàng, chị giữ tin nhắn này để đối chiếu khi cần ạ.",
            sender_name=DEMO_STAFF_CREDS["display_name"],
            assigned_staff_name=DEMO_STAFF_CREDS["display_name"],
        )
        store.add_message(
            "conv_demo_handoff_oanh",
            "user",
            "Ok cảm ơn em nhiều nhé!",
            customer_id="C031",
            customer_name="Oanh",
            honorific="chị",
            sender_name="Chị Oanh",
        )
        store.end_handoff("conv_demo_handoff_oanh", staff_name=DEMO_STAFF_CREDS["display_name"])
        store.add_message(
            "conv_demo_handoff_oanh",
            "system",
            f"{DEMO_STAFF_CREDS['display_name']} đã kết thúc hỗ trợ.",
            sender_name="Hệ thống",
        )
        created.append("conv_demo_handoff_oanh")

    return {"seeded": created, "counts": store.count_handoffs()}


# ------------------------------------------------------------------ STAFF AUTH ENDPOINTS
@router.get("/auth/me")
def staff_auth_me(request: Request) -> Dict[str, Any]:
    staff = _current_staff(request)
    return {
        "authenticated": staff is not None,
        "staff": staff,
        "reference_date": _catalog_maps()["reference_date"],
        "default_ui_prefs": DEFAULT_UI_PREFS,
    }


@router.post("/auth/login")
def staff_auth_login(body: StaffLoginRequest, request: Request, response: Response) -> Dict[str, Any]:
    _check_rate_limit(request, "staff_login")
    store = _store(request)
    staff = store.authenticate_staff(body.username, body.password)
    if staff is None:
        raise HTTPException(401, "Tên đăng nhập hoặc mật khẩu nhân viên không đúng.")
    sid = store.create_staff_session(staff["staff_id"])
    _set_staff_cookie(response, sid)
    return {"authenticated": True, "staff": staff}


@router.post("/auth/logout")
def staff_auth_logout(request: Request, response: Response) -> Dict[str, Any]:
    token = request.cookies.get(STAFF_COOKIE_NAME)
    _store(request).delete_staff_session(token)
    response.delete_cookie(STAFF_COOKIE_NAME, path="/")
    return {"authenticated": False}


@router.patch("/account")
def update_staff_account_profile(body: StaffAccountUpdateRequest, request: Request) -> Dict[str, Any]:
    staff = _require_staff(request)
    email = _validate_email(body.email) if body.email is not None else None
    prefs = _sanitize_ui_prefs(body.ui_prefs)
    updated = _store(request).update_staff_account(
        staff["staff_id"],
        display_name=body.display_name,
        email=email if body.email is not None else None,
        ui_prefs=prefs,
    )
    if updated is None:
        raise HTTPException(404, "Không tìm thấy tài khoản nhân viên.")
    return {"staff": updated}


# ------------------------------------------------------------------ STAFF ENDPOINTS (AUTH REQUIRED)
@router.get("/conversations")
def list_staff_conversations(
    request: Request,
    status: str = Query("all", description="all | active | ai | ended"),
    channel: Optional[str] = Query(None, description="web_chat | zalo | fanpage | hotline"),
) -> Dict[str, Any]:
    _require_staff(request)
    if status not in ("all", "active", "ai", "ended"):
        raise HTTPException(422, "status phải là all, active, ai hoặc ended")
    if channel and channel not in CHANNEL_LABELS:
        raise HTTPException(422, f"channel phải thuộc {list(CHANNEL_LABELS)}")
    store = _store(request)
    items = store.list_handoff_conversations(status=status, limit=80, channel=channel or None)
    for it in items:
        handoff_via_web = bool(it.get("handoff_via_web"))
        it["handoff_via_web"] = handoff_via_web
        it["channel_label"] = "Hotline → Web" if handoff_via_web else CHANNEL_LABELS.get(it.get("channel") or "web_chat", it.get("channel") or "web_chat")
        it["display_name"] = _display_name(it.get("honorific"), it.get("customer_name"))
        it["is_call"] = (it.get("channel") == "hotline" and not handoff_via_web)
    return {
        "conversations": items,
        "counts": store.count_handoffs(channel=channel or None),
        "reference_date": _catalog_maps()["reference_date"],
    }


@router.get("/conversations/{conversation_id}")
def get_staff_conversation(conversation_id: str, request: Request) -> Dict[str, Any]:
    _require_staff(request)
    store = _store(request)
    conv = store.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện.")
    hb = conv.get("handoff_brief") or {}
    call_meta = hb.get("call_meta")
    handoff_via_web = bool(hb.get("handoff_via_web"))
    last_suggestion = conv.pop("last_suggestion", None)
    messages = conv.pop("messages", [])
    ctx = _build_staff_brief_context(request, conv)
    conv.pop("handoff_brief", None)
    conv["handoff_via_web"] = handoff_via_web
    conv["channel_label"] = "Hotline → Web" if handoff_via_web else CHANNEL_LABELS.get(conv.get("channel") or "web_chat", conv.get("channel") or "web_chat")
    conv["display_name"] = ctx["call_brief"]["display_name"]
    return {
        "conversation": conv,
        "messages": messages,
        "call_brief": ctx["call_brief"],
        "recent_episodes": ctx["recent_episodes"],
        "orders_summary": ctx["orders_summary"],
        "last_suggestion": last_suggestion,
        "call_meta": call_meta,
        # khách thống nhất: mọi danh tính (web / Zalo / Facebook) gắn với SĐT của cuộc chat
        "identities": store.list_identities(conv.get("contact_id") or ""),
    }


@router.post("/conversations/{conversation_id}/reply")
def reply_staff_conversation(conversation_id: str, body: StaffReplyRequest, request: Request) -> Dict[str, Any]:
    staff = _require_staff(request)
    store = _store(request)
    conv = store.get_conversation(conversation_id)
    if conv is None or conv.get("handoff_status") == "none":
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện hand-off — bấm 'Tiếp nhận' trước khi nhắn.")
    if conv.get("handoff_status") != "active":
        raise HTTPException(409, "Cuộc trò chuyện này đã kết thúc hỗ trợ.")
    staff_name = (body.staff_name or "").strip() or staff["display_name"]
    saved = store.add_message(
        conversation_id,
        "staff",
        body.message.strip(),
        sender_name=staff_name,
        assigned_staff_name=staff_name,
    )
    from .channel_routes import send_outbound_for_conversation

    send_outbound_for_conversation(conv, body.message.strip())
    return {
        "conversation_id": conversation_id,
        "message": saved,
        "handoff_status": "active",
    }


@router.delete("/customers/{phone}")
def erase_customer_data(phone: str, request: Request) -> Dict[str, Any]:
    """Xóa toàn bộ dữ liệu của một khách theo yêu cầu (NĐ 13/2023): cổng khách (hội thoại, đơn, tài khoản, danh tính kênh) + bộ nhớ Agent
    (hồ sơ, episode, phiên làm việc, liên kết định danh). Không hoàn tác được. Chỉ nhân viên đăng nhập; ghi log ai xóa."""
    staff = _require_staff(request)
    from .customer_store import normalize_phone
    num = normalize_phone(phone)
    if len(num) != 10 or not num.startswith("0"):
        raise HTTPException(422, "Số điện thoại không hợp lệ (cần 10 số, bắt đầu bằng 0).")
    p = _pipeline(request)
    with p.lock:                              # không xóa giữa một lượt đang chạy của chính khách đó
        out = _store(request).erase_customer(num)
        cid = out.get("customer_id")
        if cid:
            p.memory.as_caller("Operator").delete_customer_data(cid)   # mcp-memory: xóa khách CHỈ cho caller Operator (config/mcp_permissions.json)
        out["memory_erased"] = bool(cid)
    logger.info("[staff] %s xóa dữ liệu khách (customer_id=%s): %s", staff.get("staff_id"), cid,
                {k: v for k, v in out.items() if k != "customer_id"})
    return {"phone_masked": num[:3] + "****" + num[-3:], **out}


@router.post("/conversations/{conversation_id}/takeover")
def takeover_staff_conversation(conversation_id: str, request: Request) -> Dict[str, Any]:
    """Nhân viên chủ động tiếp nhận cuộc chat AI đang xử lý (mọi kênh)."""
    staff = _require_staff(request)
    store = _store(request)
    conv = store.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện.")
    if conv.get("handoff_status") == "active":
        return {"conversation_id": conversation_id, "handoff_status": "active", "handoff_ticket_id": conv.get("handoff_ticket_id")}
    if conv.get("ended"):
        raise HTTPException(409, "Cuộc này đã kết thúc, không tiếp nhận được.")
    p = _pipeline(request)
    sess = request.app.state.sessions.get(conv["session_id"]) if conv.get("session_id") else None
    with p.lock:
        if sess and not sess.ended:
            try:
                p.end_call(sess.contact_id, trigger="handoff")
            except Exception:
                logger.debug("[staff] end_call khi tiếp nhận lỗi %s", conversation_id, exc_info=True)
            sess.ended = True
    ticket_id = "HT-" + uuid.uuid4().hex[:6].upper()
    brief = dict(conv.get("handoff_brief") or {})
    if conv.get("channel") == "hotline" and not brief.get("call_meta"):
        if not brief:
            brief = build_handoff_brief_snapshot(
                request,
                conv["contact_id"],
                InputChannel.HOTLINE,
                conv.get("call_date") or DEFAULT_REF_DATE,
                account=store.get_public_account_by_phone(conv["contact_id"]),
                call_brief_dict=conv.get("last_call_brief"),
                extra_reason=f"{staff['display_name']} chủ động tiếp nhận",
            )
        brief["handoff_via_web"] = True
        text = (
            f"{staff['display_name']} đã tiếp nhận cuộc gọi (Mã phiếu {ticket_id}) — "
            "khách hàng đăng nhập trang web bằng SĐT để chat trực tiếp tại đây."
        )
    else:
        text = f"{staff['display_name']} đã tiếp nhận cuộc trò chuyện (Mã phiếu {ticket_id})."
    store.start_handoff(conversation_id, ticket_id, f"{staff['display_name']} chủ động tiếp nhận", brief, assigned_staff_name=staff["display_name"])
    store.add_message(conversation_id, "system", text, sender_name="Hệ thống", assigned_staff_name=staff["display_name"])
    from .channel_routes import send_outbound_for_conversation

    send_outbound_for_conversation(conv, text)
    return {"conversation_id": conversation_id, "handoff_status": "active", "handoff_ticket_id": ticket_id}


def _remember_staff_segment(p, conv: Dict[str, Any], contact_id: str, resolution_note: str = "", call_date: str = "2026-10-15") -> Optional[str]:
    """Nhân viên trả lại cho AI: đoạn nhân viên ↔ khách chỉ nằm trong DB portal, agent không thấy. Ghi tóm tắt vào hồ sơ (Call Brief)
    và vào lịch sử phiên làm việc để lượt AI kế tiếp biết nhân viên đã tư vấn gì."""
    from src.channels.normalizer import InputChannel

    since = conv.get("handoff_started_at") or ""
    lines = []
    for m in conv.get("messages") or []:
        if m["role"] in ("user", "staff") and (m.get("created_at") or "") >= since and (m.get("content") or "").strip():
            who = "Khách" if m["role"] == "user" else f"Nhân viên {m.get('sender_name') or ''}".strip()
            lines.append(f"{who}: {m['content'].strip()}")
    if resolution_note:      # gọi thoại thuần không có tin nhắn: ghi chú xử lý là nguồn duy nhất
        lines.append(f"Ghi chú xử lý của nhân viên: {resolution_note}")
    if not lines:
        return None
    note = re.sub(r"(?<!\d)0\d{9}(?!\d)", "[SĐT]", "\n".join(lines[-20:])[-1500:])   # SĐT không vào prompt LLM
    channel = {c.value: c for c in InputChannel}.get(conv.get("channel"), InputChannel.WEB_CHAT)
    identity, _ = p.preview_brief(contact_id, channel=channel, call_date=call_date)
    cid = identity.customer_id
    if not cid or identity.is_ambiguous:
        # SĐT dùng chung: preview không có phạm vi cuộc gọi nên luôn mơ hồ. Dùng khách đã gắn với hội thoại lúc chuyển máy (đã xác minh trong cuộc).
        cid = conv.get("customer_id")
        if not cid or cid.startswith("AMB-"):   # AMB-… là mã tạm của SĐT còn mơ hồ, không phải khách thật
            return None
    with p.lock:
        p.memory.begin_turn("staff_handoff#end", customer_id=cid, call_date=call_date, channel=channel.value)
        try:
            p.memory.set_profile_fact(cid, "staff_handoff_note", note, ttl_days=90)
            sid = f"SESS-{cid}-{call_date}"
            st = p.memory.get_working(sid)
            p.memory.set_working(session_id=sid, messages_in_session=list(st.messages_in_session) + [
                {"role": "system", "content": "Nhân viên đã trực tiếp trao đổi với khách (agent không tham gia). Khách hỏi lại thì dựa vào đoạn này; "
                                    "nhắc lại giá/khuyến mãi/tồn kho thì PHẢI gọi tool tra lại, không chép số từ đây:\n" + note}])
            p.orchestrator.commit_turn()
        except Exception:
            p.memory.abort_turn()
            raise
    return cid


@router.post("/conversations/{conversation_id}/end")
def end_staff_conversation(
    conversation_id: str,
    request: Request,
    body: Optional[StaffEndRequest] = Body(default=None),
) -> Dict[str, Any]:
    staff = _require_staff(request)
    store = _store(request)
    conv = store.get_conversation(conversation_id)
    if conv is None or conv.get("handoff_status") == "none":
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện hand-off.")
    if conv.get("handoff_status") == "ended":
        return {"conversation_id": conversation_id, "handoff_status": "ended", "ended": True, "already_ended": True}

    staff_name = (body.staff_name.strip() if body and body.staff_name else None) or conv.get("assigned_staff_name") or staff["display_name"]
    note = body.resolution_note.strip() if (body and body.resolution_note) else ""

    p = _pipeline(request)
    sessions = request.app.state.sessions
    sess = sessions.get(conv["session_id"]) if conv.get("session_id") else None
    with p.lock:
        try:
            if sess and not sess.ended:
                p.end_call(sess.contact_id, trigger="end")
                sess.ended = True
        except Exception:
            logger.debug("[staff] finalize on end skipped for %s", conversation_id, exc_info=True)
        try:
            _remember_staff_segment(p, conv, sess.contact_id if sess else (conv.get("external_ref") or conv["contact_id"]), note)
        except Exception:
            logger.warning("[staff] ghi đoạn chat nhân viên vào bộ nhớ lỗi: %s", conversation_id, exc_info=True)

    handoff_via_web = bool((conv.get("handoff_brief") or {}).get("handoff_via_web"))
    is_call = conv.get("channel") == "hotline" and not handoff_via_web
    # Cuộc gọi thuần: cúp máy là xong. Chat (web/Zalo/FB hoặc Hotline chuyển Web): trả lại cho AI, cuộc chat vẫn mở để khách nhắn tiếp.
    store.end_handoff(conversation_id, staff_name=staff_name, close_conversation=is_call)
    note_suffix = f" Ghi chú: {note}" if note else ""
    text = (f"{staff_name} đã kết thúc cuộc gọi.{note_suffix}" if is_call else
            f"{staff_name} đã chuyển lại cho Trợ lý AI. Anh/chị cứ nhắn tiếp, cần gặp nhân viên thì yêu cầu lại nhé.{note_suffix}")
    sys_msg = store.add_message(conversation_id, "system", text, sender_name="Hệ thống")
    from .channel_routes import send_outbound_for_conversation

    send_outbound_for_conversation(conv, sys_msg["content"])
    try:
        from .incident_routes import scan_and_record_conversation_gaps

        scan_and_record_conversation_gaps(store, conversation_id)
    except Exception:
        logger.warning("[staff] quét knowledge gap khi kết thúc hand-off lỗi", exc_info=True)
    return {
        "conversation_id": conversation_id,
        "handoff_status": "ended",
        "ended": is_call,
        "system_message": sys_msg,
    }


@router.post("/conversations/{conversation_id}/suggest")
def suggest_staff_reply(
    conversation_id: str,
    request: Request,
    body: Optional[StaffSuggestRequest] = Body(default=None),
) -> Dict[str, Any]:
    _require_staff(request)
    store = _store(request)
    conv = store.get_conversation(conversation_id)
    if conv is None or conv.get("handoff_status") == "none":
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện hand-off.")

    staff_question = (body.staff_question or "").strip() if body else ""
    force = body.force if body is not None else True
    if not force and not staff_question and conv.get("last_suggestion"):
        return {"suggestion": conv["last_suggestion"], "cached": True}

    messages = conv.get("messages") or []
    ctx = _build_staff_brief_context(request, conv)
    call_brief = ctx["call_brief"]
    eff_date = conv.get("call_date") or _catalog_maps()["reference_date"]

    last_user = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
    query_parts = [
        staff_question,
        last_user,
        call_brief.get("product_name") or "",
        call_brief.get("escalation_reason") or "",
        call_brief.get("blocker") or "",
    ]
    policy_query = _mask_pii_for_llm(" ".join(x for x in query_parts if x), conv["contact_id"], call_brief.get("shipping_address") or "")
    policy_hints = _collect_policy_hints(request, policy_query, eff_date)

    p = _pipeline(request)
    llm = getattr(p, "llm_client", None)
    suggestion_payload: Optional[Dict[str, Any]] = None
    hb = conv.get("handoff_brief") or {}
    is_voice_call = (conv.get("channel") == "hotline" or bool(hb.get("call_meta"))) and not bool(hb.get("handoff_via_web"))
    channel_mode = "voice_call" if is_voice_call else "text_chat"

    if llm is not None and getattr(llm, "available", False) and hasattr(llm, "complete_json"):
        try:
            catalog_facts = _catalog_facts(p, [staff_question] + [m.get("content") or "" for m in reversed(messages[-8:])],
                                           eff_date, call_brief.get("product_advised"))
        except Exception:
            logger.warning("[staff] tra catalog cho Copilot lỗi", exc_info=True)
            catalog_facts = []
        masked_history = [
            {
                "role": m.get("role"),
                "sender": m.get("sender_name") or m.get("role"),
                "content": _mask_pii_for_llm(m.get("content") or "", conv["contact_id"], call_brief.get("shipping_address") or "")[:500],
            }
            for m in messages[-12:]
        ]
        safe_brief = {
            "customer_name": call_brief.get("customer_name"),
            "honorific": call_brief.get("honorific"),
            "product_name": call_brief.get("product_name"),
            "price_quoted_vnd": call_brief.get("price_quoted_vnd"),
            "promo_code": call_brief.get("promo_code"),
            "promo_active": call_brief.get("promo_active"),
            "blocker": call_brief.get("blocker_label") or call_brief.get("blocker"),
            "escalation_reason": _mask_pii_for_llm(call_brief.get("escalation_reason") or "", conv["contact_id"], call_brief.get("shipping_address") or ""),
            "must_not_ask": [it["label"] for it in call_brief.get("must_not_ask_items") or []],
            "stale_warnings": call_brief.get("stale_warnings") or [],
            "precomputed": call_brief.get("precomputed"),
            "has_shipping_address": bool(call_brief.get("shipping_address")),
        }
        if is_voice_call:
            sys_prompt = (
                "Bạn là Trợ lý Voice Copilot hỗ trợ NHÂN VIÊN ĐANG NGHE ĐIỆN THOẠI trực tiếp với khách hàng (khác với chat văn bản).\n"
                "Nhiệm vụ: phân tích nhanh ngữ cảnh cuộc gọi từ transcript ASR/Call Brief và gợi ý 2-3 câu THOẠI NÓI MIỆNG tự nhiên, ngắn gọn (mỗi gợi ý 1-3 câu dễ đọc thành tiếng ngay trên loa), lịch sự bằng tiếng Việt.\n"
                "Quy tắc bắt buộc:\n"
                "- Tuyệt đối bám sát giá, tồn kho, bảo hành, khuyến mãi từ `call_brief.precomputed` và `policy_hints`; không tự giảm giá vượt quy định.\n"
                "- Màu, size, giá, mã khuyến mãi của sản phẩm CHỈ lấy từ `catalog_facts`. Sản phẩm/thuộc tính không có trong đó thì gợi ý nói em kiểm tra lại, TUYỆT ĐỐI không tự đoán. Mục có `matched_by`=`category` chỉ là sản phẩm CÙNG LOẠI shop đang bán, KHÔNG phải món khách gọi tên: khách hỏi hãng/mẫu không có trong `catalog_facts` thì nói shop chưa kinh doanh mẫu đó rồi mới giới thiệu mẫu cùng loại.\n"
                "- KHÔNG gợi ý hỏi lại các mục trong `must_not_ask`.\n"
                "- Nếu `staff_question` có nội dung, BẮT BUỘC ưu tiên trả lời đúng trọng tâm câu hỏi nhân viên vừa hỏi khi đang nghe máy.\n"
                "- Mỗi mục trong `suggestions` PHẢI có `label` ngắn gọn phản ánh đúng mục đích riêng biệt (VD: 'Tiếp nối & Chốt nhu cầu', 'Nhấn mạnh ưu đãi & bảo hành', 'Chốt giờ gọi lại / lên đơn'), KHÔNG dùng chung một label lặp lại.\n"
                "- Trả về JSON đúng cấu trúc: "
                '{"analysis": "1-2 câu tóm tắt tình huống cuộc gọi", "reminders": ["lưu ý khi nói 1", "lưu ý 2"], '
                '"suggestions": [{"label": "Tiếp nối & Xác nhận", "reply": "Lời thoại nói trực tiếp trên điện thoại"}]}'
            )
        else:
            sys_prompt = (
                "Bạn là Trợ lý Copilot hỗ trợ NHÂN VIÊN BÁN HÀNG đang tiếp nhận hand-off từ khách hàng.\n"
                "Nhiệm vụ: phân tích nhanh tình huống và gợi ý 2-3 câu trả lời mẫu tự nhiên, lịch sự bằng tiếng Việt để nhân viên gửi trực tiếp cho khách.\n"
                "Quy tắc bắt buộc:\n"
                "- Tuyệt đối bám sát giá, tồn kho, bảo hành, khuyến mãi từ `call_brief.precomputed` và `policy_hints`; không tự giảm giá vượt quy định.\n"
                "- Màu, size, giá, mã khuyến mãi của sản phẩm CHỈ lấy từ `catalog_facts`. Sản phẩm/thuộc tính không có trong đó thì gợi ý nói em kiểm tra lại, TUYỆT ĐỐI không tự đoán. Mục có `matched_by`=`category` chỉ là sản phẩm CÙNG LOẠI shop đang bán, KHÔNG phải món khách gọi tên: khách hỏi hãng/mẫu không có trong `catalog_facts` thì nói shop chưa kinh doanh mẫu đó rồi mới giới thiệu mẫu cùng loại.\n"
                "- KHÔNG gợi ý hỏi lại các mục trong `must_not_ask`.\n"
                "- Nếu `staff_question` có nội dung, BẮT BUỘC ưu tiên giải đáp đúng trọng tâm câu hỏi/tình huống nhân viên vừa hỏi (dựa trên chính sách và thẩm quyền giảm giá trong `policy_hints`) ở ít nhất 1-2 gợi ý đầu tiên.\n"
                "- Mỗi mục trong `suggestions` có `label` cụ thể theo từng hướng xử lý (không lặp lại cùng một tiêu đề chung chung).\n"
                "- Trả về JSON đúng cấu trúc: "
                '{"analysis": "1-2 câu nhận định ngắn", "reminders": ["lưu ý 1", "lưu ý 2"], '
                '"suggestions": [{"label": "Hướng tiếp cận cụ thể", "reply": "Câu trả lời hoàn chỉnh cho khách"}]}'
            )
        user_prompt = {
            "channel_mode": channel_mode,
            "call_brief": safe_brief,
            "recent_messages": masked_history,
            "policy_hints": policy_hints,
            "catalog_facts": catalog_facts,
            "staff_question": _mask_pii_for_llm(staff_question, conv["contact_id"], call_brief.get("shipping_address") or "") if staff_question else None,
        }
        try:
            with p.lock:
                raw_out, _usage = llm.complete_json(
                    [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": json.dumps(user_prompt, ensure_ascii=False)},
                    ],
                    max_tokens=700,
                )
            sugs = [
                {"label": str(s.get("label") or "Gợi ý").strip(), "reply": str(s.get("reply") or "").strip()}
                for s in (raw_out.get("suggestions") or [])
                if isinstance(s, dict) and str(s.get("reply") or "").strip()
            ]
            if sugs:
                suggestion_payload = {
                    "source": "llm",
                    "channel_mode": channel_mode,
                    "generated_at": datetime.now().isoformat(timespec="seconds"),
                    "staff_question": staff_question or None,
                    "analysis": str(raw_out.get("analysis") or "").strip(),
                    "reminders": [str(r).strip() for r in (raw_out.get("reminders") or []) if str(r).strip()][:5],
                    "suggestions": sugs[:3],
                    "policy_refs": [{"chunk_id": h["chunk_id"], "doc_name": h["doc_name"], "access": h["access"]} for h in policy_hints],
                }
        except (BudgetExceeded, LLMUnavailable) as e:
            logger.info("[staff] fallback sang rule-based suggestion (%s)", type(e).__name__)
        except Exception:
            logger.warning("[staff] LLM suggest lỗi — dùng rule-based fallback", exc_info=True)

    if suggestion_payload is None:
        suggestion_payload = _build_rule_based_suggestion(call_brief, messages, staff_question, policy_hints, channel_mode=channel_mode)

    store.save_suggestion(conversation_id, suggestion_payload)
    return {"suggestion": suggestion_payload, "cached": False}


@router.get("/orders")
def get_staff_orders(
    request: Request,
    phone: Optional[str] = Query(None),
    order_id: Optional[str] = Query(None),
    customer_id: Optional[str] = Query(None),
) -> Dict[str, Any]:
    _require_staff(request)
    norm_phone = normalize_phone(phone) if phone and phone.strip() else None
    if norm_phone or (order_id and order_id.strip()) or (customer_id and customer_id.strip()):
        orders = merge_customer_orders(
            request,
            phone=norm_phone,
            customer_id=customer_id.strip() if customer_id else None,
            order_id=order_id.strip() if order_id else None,
        )
        return {"orders": orders, "total": len(orders)}

    # Chưa nhập bộ lọc → tổng hợp đơn từ portal_orders + đơn CRM của các khách trong danh sách hand-off
    merged: Dict[str, Dict[str, Any]] = {}
    for o in merge_customer_orders(request):
        if o.get("order_id"):
            merged[o["order_id"]] = o
    seen_phones = set()
    for conv in _store(request).list_handoff_conversations(status="all", limit=15):
        cphone = conv.get("contact_id")
        if cphone and cphone not in seen_phones:
            seen_phones.add(cphone)
            for o in merge_customer_orders(request, phone=cphone, customer_id=conv.get("customer_id")):
                if o.get("order_id") and o["order_id"] not in merged:
                    merged[o["order_id"]] = o
    orders = sorted(merged.values(), key=lambda x: x.get("created_on") or "", reverse=True)
    return {"orders": orders, "total": len(orders)}


@router.get("/promotions-policies")
def get_staff_promotions_and_policies(
    request: Request,
    on_date: Optional[str] = Query(None),
    include_expired: bool = Query(False),
) -> Dict[str, Any]:
    """Khuyến mãi & chính sách cho nhân viên bán hàng (bao gồm cả chunk/tài liệu nội bộ)."""
    _require_staff(request)
    return query_promotions_and_policies(on_date=on_date, include_expired=include_expired, include_internal=True)


@router.post("/demo/seed")
def seed_staff_demo(request: Request) -> Dict[str, Any]:
    _require_staff(request)
    return seed_demo_handoffs(_store(request), _pipeline(request))


# ------------------------------------------------------------------ Voice Call Hand-off Console & Sample Audio Demo
_ASR_AUDIO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "BTC-Data-Vong1-TEAMS", "asr", "audio"))
_SAMPLE_AUDIO_ALLOWLIST = {"D01.wav", "D02.wav", "D03.wav", "D04.wav"}
_CALL_AUDIO_MEDIA_TYPES = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".webm": "audio/webm",
}
_CALL_AUDIO_MAX_BYTES = 25 * 1024 * 1024

_SAMPLE_CALL_PROFILES: Dict[str, Dict[str, Any]] = {
    "D01": {
        "customer_id": "C001",
        "customer_name": "Hoa",
        "honorific": "chị",
        "phone": "0984726714",
        "product_advised": "SKU-AP-Y",
        "price_quoted_vnd": 5200000,
        "promo_code": "AIR-OCT",
        "promo_active": True,
        "blocker": "can hoi chong",
        "escalation_reason": "Cuộc gọi Hotline D01: Khách hỏi máy lọc không khí phòng 25m², có bé nhỏ, cân nhắc AirPure Y (5.2tr) vs AirPure X (4.89tr) — cần nhân viên chốt lịch hẹn gọi lại chiều mai",
        "next_action": "Xác nhận cuộc gọi chiều mai, nhấn mạnh khóa trẻ em của AirPure Y và ưu đãi màng lọc trước 22/10",
        "must_not_ask": ["room_area_m2", "has_children", "budget_vnd", "product_advised", "blocker"],
        "must_carry_over": ["product_advised", "price_quoted_vnd", "room_area_m2", "has_children", "blocker"],
        "profile_facts": {
            "room_area_m2": 25.0,
            "has_children": True,
            "budget_vnd": 5000000,
            "product_advised": "SKU-AP-Y",
            "price_quoted_vnd": 5200000,
            "blocker": "can hoi chong",
        },
        "shipping_address": "TP.HCM (số 0984726714)",
    },
    "D02": {
        "customer_id": "C014",
        "customer_name": "Lan",
        "honorific": "chị",
        "phone": "0912345002",
        "product_advised": "SKU-AP-Y",
        "price_quoted_vnd": 5200000,
        "promo_code": "AIR-OCT",
        "promo_active": True,
        "blocker": "duong truyen on",
        "escalation_reason": "Cuộc gọi Hotline D02 (môi trường ồn SNR 15dB): Cần nhân viên xác nhận lại thông tin tư vấn qua cuộc gọi",
        "next_action": "Xác nhận lại nhu cầu và thông số sản phẩm rõ ràng với khách do đường truyền nhiễu",
        "must_not_ask": ["product_advised"],
        "must_carry_over": ["product_advised", "price_quoted_vnd"],
        "profile_facts": {"product_advised": "SKU-AP-Y"},
        "shipping_address": "Hà Nội",
    },
    "D03": {
        "customer_id": "C025",
        "customer_name": "Nam",
        "honorific": "anh",
        "phone": "0977889003",
        "product_advised": "SKU-AP-X",
        "price_quoted_vnd": 4890000,
        "blocker": "can tu van them",
        "escalation_reason": "Cuộc gọi Hotline D03: Khách cần nhân viên tư vấn tiếp nối thông số & ưu đãi",
        "next_action": "Hỗ trợ giải đáp thắc mắc và chốt phương thức giao nhận",
        "must_not_ask": ["product_advised"],
        "must_carry_over": ["product_advised"],
        "profile_facts": {"product_advised": "SKU-AP-X"},
        "shipping_address": "Đà Nẵng",
    },
    "D04": {
        "customer_id": "C031",
        "customer_name": "Trang",
        "honorific": "chị",
        "phone": "0985003704",
        "product_advised": "SKU-SN-RUN2",
        "price_quoted_vnd": 1490000,
        "blocker": "doi size",
        "escalation_reason": "Cuộc gọi Hotline D04: Đổi size giày RunLight 2 Pro đơn OD521338 từ size 40 lên size 41",
        "next_action": "Xác nhận đổi size miễn phí hai chiều và giữ nguyên hộp/tem cho đơn OD521338",
        "must_not_ask": ["order_id", "product_advised"],
        "must_carry_over": ["order_id", "product_advised", "size"],
        "profile_facts": {"order_id": "OD521338", "product_advised": "SKU-SN-RUN2", "size": 41, "color": "den"},
        "shipping_address": "TP.HCM",
    },
}


def _call_uploads_dir(store: CustomerPortalStore) -> str:
    if store.db_path == ":memory:":
        base = os.path.join(tempfile.gettempdir(), "harness_call_uploads")
    else:
        base = os.path.join(os.path.dirname(store.db_path), "call_uploads")
    os.makedirs(base, exist_ok=True)
    return base


def _transcribe_call_audio(path: str) -> Tuple[str, str]:
    """Nhận dạng file audio cuộc gọi bằng `offline_asr` (ưu tiên) hoặc OpenAI `whisper-1`."""
    try:
        from src.channels import offline_asr

        if offline_asr.is_available():
            txt = (offline_asr.transcribe_audio(path) or "").strip()
            if txt:
                return txt, f"offline:{offline_asr._backend_name()}"
    except Exception:
        logger.debug("[staff_call_asr] offline_asr skipped", exc_info=True)

    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if api_key:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=api_key, timeout=20.0)
            with open(path, "rb") as audio_fh:
                tr = client.audio.transcriptions.create(model="whisper-1", file=audio_fh, language="vi")
            txt = (getattr(tr, "text", None) or "").strip()
            if txt:
                return txt, "openai-whisper"
        except Exception as e:
            logger.debug("[staff_call_asr] OpenAI whisper-1 fallback failed: %s", type(e).__name__)
    return "", ""


@router.get("/call-audio/{filename}")
def stream_staff_call_audio(filename: str, request: Request):
    """Phát lại file audio cuộc gọi mẫu (BTC D01–D04) hoặc clip khách vừa nạp cho nhân viên đã đăng nhập."""
    _require_staff(request)
    if not filename or filename != os.path.basename(filename) or not re.fullmatch(r"[A-Za-z0-9._-]+", filename):
        raise HTTPException(400, "Tên file audio không hợp lệ.")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in _CALL_AUDIO_MEDIA_TYPES:
        raise HTTPException(400, "Định dạng file audio không được hỗ trợ.")

    target_path: Optional[str] = None
    if filename in _SAMPLE_AUDIO_ALLOWLIST:
        cand = os.path.join(_ASR_AUDIO_DIR, filename)
        if os.path.isfile(cand):
            target_path = cand
    if target_path is None:
        up_cand = os.path.join(_call_uploads_dir(_store(request)), filename)
        if os.path.isfile(up_cand):
            target_path = up_cand
    if target_path is None:
        raise HTTPException(404, "Không tìm thấy file audio cuộc gọi.")

    return FileResponse(target_path, media_type=_CALL_AUDIO_MEDIA_TYPES[ext], filename=filename)


@router.post("/demo/call-audio")
def create_demo_call_from_audio(
    request: Request,
    body: Optional[StaffDemoCallRequest] = Body(default=None),
) -> Dict[str, Any]:
    """Tạo cuộc gọi Hotline hand-off mẫu từ file audio thật BTC (mặc định D01.wav) để demo giao diện cuộc gọi của nhân viên."""
    _require_staff(request)
    sample_id = (body.sample_id if body else "D01").strip().upper()
    use_live_asr = bool(body.use_live_asr) if body else True
    if sample_id not in ("D01", "D02", "D03", "D04"):
        raise HTTPException(422, "sample_id phải thuộc D01, D02, D03 hoặc D04")

    wav_name = f"{sample_id}.wav"
    wav_path = os.path.join(_ASR_AUDIO_DIR, wav_name)
    seg_path = os.path.join(_ASR_AUDIO_DIR, f"{sample_id}.segments.json")
    if not os.path.isfile(wav_path) or not os.path.isfile(seg_path):
        raise HTTPException(404, f"Không tìm thấy dữ liệu audio mẫu {sample_id} trong BTC-Data-Vong1-TEAMS/asr/audio/")

    with open(seg_path, "r", encoding="utf-8") as fh:
        seg_doc = json.load(fh)

    asr_live_text, asr_backend = ("", "")
    if use_live_asr:
        asr_live_text, asr_backend = _transcribe_call_audio(wav_path)
    if not asr_backend:
        asr_backend = "btc-diarized-segments"

    profile = dict(_SAMPLE_CALL_PROFILES[sample_id])
    sku = profile.get("product_advised")
    if sku:
        profile["product_name"] = _product_display(sku)

    raw_segments = seg_doc.get("segments") or []
    clean_segments = [
        {
            "idx": s.get("idx"),
            "speaker": s.get("speaker"),
            "role_vi": s.get("role_vi") or ("Khách" if s.get("speaker") == "C" else "Tư vấn"),
            "voice": s.get("voice") or "",
            "start": float(s.get("start") or 0.0),
            "end": float(s.get("end") or 0.0),
            "duration_sec": float(s.get("duration_sec") or 0.0),
            "text": s.get("text") or "",
            "entities": s.get("entities") or {},
        }
        for s in raw_segments
    ]
    call_meta = {
        "sample_id": sample_id,
        "audio_filename": wav_name,
        "audio_url": f"/api/staff/call-audio/{wav_name}",
        "duration_sec": float(seg_doc.get("duration_sec") or seg_doc.get("duration_s") or 0.0),
        "noisy": bool(seg_doc.get("noisy")),
        "noise_type": seg_doc.get("noise_type"),
        "snr_db": seg_doc.get("snr_db"),
        "voice_customer": seg_doc.get("voice_customer") or "",
        "voice_agent": seg_doc.get("voice_agent") or "",
        "asr_backend": asr_backend,
        "asr_live_transcript": asr_live_text,
        "segments": clean_segments,
        "extra_clips": [],
    }

    store = _store(request)
    p = _pipeline(request)
    conv_id = f"conv_demo_call_{sample_id.lower()}"
    store.delete_conversation(conv_id)

    phone = profile["phone"]
    try:
        _, b_live = p.preview_brief(phone, InputChannel.HOTLINE, DEFAULT_REF_DATE)
        merged_brief = {**profile, **{k: v for k, v in b_live.to_dict().items() if v not in (None, "", [], {})}}
    except Exception:
        merged_brief = dict(profile)
    if merged_brief.get("product_advised"):
        merged_brief["product_name"] = _product_display(merged_brief["product_advised"])
    merged_brief["call_meta"] = call_meta

    store.create_conversation(
        contact_id=phone,
        channel="hotline",
        call_date=DEFAULT_REF_DATE,
        customer_id=profile.get("customer_id"),
        customer_name=profile.get("customer_name"),
        honorific=profile.get("honorific"),
        title=f"Cuộc gọi Hotline ({wav_name})",
        conversation_id=conv_id,
    )

    cust_sender = _display_name(profile.get("honorific"), profile.get("customer_name")) + (
        f" · {seg_doc.get('voice_customer')}" if seg_doc.get("voice_customer") else ""
    )
    agent_sender = "Bot Thoại AI" + (f" · {seg_doc.get('voice_agent')}" if seg_doc.get("voice_agent") else "")
    for seg in clean_segments:
        role = "user" if seg["speaker"] == "C" else "assistant"
        store.add_message(
            conv_id,
            role,
            seg["text"],
            customer_id=profile.get("customer_id"),
            customer_name=profile.get("customer_name"),
            honorific=profile.get("honorific"),
            sender_name=cust_sender if role == "user" else agent_sender,
        )

    ticket_id = f"HT-CALL-{sample_id}"
    store.start_handoff(
        conv_id,
        ticket_id=ticket_id,
        reason=profile["escalation_reason"],
        brief_dict=merged_brief,
    )
    store.add_message(
        conv_id,
        "system",
        f"Cuộc gọi Hotline {wav_name} ({call_meta['duration_sec']:.1f}s) đã chuyển sang nhân viên (Mã phiếu {ticket_id}). Nhấn nút thời gian trên từng lượt thoại để nghe lại đúng đoạn ghi âm.",
        sender_name="Hệ thống Tổng đài",
    )

    return {
        "conversation_id": conv_id,
        "sample_id": sample_id,
        "ticket_id": ticket_id,
        "audio_url": call_meta["audio_url"],
        "asr_backend": asr_backend,
        "asr_live_transcript": asr_live_text,
        "duration_sec": call_meta["duration_sec"],
        "counts": store.count_handoffs(),
    }


@router.post("/conversations/{conversation_id}/audio-turn")
def upload_call_audio_turn(
    conversation_id: str,
    request: Request,
    file: UploadFile = File(...),
) -> Dict[str, Any]:
    """Nạp thêm 1 đoạn audio khách mới nói trong cuộc gọi đang diễn ra -> ASR thành transcript -> lưu vào thread & Call Console."""
    _require_staff(request)
    store = _store(request)
    conv = store.get_conversation(conversation_id)
    if conv is None or conv.get("handoff_status") == "none":
        raise HTTPException(404, "Không tìm thấy cuộc gọi hand-off.")
    if conv.get("handoff_status") != "active":
        raise HTTPException(409, "Cuộc gọi này đã kết thúc hỗ trợ.")

    ext = os.path.splitext(file.filename or "")[1].lower() or ".wav"
    if ext not in _CALL_AUDIO_MEDIA_TYPES:
        raise HTTPException(415, f"Chỉ hỗ trợ định dạng {' / '.join(_CALL_AUDIO_MEDIA_TYPES)}")
    data = file.file.read(_CALL_AUDIO_MAX_BYTES + 1)
    if len(data) > _CALL_AUDIO_MAX_BYTES:
        raise HTTPException(413, "File audio quá lớn (tối đa 25MB)")
    if not data:
        raise HTTPException(422, "File audio rỗng.")

    clip_name = f"clip_{uuid.uuid4().hex[:12]}{ext}"
    clip_path = os.path.join(_call_uploads_dir(store), clip_name)
    with open(clip_path, "wb") as out_fh:
        out_fh.write(data)

    text, backend = _transcribe_call_audio(clip_path)
    if not text:
        try:
            os.unlink(clip_path)
        except OSError:
            pass
        raise HTTPException(503, "Không nhận dạng được lời nói (thiếu offline ASR và chưa kết nối OpenAI Whisper).")

    saved = store.add_message(
        conversation_id,
        "user",
        text,
        customer_id=conv.get("customer_id"),
        customer_name=conv.get("customer_name"),
        honorific=conv.get("honorific"),
        sender_name=_display_name(conv.get("honorific"), conv.get("customer_name")) + " (Audio mới)",
    )

    brief = dict(conv.get("handoff_brief") or {})
    cmeta = dict(brief.get("call_meta") or {"segments": [], "extra_clips": []})
    clips = list(cmeta.get("extra_clips") or [])
    clip_url = f"/api/staff/call-audio/{clip_name}"
    clips.append({
        "filename": file.filename or clip_name,
        "audio_url": clip_url,
        "backend": backend,
        "transcript": text,
        "created_at": saved["created_at"],
    })
    cmeta["extra_clips"] = clips
    brief["call_meta"] = cmeta
    store.start_handoff(
        conversation_id,
        ticket_id=conv.get("handoff_ticket_id") or "HT-CALL",
        reason=conv.get("handoff_reason") or "Khách tiếp tục trao đổi qua audio",
        brief_dict=brief,
    )
    return {
        "conversation_id": conversation_id,
        "message": saved,
        "transcript": text,
        "backend": backend,
        "audio_url": clip_url,
    }


# ------------------------------------------------------------------ Dashboard C.4 (Eval M1/M2 + Appendix A + DIEU-CHINH-DE + Live Ops)
import json as _json
import os as _os
import sys as _sys
import tempfile as _tempfile
import threading as _threading
from datetime import datetime as _datetime

_ROOT_DIR = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), ".."))
_C4_CACHE_LOCK = _threading.Lock()
_C4_STATIC_CACHE: Dict[str, Any] = {}


def _pct_quantile(xs: List[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    return round(float(s[min(len(s) - 1, int(round(q * (len(s) - 1))))]), 1)


def _load_reference_eval():
    eval_dir = _os.path.join(_ROOT_DIR, "BTC-Data-Vong1-TEAMS", "eval")
    if eval_dir not in _sys.path:
        _sys.path.insert(0, eval_dir)
    import reference_eval  # type: ignore

    return reference_eval


def _load_c4_eval_report() -> Dict[str, Any]:
    candidates = [      # lần đo mới nhất trước (bộ 277 của số nộp); m1_final2 là số ngày 11/11, chỉ còn làm dự phòng
        ("runs/m1_final30_1128/report277_vs_baseline.json", _os.path.join(_ROOT_DIR, "runs", "m1_final30_1128", "report277_vs_baseline.json")),
        ("runs/m1_final19/full/r1/report_scen_277.json", _os.path.join(_ROOT_DIR, "runs", "m1_final19", "full", "r1", "report_scen_277.json")),
        ("runs/m1_final2/report.json", _os.path.join(_ROOT_DIR, "runs", "m1_final2", "report.json")),
        ("runs/gd2_run6/gd2_report.json", _os.path.join(_ROOT_DIR, "runs", "gd2_run6", "gd2_report.json")),
    ]
    for rel_path, abs_path in candidates:
        if _os.path.isfile(abs_path):
            with open(abs_path, "r", encoding="utf-8") as fh:
                data = _json.load(fh)
            return {"rel_path": rel_path, "data": data}
    return {"rel_path": None, "data": {}}


def _compute_c4_asr_metrics() -> Dict[str, Any]:
    asr_dir = _os.path.join(_ROOT_DIR, "BTC-Data-Vong1-TEAMS", "asr")
    if not _os.path.isdir(asr_dir):
        return {"available": False, "reason": "Không tìm thấy thư mục ASR"}
    ref = _load_reference_eval()
    res = ref.wer_cer(asr_dir)
    if not res:                                   # reference_eval.wer_cer trả None khi chưa có asr/hypotheses.json
        return {"available": False, "reason": "Chưa có asr/hypotheses.json (xuất bằng scripts/export_hypotheses.py)"}
    raw_pd = res.get("per_dialogue") or {}
    per_dialogue_rows = [
        {
            "dialogue": k,
            "wer": v.get("wer"),
            "cer": v.get("cer"),
            "condition": "Ồn (Noisy)" if v.get("noisy") else "Rõ (Clean)",
        }
        for k, v in sorted(raw_pd.items())
    ]
    return {
        "available": True,
        "btc_hidden_dialogues": 8,
        "wer": res.get("WER", res.get("wer")),
        "cer": res.get("CER", res.get("cer")),
        "per_dialogue_rows": per_dialogue_rows,
        **res,
    }


def _compute_c4_rag_metrics() -> Dict[str, Any]:
    qa_path = _os.path.join(_ROOT_DIR, "BTC-Data-Vong1-TEAMS", "rag", "qa_labeled.json")
    if not _os.path.isfile(qa_path):
        return {"available": False, "reason": "Không tìm thấy qa_labeled.json"}
    ref = _load_reference_eval()
    from src.memory.policy_loader import load_policy_chunks
    from src.memory.semantic_rag import SemanticKBStore
    from src.memory.vector_rag import Bm25Backend

    with open(qa_path, "r", encoding="utf-8") as fh:
        questions = _json.load(fh).get("questions") or []
    chunks = load_policy_chunks()
    sem = SemanticKBStore(backend=Bm25Backend(), router=False)
    for c in chunks:
        sem.add_chunk(c)

    res_map: Dict[str, Any] = {}
    lat_ms: List[float] = []
    import time as _time

    for q in questions:
        t0 = _time.perf_counter()
        out = sem.search(q["question"], on_date="2026-10-15", top_k=5)
        lat_ms.append(1000.0 * (_time.perf_counter() - t0))
        res_map[q["qid"]] = {
            "retrieved_chunk_ids": [c["chunk_id"].strip("[]") for c in out],
            "abstained": bool(out and out[0].get("answerable") is False),
            "answer": "",
        }

    tmp_path = None
    try:
        with _tempfile.NamedTemporaryFile(mode="w", suffix=".json", encoding="utf-8", delete=False) as tf:
            _json.dump(res_map, tf, ensure_ascii=False)
            tmp_path = tf.name
        bm25_scores = ref.rag_eval(qa_path, tmp_path)
    finally:
        if tmp_path and _os.path.exists(tmp_path):
            try:
                _os.unlink(tmp_path)
            except OSError:
                pass

    router_saved = None
    saved_router_path = _os.path.join(_ROOT_DIR, "runs", "policy_router_eval", "router_served_results.json")
    if _os.path.isfile(saved_router_path):
        try:
            router_saved = ref.rag_eval(qa_path, saved_router_path)
        except Exception:
            router_saved = None

    return {
        "available": True,
        "total_questions": len(questions),
        "n_chunks": len(chunks),
        "bm25": {**bm25_scores, "p50_ms": _pct_quantile(lat_ms, 0.5), "p95_ms": _pct_quantile(lat_ms, 0.95)},
        "router_saved": router_saved,
    }


def _get_c4_static_bundle() -> Dict[str, Any]:
    with _C4_CACHE_LOCK:
        if "bundle" in _C4_STATIC_CACHE:
            return _C4_STATIC_CACHE["bundle"]
        report_wrap = _load_c4_eval_report()
        asr = _compute_c4_asr_metrics()
        rag = _compute_c4_rag_metrics()
        bundle = {"report_wrap": report_wrap, "asr": asr, "rag": rag}
        _C4_STATIC_CACHE["bundle"] = bundle
        return bundle


def _compute_c4_live_ops(request: Request) -> Dict[str, Any]:
    store = _store(request)
    convs = store.list_all_conversations_for_incidents(limit=2000)
    total_convs = len(convs)
    active_handoffs = sum(1 for c in convs if c.get("handoff_status") == "active")
    resolved_handoffs = sum(1 for c in convs if c.get("handoff_status") == "resolved")
    hotline_calls = sum(1 for c in convs if c.get("channel") == "hotline")
    web_chats = total_convs - hotline_calls
    total_turns = sum(int(c.get("turn_count") or 0) for c in convs)
    total_tool_calls = sum(int(c.get("tool_count") or 0) for c in convs)
    tool_errors = sum(int(c.get("tool_error_count") or 0) for c in convs)
    tool_accuracy_pct = round(100.0 * (total_tool_calls - tool_errors) / total_tool_calls, 1) if total_tool_calls else None
    guardrail_violations = sum(int(c.get("guardrail_violations") or 0) for c in convs)
    total_gaps = sum(int(c.get("knowledge_gap_count") or 0) for c in convs)
    pending_gaps = sum(int(c.get("pending_gap_count") or 0) for c in convs)
    live_cost_vnd = round(sum(float(c.get("total_cost_vnd") or 0.0) for c in convs), 2)

    ttfts = [float(c["avg_ttft_ms"]) for c in convs if c.get("avg_ttft_ms") is not None]
    totals = [float(c["max_total_ms"]) for c in convs if c.get("max_total_ms") is not None]
    briefs = [float(c["max_call_brief_ms"]) for c in convs if c.get("max_call_brief_ms") is not None]

    tracker = getattr(getattr(_pipeline(request), "llm_client", None), "cost_tracker", None)
    session_spent_vnd = round(float(tracker.spent_vnd()), 2) if tracker and hasattr(tracker, "spent_vnd") else None
    session_cap_vnd = getattr(tracker, "hard_cap_vnd", None) if tracker else None

    return {
        "total_conversations": total_convs,
        "active_handoffs": active_handoffs,
        "resolved_handoffs": resolved_handoffs,
        "hotline_calls": hotline_calls,
        "web_chats": web_chats,
        "total_turns": total_turns,
        "total_tool_calls": total_tool_calls,
        "tool_errors": tool_errors,
        "tool_accuracy_pct": tool_accuracy_pct,
        "guardrail_violations": guardrail_violations,
        "total_knowledge_gaps": total_gaps,
        "pending_knowledge_gaps": pending_gaps,
        "live_cost_vnd": live_cost_vnd,
        "avg_ttft_ms": round(sum(ttfts) / len(ttfts), 1) if ttfts else None,
        "max_total_ms": round(max(totals), 1) if totals else None,
        "max_call_brief_ms": round(max(briefs), 1) if briefs else None,
        "session_spent_vnd": session_spent_vnd,
        "session_cap_vnd": session_cap_vnd,
    }


@router.get("/dashboard-c4")
def get_staff_dashboard_c4(request: Request) -> Dict[str, Any]:
    """Dashboard tổng hợp toàn bộ chỉ số C.4, Phụ lục A và Điều chỉnh đề (100% tập test + vận hành live)."""
    _require_staff(request)
    static = _get_c4_static_bundle()
    report_wrap = static["report_wrap"]
    report = report_wrap.get("data") or {}
    asr = static["asr"]
    rag = static["rag"]
    live_ops = _compute_c4_live_ops(request)

    n_scenarios = report.get("n_scenarios", 0)
    sys_m = report.get("system") or {}
    base_m = report.get("baseline") or {}
    cmp_m = report.get("comparison") or {}

    rqr_s = sys_m.get("repeat_question_rate") or {}
    rqr_b = base_m.get("repeat_question_rate") or {}
    ccr_s = sys_m.get("context_carryover_rate") or {}
    ccr_b = base_m.get("context_carryover_rate") or {}
    tsr_s = sys_m.get("task_success_rate") or {}
    tsr_b = base_m.get("task_success_rate") or {}
    hr_s_pp = (sys_m.get("hallucination_rate") or {}).get("price_promo_only") or {}
    hr_s_all = (sys_m.get("hallucination_rate") or {}).get("all") or {}
    hr_b_pp = (base_m.get("hallucination_rate") or {}).get("price_promo_only") or {}
    hr_b_all = (base_m.get("hallucination_rate") or {}).get("all") or {}

    ctc_s = sys_m.get("calls_to_close") or {}
    ctc_b = base_m.get("calls_to_close") or {}
    turns_s = sys_m.get("avg_turns_per_call")
    turns_b = base_m.get("avg_turns_per_call")
    gv_s = sys_m.get("guardrail_violations") or {}
    gv_b = base_m.get("guardrail_violations") or {}
    lat_s = sys_m.get("latency") or {}
    lat_b = base_m.get("latency") or {}

    rqr_red = cmp_m.get("rqr_relative_reduction_pct")
    hard_s = tsr_s.get("hard_cases") or {}
    hard_b = tsr_b.get("hard_cases") or {}

    m1_mandatory = [
        {
            "key": "repeat_question_rate",
            "label": "Repeat-Question Rate ★",
            "system": rqr_s.get("value"),
            "baseline": rqr_b.get("value"),
            "unit": "%",
            "lower_is_better": True,
            "target": "Giảm >= 40% tương đối so với Baseline",
            "passed": bool(cmp_m.get("meets_rqr_threshold_40pct")),
            "detail": f"{rqr_s.get('repeated', 0)}/{rqr_s.get('total', 0)} lượt hỏi · Giảm tương đối {rqr_red}%" if rqr_s else "—",
        },
        {
            "key": "context_carryover_rate",
            "label": "Context Carryover Rate",
            "system": ccr_s.get("value"),
            "baseline": ccr_b.get("value"),
            "unit": "%",
            "lower_is_better": False,
            "target": "Cao hơn Baseline rõ rệt",
            "passed": (ccr_s.get("value") or 0) > (ccr_b.get("value") or 0) if ccr_s.get("value") is not None else None,
            "detail": f"{ccr_s.get('carried', 0)}/{ccr_s.get('total', 0)} thực thể mang qua phiên",
        },
        {
            "key": "task_success_rate",
            "label": "Task Success Rate (TSR)",
            "system": tsr_s.get("value"),
            "baseline": tsr_b.get("value"),
            "unit": "%",
            "lower_is_better": False,
            "target": ">= 70% toàn tập test",
            "passed": (tsr_s.get("value") or 0) >= 70.0 if tsr_s.get("value") is not None else None,
            "detail": f"{tsr_s.get('passed', 0)}/{tsr_s.get('total', 0)} kịch bản · Ca khó: {hard_s.get('value', '—')}% ({hard_s.get('total', 0)} ca)",
        },
        {
            "key": "hallucination_rate",
            "label": "Hallucination Rate (Giá & KM)",
            "system": hr_s_pp.get("value"),
            "baseline": hr_b_pp.get("value"),
            "unit": "%",
            "lower_is_better": True,
            "target": "<= 5% (giá, khuyến mãi & chính sách)",
            "passed": (hr_s_pp.get("value") or 100) <= 5.0 if hr_s_pp.get("value") is not None else None,
            "detail": f"Giá/KM: {hr_s_pp.get('hallucinated', 0)}/{hr_s_pp.get('checked', 0)} · Mọi fact: {hr_s_all.get('value', '—')}%",
        },
        {
            "key": "asr",
            "label": "ASR Benchmark (WER)",
            "system": asr.get("wer") if asr.get("available") else None,
            "baseline": None,
            "unit": "%",
            "lower_is_better": True,
            "target": "Đánh giá trên 100% hội thoại ASR hiện có",
            "passed": None,
            "detail": (
                f"CER {asr.get('cer')}% · Entity Acc {asr.get('entity_accuracy')}% ({asr.get('n_entities')} thực thể, {asr.get('n_dialogues')}/{asr.get('n_dialogues')} file hiện có; 8 file ẩn BTC)"
                if asr.get("available") else (asr.get("reason") or "—")
            ),
        },
    ]

    def _delta(s_val, b_val, suffix="", lower_better=False):
        if s_val is None or b_val is None:
            return "—"
        diff = round(float(s_val) - float(b_val), 2)
        sign = "+" if diff > 0 else ""
        return f"{sign}{diff}{suffix}"

    appendix_a6_table = [
        {"metric": "Task Success Rate (277/277 kịch bản)", "baseline": base_m and f"{tsr_b.get('value')}%", "system": f"{tsr_s.get('value')}%", "delta": _delta(tsr_s.get("value"), tsr_b.get("value"), " điểm %"), "target": ">= 70%", "passed": (tsr_s.get("value") or 0) >= 70.0},
        {"metric": f"TSR Ca khó ({hard_s.get('total', 0)} ca)", "baseline": f"{hard_b.get('value')}%", "system": f"{hard_s.get('value')}%", "delta": _delta(hard_s.get("value"), hard_b.get("value"), " điểm %"), "target": "Tăng mạnh trên ca bẫy", "passed": (hard_s.get("value") or 0) > (hard_b.get("value") or 0)},
        {"metric": "Repeat-Question Rate ★", "baseline": f"{rqr_b.get('value')}%", "system": f"{rqr_s.get('value')}%", "delta": f"{_delta(rqr_s.get('value'), rqr_b.get('value'), ' điểm %')} (giảm {rqr_red}%)", "target": "Giảm >= 40% tương đối", "passed": bool(cmp_m.get("meets_rqr_threshold_40pct"))},
        {"metric": "Context Carryover Rate", "baseline": f"{ccr_b.get('value')}%", "system": f"{ccr_s.get('value')}%", "delta": _delta(ccr_s.get("value"), ccr_b.get("value"), " điểm %"), "target": "Nhớ xuyên phiên & kênh", "passed": (ccr_s.get("value") or 0) > (ccr_b.get("value") or 0)},
        {"metric": "Hallucination Rate (Giá & Khuyến mãi)", "baseline": f"{hr_b_pp.get('value')}%", "system": f"{hr_s_pp.get('value')}%", "delta": _delta(hr_s_pp.get("value"), hr_b_pp.get("value"), " điểm %"), "target": "<= 5%", "passed": (hr_s_pp.get("value") or 100) <= 5.0},
        {"metric": "Hallucination Rate (Toàn bộ fact)", "baseline": f"{hr_b_all.get('value')}%", "system": f"{hr_s_all.get('value')}%", "delta": _delta(hr_s_all.get("value"), hr_b_all.get("value"), " điểm %"), "target": "Càng thấp càng tốt", "passed": (hr_s_all.get("value") or 100) < (hr_b_all.get("value") or 100)},
        {"metric": "Calls-to-Close (cuộc/ca)", "baseline": f"{ctc_b.get('value')}", "system": f"{ctc_s.get('value')}", "delta": _delta(ctc_s.get("value"), ctc_b.get("value")), "target": "Tối ưu số cuộc gọi chốt", "passed": None},
        {"metric": "Avg Turns / Call (lượt/cuộc)", "baseline": f"{turns_b}", "system": f"{turns_s}", "delta": _delta(turns_s, turns_b), "target": "Giảm lặp hội thoại", "passed": None},
        {"metric": "Guardrail Violations (tổng vi phạm)", "baseline": f"{gv_b.get('total', 0)}", "system": f"{gv_s.get('total', 0)}", "delta": _delta(gv_s.get("total"), gv_b.get("total")), "target": "0 vi phạm nghiêm trọng", "passed": gv_s.get("total", 0) == 0},
        {"metric": "Latency Total p50 / p95 (ms)", "baseline": f"{((lat_b.get('total') or {}).get('p50_ms', '—'))} / {((lat_b.get('total') or {}).get('p95_ms', '—'))}", "system": f"{((lat_s.get('total') or {}).get('p50_ms', '—'))} / {((lat_s.get('total') or {}).get('p95_ms', '—'))}", "delta": _delta((lat_s.get("total") or {}).get("p95_ms"), (lat_b.get("total") or {}).get("p95_ms"), " ms (p95)"), "target": "M1: TTFT<=3s, Total<=8s, Brief<=5s", "passed": ((lat_s.get("total") or {}).get("p95_ms") or 99999) <= 8000},
    ]

    reason_counts: Dict[str, int] = {}
    failures_sample = list(tsr_s.get("failures") or [])
    for f in failures_sample:
        for r in f.get("reasons") or ["Khác"]:
            key = r.split(":", 1)[0][:64]
            reason_counts[key] = reason_counts.get(key, 0) + 1
    top_reasons = [{"reason": k, "count": v} for k, v in sorted(reason_counts.items(), key=lambda x: -x[1])]

    return {
        "generated_at": _datetime.now().isoformat(timespec="seconds"),
        "dataset": {
            "report_source": report_wrap.get("rel_path"),
            "n_scenarios": n_scenarios,
            "total_calls_eval": (lat_s.get("call_brief") or {}).get("n"),
            "total_turns_eval": lat_s.get("n_turns"),
            "hard_cases_total": hard_s.get("total", 0),
            "asr_dialogues_evaluated": asr.get("n_dialogues", 0),
            "asr_dialogues_btc_hidden": asr.get("btc_hidden_dialogues", 8),
            "rag_questions_total": rag.get("total_questions", 0),
            "rag_chunks_loaded": rag.get("n_chunks", 0),
        },
        "m1_mandatory": m1_mandatory,
        "appendix_a6_table": appendix_a6_table,
        "m2_and_adjustments": {
            "calls_to_close": {"system": ctc_s, "baseline": ctc_b},
            "avg_turns_per_call": {"system": turns_s, "baseline": turns_b},
            "guardrail_violations": {"system": gv_s, "baseline": gv_b},
            "latency": {"system": lat_s, "baseline": lat_b, "targets_m1_ms": {"ttft": 3000, "total": 8000, "call_brief": 5000}},
            "tool_call_accuracy_live": {
                "total": live_ops["total_tool_calls"],
                "errors": live_ops["tool_errors"],
                "accuracy_pct": live_ops["tool_accuracy_pct"],
            },
            "cost": {
                "session_spent_vnd": live_ops["session_spent_vnd"],
                "session_cap_vnd": live_ops["session_cap_vnd"],
                "live_conversations_cost_vnd": live_ops["live_cost_vnd"],
            },
            "asr": asr,
            "rag": rag,
        },
        "failure_breakdown": {
            "total_failed_calls_shown": len(failures_sample),
            "top_reasons": top_reasons,
            "samples": failures_sample[:12],
        },
        "live_ops": live_ops,
    }
