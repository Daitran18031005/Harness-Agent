"""Kênh ngoài: Zalo OA và Facebook Messenger.

Tin đến được đổi về (kênh, contact_id, text) rồi chạy đúng luồng của web chat (`run_customer_turn`):
cùng pipeline, cuộc chat, phiếu chuyển nhân viên, call brief, trace. Câu trả lời của AI và của nhân viên
được gửi lại qua API của kênh.

Chưa cấu hình token của kênh → chế độ giả lập: không gửi ra ngoài, trang `/ui/channels/` đọc tin qua `/sim`.
Biến môi trường:
  ZALO_OA_ACCESS_TOKEN, ZALO_APP_ID, ZALO_OA_SECRET_KEY
  FB_PAGE_ACCESS_TOKEN, FB_APP_SECRET, FB_VERIFY_TOKEN
"""
import hashlib
import hmac
import json
import logging
import os
import re
import urllib.request
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, RedirectResponse

from .customer_routes import CustomerChatRequest, _catalog_maps, run_customer_turn
from .customer_store import normalize_phone

logger = logging.getLogger("harness.api.channels")
router = APIRouter(prefix="/api/channels", tags=["channels"])

# kênh URL -> (giá trị InputChannel, tiền tố contact_id, biến token)
CHANNELS = {
    "zalo": ("zalo", "zalo:", "ZALO_OA_ACCESS_TOKEN"),
    "facebook": ("fanpage", "fb:", "FB_PAGE_ACCESS_TOKEN"),
}


def _token(channel: str) -> str:
    return os.environ.get(CHANNELS[channel][2], "").strip()


def _post_json(url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> None:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        resp.read()


def send_outbound(channel: str, user_id: str, text: str) -> bool:
    """Gửi tin ra kênh. Chế độ giả lập (chưa có token) → không gửi, trả False."""
    token = _token(channel)
    if not token or not text:
        return False
    try:
        if channel == "zalo":
            _post_json(
                "https://openapi.zalo.me/v3.0/oa/message/cs",
                {"recipient": {"user_id": user_id}, "message": {"text": text}},
                {"access_token": token},
            )
        else:
            _post_json(
                "https://graph.facebook.com/v21.0/me/messages?access_token=" + token,
                {"recipient": {"id": user_id}, "messaging_type": "RESPONSE", "message": {"text": text}},
            )
        return True
    except Exception:
        logger.warning("[channels] gửi tin %s tới %s lỗi", channel, user_id, exc_info=True)
        return False


def send_outbound_for_conversation(conv: Dict[str, Any], text: str) -> bool:
    """Dùng cho tin nhân viên trả lời: cuộc chat của Zalo/FB thì gửi ra kênh, web chat thì bỏ qua."""
    ref = conv.get("external_ref") or conv.get("contact_id") or ""
    for channel, (_, prefix, _) in CHANNELS.items():
        if ref.startswith(prefix):
            return send_outbound(channel, ref[len(prefix):], text)
    return False


PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.\-]?\d){9}(?!\d)")
ASK_PHONE = ("Để em tra lịch sử mua hàng và đơn của mình, anh/chị nhắn giúp em số điện thoại "
             "đã dùng khi mua hàng nhé (ví dụ 0912345678).")


def find_phone(text: str) -> Optional[str]:
    """SĐT di động VN trong tin nhắn (0xxxxxxxxx / +84xxxxxxxxx, cho phép dấu cách/chấm/gạch) → dạng 0xxxxxxxxx."""
    m = PHONE_RE.search(text or "")
    if not m:
        return None
    digits = re.sub(r"\D", "", m.group(0))
    digits = "0" + digits[2:] if digits.startswith("84") else digits
    return normalize_phone(digits) if len(digits) == 10 else None


def _open_conversation(store: Any, external_ref: str) -> Optional[Dict[str, Any]]:
    link = store.get_channel_link(external_ref)
    contact = link["phone"] if link else external_ref
    for c in store.list_conversations(contact_id=contact, limit=40):
        if c.get("external_ref") == external_ref and not c["ended"]:
            return c
    return None


def link_phone(request: Request, external_ref: str, phone: str, name: Optional[str], verified: bool) -> None:
    """Gắn khách kênh với SĐT; phiên AI đang mở theo mã kênh được đóng để lượt sau dùng bộ nhớ của SĐT."""
    store = request.app.state.customer_store
    conv = _open_conversation(store, external_ref)
    store.link_channel(external_ref, phone, name, verified)
    p = getattr(request.app.state, "pipeline", None)
    if p:
        with p.lock:
            p.identity_resolver.link_contact_to_phone(external_ref, phone, p.identity_memory)
    if conv:
        store.update_session(conv["conversation_id"], "", ended=False)
        store.add_message(conv["conversation_id"], "system",
                          f"Đã liên kết với SĐT {phone}" + ("" if verified else " (khách tự khai, chưa xác minh)") + ".",
                          sender_name="Hệ thống")


def handle_inbound(request: Request, channel: str, user_id: str, text: str, name: Optional[str] = None) -> Dict[str, Any]:
    ch_value, prefix, _ = CHANNELS[channel]
    external_ref = prefix + user_id
    store = request.app.state.customer_store
    link = store.get_channel_link(external_ref)
    typed = find_phone(text) if link is None else None
    if typed:
        # shortcut: SĐT khách tự gõ chưa xác minh (ai cũng gõ được SĐT người khác); chạy thật cần OTP hoặc SĐT do Zalo xác nhận
        link_phone(request, external_ref, typed, name, verified=False)
        link = store.get_channel_link(external_ref)
    phone = link["phone"] if link else None
    account = store.get_public_account_by_phone(phone) if phone else None
    display = name or (link or {}).get("display_name") or ("Khách Zalo" if channel == "zalo" else "Khách Facebook")
    acc = dict(account or {})
    acc.pop("account_id", None)  # tài khoản web không bị sửa từ kênh ngoài
    acc.update({"phone": phone or external_ref, "name": acc.get("name") or display})

    conv = _open_conversation(store, external_ref)
    first_contact = conv is None and not any(
        c.get("external_ref") == external_ref for c in store.list_conversations(contact_id=phone or external_ref, limit=40))
    if conv is None:
        conv = store.create_conversation(
            contact_id=phone or external_ref,
            channel=ch_value,
            call_date=_catalog_maps()["reference_date"],
            customer_id=acc.get("customer_id"),
            customer_name=acc.get("name"),
            honorific=acc.get("honorific"),
            external_ref=external_ref,
        )
    res = run_customer_turn(request, acc, CustomerChatRequest(conversation_id=conv["conversation_id"], channel=ch_value, message=text))
    if res.get("answer"):
        send_outbound(channel, user_id, res["answer"])
    if first_contact and phone is None and res.get("answer"):
        store.add_message(conv["conversation_id"], "assistant", ASK_PHONE, sender_name="Trợ lý AI")
        send_outbound(channel, user_id, ASK_PHONE)
    return res


def _handle_inbound_safe(request: Request, channel: str, user_id: str, text: str, name: Optional[str]) -> None:
    try:
        handle_inbound(request, channel, user_id, text, name)
    except Exception:
        logger.exception("[channels] xử lý tin %s từ %s lỗi", channel, user_id)


def _require_signature_config(channel: str, *names: str) -> None:
    # Đã có token thật thì bắt buộc kiểm chữ ký, tránh ai cũng bơm tin giả vào webhook
    if _token(channel) and not all(os.environ.get(n, "").strip() for n in names):
        raise HTTPException(503, f"Thiếu cấu hình {', '.join(names)} để kiểm chữ ký webhook {channel}.")


# ------------------------------------------------------------------ Facebook Messenger
@router.get("/facebook/webhook", response_class=PlainTextResponse)
def facebook_verify(
    mode: str = Query("", alias="hub.mode"),
    verify_token: str = Query("", alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
) -> str:
    expected = os.environ.get("FB_VERIFY_TOKEN", "").strip()
    if mode == "subscribe" and expected and hmac.compare_digest(verify_token, expected):
        return challenge
    raise HTTPException(403, "Sai verify token")


@router.post("/facebook/webhook")
async def facebook_webhook(request: Request, background: BackgroundTasks) -> Dict[str, Any]:
    raw = await request.body()
    _require_signature_config("facebook", "FB_APP_SECRET")
    secret = os.environ.get("FB_APP_SECRET", "").strip()
    if _token("facebook") and secret:
        sig = request.headers.get("X-Hub-Signature-256", "")
        good = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good):
            raise HTTPException(403, "Sai chữ ký")
    data = json.loads(raw or b"{}")
    queued = 0
    for entry in data.get("entry") or []:
        for ev in entry.get("messaging") or []:
            text = ((ev.get("message") or {}).get("text") or "").strip()
            uid = str((ev.get("sender") or {}).get("id") or "")
            if text and uid and not (ev.get("message") or {}).get("is_echo"):
                background.add_task(_handle_inbound_safe, request, "facebook", uid, text, ev.get("sender_name"))
                queued += 1
    return {"ok": True, "queued": queued}


# ------------------------------------------------------------------ Zalo OA
@router.post("/zalo/webhook")
async def zalo_webhook(request: Request, background: BackgroundTasks) -> Dict[str, Any]:
    raw = await request.body()
    _require_signature_config("zalo", "ZALO_APP_ID", "ZALO_OA_SECRET_KEY")
    data = json.loads(raw or b"{}")
    if _token("zalo"):
        # shortcut: công thức chữ ký theo tài liệu Zalo OA (sha256(app_id + body + timestamp + oa_secret)), kiểm lại khi nối OA thật
        base = os.environ["ZALO_APP_ID"].strip() + raw.decode("utf-8") + str(data.get("timestamp", "")) + os.environ["ZALO_OA_SECRET_KEY"].strip()
        good = "mac=" + hashlib.sha256(base.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(request.headers.get("X-ZEvent-Signature", ""), good):
            raise HTTPException(403, "Sai chữ ký")
    if data.get("event_name") == "user_submit_info":
        # khách bấm chia sẻ thông tin trong Zalo → SĐT do Zalo cung cấp, coi là đã xác minh
        uid = str((data.get("sender") or {}).get("id") or "")
        phone = find_phone(str((data.get("info") or {}).get("phone") or ""))
        if uid and phone:
            link_phone(request, "zalo:" + uid, phone, (data.get("info") or {}).get("name"), verified=True)
        return {"ok": True, "queued": 0, "linked": bool(uid and phone)}
    if data.get("event_name") != "user_send_text":
        return {"ok": True, "queued": 0}
    text = ((data.get("message") or {}).get("text") or "").strip()
    uid = str((data.get("sender") or {}).get("id") or "")
    if not (text and uid):
        return {"ok": True, "queued": 0}
    background.add_task(_handle_inbound_safe, request, "zalo", uid, text, data.get("sender_name"))
    return {"ok": True, "queued": 1}


# ------------------------------------------------------------------ Xác thực tên miền webhook của Zalo
# Zalo đưa file zalo_verifier<mã>.html, bắt đặt ở gốc tên miền: chép file vào config/zalo/ là xong.
ZALO_VERIFY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "zalo")
domain_router = APIRouter(tags=["channels"])


@domain_router.get("/{name}", include_in_schema=False)
def zalo_domain_verifier(name: str):
    from fastapi.responses import FileResponse

    if not re.fullmatch(r"zalo_verifier[A-Za-z0-9_-]{1,80}\.html", name):  # chỉ đúng dạng file của Zalo, không lộ file khác
        raise HTTPException(404, "Not Found")
    path = os.path.join(ZALO_VERIFY_DIR, name)
    if not os.path.isfile(path):
        raise HTTPException(404, "Chưa có file xác thực Zalo trong config/zalo/")
    return FileResponse(path, media_type="text/html")


# ------------------------------------------------------------------ Link mở kênh cho khách
LIVE_URL_ENV = {"zalo": "ZALO_OA_URL", "facebook": "FB_MESSENGER_URL"}


def channel_link(channel: str) -> Dict[str, Any]:
    """Kênh đã có token + URL thật (vd https://m.me/<trang>) → link thật; chưa thì trang giả lập."""
    url = os.environ.get(LIVE_URL_ENV[channel], "").strip()
    if _token(channel) and url.startswith("https://"):
        return {"live": True, "url": url}
    return {"live": False, "url": f"/ui/channels/{channel}/", "reset_id": os.environ.get("DEMO_RESET_ID", "")}


@router.get("/{channel}/link")
def get_channel_link(channel: str) -> Dict[str, Any]:
    if channel not in CHANNELS:
        raise HTTPException(404, "Kênh không hỗ trợ")
    return channel_link(channel)


@router.get("/{channel}/open")
def open_channel(channel: str) -> RedirectResponse:
    if channel not in CHANNELS:
        raise HTTPException(404, "Kênh không hỗ trợ")
    return RedirectResponse(channel_link(channel)["url"])


# ------------------------------------------------------------------ Giả lập (chỉ khi chưa có token)
@router.get("/{channel}/sim/{user_id}/messages")
def simulator_messages(channel: str, user_id: str, request: Request) -> Dict[str, Any]:
    if channel not in CHANNELS:
        raise HTTPException(404, "Kênh không hỗ trợ")
    if _token(channel):
        raise HTTPException(404, "Kênh đang chạy thật, không có chế độ giả lập")
    store = request.app.state.customer_store
    external_ref = CHANNELS[channel][1] + user_id
    link = store.get_channel_link(external_ref)
    convs = [c for c in store.list_conversations(contact_id=link["phone"] if link else external_ref, limit=40)
             if c.get("external_ref") == external_ref]
    out = {"conversation_id": None, "handoff_status": "none", "messages": [],
           "linked_phone": link["phone"] if link else None, "verified": bool(link and link["verified"])}
    if convs:
        conv = store.get_conversation(convs[0]["conversation_id"]) or {}
        out.update(conversation_id=conv.get("conversation_id"), handoff_status=conv.get("handoff_status") or "none",
                   messages=conv.get("messages") or [])
    return out
