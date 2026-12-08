"""Giả lập gọi hotline: khách nói → ASR Gipformer (offline) → Agent → TTS VieNeu → khách nghe.

Số gọi đến (caller ID) do người demo nhập, nên API chỉ nhận yêu cầu từ chính máy chạy server
(không qua ngrok/mạng) — tránh người ngoài nhập SĐT bất kỳ để nghe Call Brief của khách khác.
Cuộc gọi đi chung luồng với chat (`run_customer_turn`, kênh hotline): nhân viên thấy ở /ui/staff/ (lọc 📞 Hotline).
"""
import base64
import contextvars
import json
import logging
import os
import re
import queue
import tempfile
import threading
import time
import uuid
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.channels.normalizer import InputChannel
from src.harness.speculation import same_utterance

from .customer_routes import (
    CHANNEL_LABELS,
    CUSTOMER_ASR_MAX_BYTES,
    CustomerChatRequest,
    OUTCOME_LABELS,
    _catalog_maps,
    _enrich_customer_call_brief,
    _product_display,
    run_customer_turn,
)
from .customer_store import normalize_phone
from .routes import _pipeline

logger = logging.getLogger("harness.api.call")
router = APIRouter(prefix="/api/call", tags=["call"])

DEFAULT_GREETING = "Dạ Team4Shop xin nghe, em có thể hỗ trợ gì cho anh chị ạ?"
# Thông báo đầu cuộc gọi (NĐ 13/2023: chủ thể dữ liệu được biết việc xử lý; minh bạch là trợ lý AI). Câu nằm trong tin nhắn chào đã lưu → là bản ghi đã thông báo.
AI_NOTICE = "Em là trợ lý AI của shop, cuộc gọi được ghi lại để hỗ trợ mình tốt hơn ạ."
NOT_HEARD = "Dạ em chưa nghe rõ, anh chị nói lại giúp em được không ạ?"
WEB_HANDOFF_GUIDE = (
    "Anh chị vui lòng đăng nhập vào trang web bán hàng Team4Shop bằng số điện thoại đang gọi "
    "để chat trực tiếp với nhân viên hỗ trợ ạ, toàn bộ nội dung cuộc gọi em đã chuyển sẵn sang đó rồi ạ."
)
WAITING_STAFF = "Dạ em đã chuyển yêu cầu sang nhân viên hỗ trợ. " + WEB_HANDOFF_GUIDE
LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}


def _web_chat_url(phone: str) -> str:
    return f"/ui/customer/?phone={quote(str(phone or ''), safe='')}&handoff=1"


def _with_web_handoff_guide(answer: Optional[str], handoff_active: bool) -> str:
    text = (answer or "").strip()
    if not handoff_active:
        return text
    if not text:
        return WAITING_STAFF
    low = text.lower()
    if "trang web" in low and "điện thoại" in low:
        return text
    return f"{text} {WEB_HANDOFF_GUIDE}"


class CallStart(BaseModel):
    phone: str = Field(..., min_length=9, max_length=15)
    name: Optional[str] = Field(None, max_length=80)


def _require_local(request: Request) -> None:
    if request.headers.get("x-forwarded-for") or (request.client and request.client.host not in LOCAL_HOSTS):
        raise HTTPException(403, "Giả lập cuộc gọi chỉ dùng được trên máy chạy server.")


def _store(request: Request):
    return request.app.state.customer_store


def _caller(store: Any, phone: str, name: Optional[str] = None) -> Dict[str, Any]:
    """Thông tin tối thiểu; tên và hồ sơ được xác định trong từng cuộc gọi."""
    # A shared phone does not establish which web account is calling.
    # Personal fields come from the identity resolved within this call.
    return {"phone": phone, "name": name or "Khách gọi hotline"}


_TTS_CACHE: Dict[str, bytes] = {}
_TTS_CACHE_MAX = 512


def _tts(text: str) -> Optional[bytes]:
    """Cụm hay lặp ("Dạ,", câu đệm, câu xác nhận, lời chào) không tổng hợp lại. Chỉ cache khi tổng hợp được (TTS lỗi / chưa sẵn sàng → lần sau thử lại)."""
    wav = _TTS_CACHE.get(text)
    if wav is None:
        from src.channels import tts
        wav = tts.synthesize_wav(text)
        if wav:
            if len(_TTS_CACHE) >= _TTS_CACHE_MAX:
                _TTS_CACHE.pop(next(iter(_TTS_CACHE)))      # bỏ mục cũ nhất (dict giữ thứ tự chèn)
            _TTS_CACHE[text] = wav
    return wav


def _audio(text: Optional[str]) -> Dict[str, Any]:
    from src.channels.speech_text import speech_text
    t0 = time.perf_counter()
    spoken = speech_text(text)
    wav = _tts(spoken) if spoken else None
    return {
        "speech_text": spoken,
        "audio_b64": base64.b64encode(wav).decode("ascii") if wav else None,
        "audio_mime": "audio/wav" if wav else None,
        "tts_backend": "vieneu" if wav else "browser",
        "tts_ms": round((time.perf_counter() - t0) * 1000),
    }


def _call_conv(store: Any, conversation_id: str) -> Dict[str, Any]:
    conv = store.get_conversation(conversation_id)
    if conv is None or conv.get("channel") != "hotline":
        raise HTTPException(404, "Không tìm thấy cuộc gọi.")
    if conv.get("ended") or (conv.get("handoff_brief") or {}).get("call_ended"):
        raise HTTPException(409, "Cuộc gọi đã kết thúc.")
    return conv


def _greeting(brief: Any):
    """Lời chào theo Call Brief. Có cuộc trước đã chốt → câu mở đầu của CallBriefBuilder. Chưa có episode
    (vd cuộc trước bị ngắt) nhưng đã nhớ tên / sản phẩm → tự nhắc lại, không chào như khách lạ."""
    named = (brief.customer_name or "Quý khách") != "Quý khách"
    if brief.previous_calls_count and (brief.suggested_opening or "").strip():
        return brief.suggested_opening.strip(), True
    if not (named or brief.product_advised):
        return DEFAULT_GREETING, bool(getattr(brief, "crm_known", False))
    hon = brief.honorific or "anh/chị"
    addr = f"{hon} {brief.customer_name}" if named else hon
    text = f"Dạ Team4Shop xin nghe, em chào {addr} ạ."
    if brief.product_advised:
        from src.channels.live_asr import _short_names

        prod = _short_names().get(brief.product_advised, brief.product_advised)
        price = f" giá {brief.price_quoted_vnd:,}đ".replace(",", ".") if brief.price_quoted_vnd else ""
        text += f" Lần trước {hon} có quan tâm {prod}{price}, hôm nay em hỗ trợ tiếp gì cho {hon} ạ?"
    else:
        text += f" Em có thể hỗ trợ gì cho {hon} hôm nay ạ?"
    return text, True


@router.get("/status")
def call_status(request: Request) -> Dict[str, Any]:
    _require_local(request)
    from src.channels import offline_asr, tts

    return {"asr": offline_asr.is_available(), "asr_backend": offline_asr._backend_name(), "tts": tts.is_available()}


@router.get("/brief")
def call_brief(request: Request, phone: str, conversation_id: Optional[str] = None) -> Dict[str, Any]:
    """Xem Call Brief & trí nhớ dài hạn theo SĐT đang nhập / đang gọi (chỉ máy chạy server)."""
    _require_local(request)
    num = normalize_phone(phone)
    if len(num) != 10 or not num.startswith("0"):
        raise HTTPException(422, "Số điện thoại không hợp lệ (cần 10 số, bắt đầu bằng 0).")

    store, p = _store(request), _pipeline(request)
    cdate = _catalog_maps()["reference_date"]

    conv: Optional[Dict[str, Any]] = None
    if conversation_id and conversation_id.strip():
        cand = store.get_conversation(conversation_id.strip())
        if cand is not None and cand.get("contact_id") == num:
            conv = cand
    if conv is None and not conversation_id:
        convs = store.list_conversations(contact_id=num, limit=1)
        if convs:
            conv = store.get_conversation(convs[0]["conversation_id"])

    acc = _caller(store, num, (conv or {}).get("customer_name"))
    live_brief: Dict[str, Any] = {}
    recent_episodes: List[Dict[str, Any]] = []
    cid: Optional[str] = None
    prev_count = 0
    cust_name = "Quý khách"
    prod_advised = None

    with p.lock:
        try:
            sess = request.app.state.sessions.get((conv or {}).get("session_id"))
            call_name = sess.call_name if sess and not sess.ended else None
            identity, brief_obj = p.preview_brief(num, InputChannel.HOTLINE, cdate, call_name=call_name)
            live_brief = brief_obj.to_dict()
            prev_count = int(getattr(brief_obj, "previous_calls_count", 0) or 0)
            cust_name = getattr(brief_obj, "customer_name", None) or "Quý khách"
            prod_advised = getattr(brief_obj, "product_advised", None)
            if not getattr(identity, "is_ambiguous", False) and getattr(identity, "customer_id", None):
                cid = identity.customer_id
        except Exception:
            logger.debug("[call_brief] preview_brief failed", exc_info=True)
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

    if live_brief.get("crm_sessions"):
        for session in live_brief["crm_sessions"]:
            recent_episodes.append({
                "session_id": session.get("session_id"), "call_date": session.get("date"),
                "channel": CHANNEL_LABELS.get(session.get("channel"), session.get("channel")),
                "summary": session.get("summary") or "", "customer_goal": "Lịch sử liên hệ trong CRM",
                "outcome": OUTCOME_LABELS.get(session.get("outcome"), session.get("outcome")), "source": "crm",
            })
        recent_episodes.sort(key=lambda e: (e.get("call_date") or "", e.get("session_id") or ""), reverse=True)
        recent_episodes = recent_episodes[:5]
    saved_brief = (conv or {}).get("last_call_brief") or {}
    if live_brief.get("blocker") == "ambiguous_identity":
        saved_brief = {}
        acc = {"phone": num, "name": "Quý khách", "honorific": "anh/chị"}
    # bản dựng lại từ bộ nhớ là sự thật hiện tại: giá trị rỗng của nó (vd. blocker đã bị thay sau khi chốt đơn) vẫn đè bản lưu cũ
    merged_brief = {**saved_brief, **live_brief}
    enriched = _enrich_customer_call_brief(merged_brief, acc)
    has_history = bool(
        prev_count
        or (cust_name and cust_name != "Quý khách")
        or prod_advised
        or recent_episodes
    )
    return {
        "phone": num,
        "conversation_id": conv["conversation_id"] if conv else None,
        "has_history": has_history,
        "call_brief": enriched,
        "recent_episodes": recent_episodes,
    }


def _explain_errors(fn):
    """Lỗi bất ngờ → 500 kèm tên lỗi (chỉ máy chạy server gọi được API này) để người demo biết ngay nguyên nhân."""
    import functools

    @functools.wraps(fn)
    def wrapper(*a, **k):
        try:
            return fn(*a, **k)
        except HTTPException:
            raise
        except Exception as e:
            logger.exception("[call] %s lỗi", fn.__name__)
            raise HTTPException(500, f"Lỗi máy chủ ({type(e).__name__}: {str(e)[:200]})")
    return wrapper


@router.post("/start")
@_explain_errors
def start_call(body: CallStart, request: Request) -> Dict[str, Any]:
    _require_local(request)
    phone = normalize_phone(body.phone)
    if len(phone) != 10 or not phone.startswith("0"):
        raise HTTPException(422, "Số điện thoại không hợp lệ (cần 10 số, bắt đầu bằng 0).")
    store, p = _store(request), _pipeline(request)
    acc = _caller(store, phone, (body.name or "").strip() or None)
    cdate = _catalog_maps()["reference_date"]

    # Việc 6: khách đã có cuộc trước → câu chào nhắc lại Call Brief (câu mở đầu do CallBriefBuilder soạn sẵn)
    with p.lock:
        _, brief = p.preview_brief(phone, InputChannel.HOTLINE, cdate)
    greeting, has_history = _greeting(brief)
    greeting = f"{greeting} {AI_NOTICE}"

    conv = store.create_conversation(
        contact_id=phone,
        channel="hotline",
        call_date=cdate,
        customer_id=brief.customer_id or acc.get("customer_id"),
        customer_name=acc.get("name"),
        honorific=acc.get("honorific"),
        title="Cuộc gọi hotline",
    )
    store.add_message(conv["conversation_id"], "assistant", greeting, sender_name="Trợ lý AI")
    greeting_audio = _audio(greeting)
    # Warm acknowledgements after the greeting; do not let six cache misses
    # compete with the first audible response for the single TTS engine lock.
    threading.Thread(target=warm_tts, daemon=True).start()
    return {
        "conversation_id": conv["conversation_id"],
        "greeting": greeting,
        "ai_disclosed": True,
        "has_history": has_history,
        "brief": {
            "customer_name": brief.customer_name,
            "previous_calls_count": brief.previous_calls_count,
            "last_call_date": brief.last_call_date,
            "product_advised": brief.product_advised,
            "price_quoted_vnd": brief.price_quoted_vnd,
            "blocker": brief.blocker,
        },
        **greeting_audio,
    }


def _transcribe(conv: Dict[str, Any], file: UploadFile):
    """File ghi âm của một lượt → (chữ thô Gipformer, chữ đã chuẩn hóa đưa vào pipeline, ms)."""
    from src.channels import offline_asr

    data = file.file.read(CUSTOMER_ASR_MAX_BYTES + 1)
    if len(data) > CUSTOMER_ASR_MAX_BYTES:
        raise HTTPException(413, "Đoạn ghi âm quá dài.")
    if not data:
        raise HTTPException(422, "Đoạn ghi âm rỗng.")
    if not offline_asr.is_available():
        # không rơi sang Whisper của OpenAI: gọi API trả phí phải được duyệt riêng
        raise HTTPException(503, "ASR Gipformer chưa sẵn sàng (thiếu model trong model_ASR/).")

    t0 = time.perf_counter()
    suffix = os.path.splitext(file.filename or "")[1].lower() or ".webm"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(data)
        path = tmp.name
    try:
        transcript = (offline_asr.transcribe_audio(path) or "").strip()
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    asr_ms = round((time.perf_counter() - t0) * 1000)
    raw = transcript
    if transcript:
        from src.channels.asr_postprocess import to_lower_vi
        from src.channels.live_asr import clean_live_transcript

        # Pipeline nhận câu ĐÃ chuẩn hóa (ITN, tên catalog, size): LLM gõ nguyên chữ khách nói vào catalog.search,
        # "ai pua y" không ra kết quả. Đo 28/11 (scripts/probe_asr_llm_first.py): câu thô 2/5 đúng SP, chuẩn hóa 5/5.
        transcript = clean_live_transcript(raw, conv["contact_id"], conv.get("call_date")) or to_lower_vi(raw)

    return raw, transcript, round((time.perf_counter() - t0) * 1000)


def _normalization_info(raw: str, transcript: str) -> Dict[str, Any]:
    fields = [name for marker, name in (("[số điện thoại chưa rõ", "phone"), ("[ngày chưa rõ", "date")) if marker in transcript]
    return {"normalization_changed": raw != transcript, "needs_confirmation": fields}


def _reask_unclear_audio(request: Request, conv: Dict[str, Any], transcript: str):
    fields = _normalization_info("", transcript)["needs_confirmation"]
    if not fields or conv.get("handoff_status") == "active":
        return None
    labels = {"phone": "số điện thoại, từng chữ số", "date": "ngày, tháng và năm"}
    answer = "Em chưa nghe rõ " + " và ".join(labels[k] for k in fields) + ". Anh/chị đọc lại giúp em để em xác nhận đúng nhé."
    store = _store(request)
    for role, text in (("user", transcript), ("assistant", answer)):
        saved = store.add_message(conv["conversation_id"], role, text, customer_id=conv.get("customer_id"))
    return {"conversation_id": conv["conversation_id"], "customer_id": conv.get("customer_id"),
            "title": saved.get("title") or conv.get("title"), "created_at": saved.get("created_at"),
            "answer": answer, "handoff_active": False, "handoff_status": "none",
            "tool_calls_count": 0, "audio_reask": fields}


@router.post("/{conversation_id}/turn")
@_explain_errors
def call_turn(conversation_id: str, request: Request, file: UploadFile = File(...)) -> Dict[str, Any]:
    """Một lượt nói của khách (file ghi âm của trình duyệt, vd .webm)."""
    _require_local(request)
    from src.channels import offline_asr

    store = _store(request)
    conv = _call_conv(store, conversation_id)
    raw, transcript, asr_ms = _transcribe(conv, file)
    llm_text = transcript

    if not transcript:
        return {"transcript": "", "answer": NOT_HEARD, "handoff_active": conv.get("handoff_status") == "active",
                "asr_ms": asr_ms, "agent_ms": 0, **_audio(NOT_HEARD)}

    t1 = time.perf_counter()
    acc = _caller(store, conv["contact_id"], conv.get("customer_name"))
    res = _reask_unclear_audio(request, conv, transcript) or run_customer_turn(request, acc, CustomerChatRequest(
        conversation_id=conversation_id, channel="hotline", message=llm_text, is_audio=True))
    agent_ms = round((time.perf_counter() - t1) * 1000)
    handoff = bool(res.get("handoff_active"))
    answer = _with_web_handoff_guide(res.get("answer"), handoff)
    out = {
        "transcript": transcript,
        "transcript_raw": raw,
        **_normalization_info(raw, transcript),
        "answer": answer,
        "handoff_active": handoff,
        "handoff_ticket_id": res.get("handoff_ticket_id"),
        "web_chat_url": _web_chat_url(conv["contact_id"]) if handoff else None,
        "asr_ms": asr_ms,
        "agent_ms": agent_ms,
        **_audio(answer),
    }
    out["total_ms"] = asr_ms + agent_ms + out["tts_ms"]
    return out


FILLER = "Dạ, anh chị chờ em một chút ạ."


FIRST_MAX = int(os.environ.get("CALL_FIRST_CHUNK_MAX", "30"))   # ~16 ms/ký tự TTS CPU: 30 ký tự ≈ 0,5 s (45 ký tự đo 28/11 p95 1,1 s)
EARLY_SPEECH = os.environ.get("CALL_EARLY_SPEECH", "1") != "0"


def split_for_speech(text: str, first_max: int = FIRST_MAX) -> List[str]:
    """Short first phrase, bounded later phrases; never split digits from their unit."""
    sentences = [x.strip() for x in re.split(r"(?<=[.!?…])\s+", (text or "").strip()) if x.strip()]
    parts = []
    later_max = max(40, int(os.environ.get("CALL_NEXT_CHUNK_MAX", "110")))
    for head in sentences:
        while head:
            limit = max(12, first_max) if not parts else later_max
            if len(head) <= limit:
                parts.append(head)
                break
            def safe_cut(i):
                if re.search(r"\b(?:trước|sau|bởi|nếu|vì|để|và|hoặc|nhưng|của|với|cho|là|sẽ|cần|có|không|chưa|ngày|tháng|năm)$", head[:i], re.I):
                    return False
                return not (re.search(r"\d[\d.,/]*$", head[:i]) and
                            re.match(r"\s*(?:đồng|đ\b|vnd\b|m²|m2\b|kg\b|cm\b|%|giờ\b|tháng\b)", head[i:], re.I))
            cuts = [i for i in range(12, min(limit + 1, len(head))) if head[i].isspace() and safe_cut(i)]
            punctuation = [i for i in cuts if head[i - 1] in ",:;"]
            cut = (punctuation[-1] if punctuation else cuts[-1]) if cuts else -1
            if cut < 0:
                cut = next((i for i in range(limit, len(head)) if head[i].isspace() and safe_cut(i)), -1)
            if cut < 0:
                parts.append(head)
                break
            parts.append(head[:cut].strip())
            head = head[cut:].strip()
    return parts


# Cụm đầu chỉ đọc TRƯỚC khi pipeline (guardrail, sửa giá/tồn kho/bảo hành, gate) xong nếu nó không mang dữ kiện nào các lớp đó có thể sửa:
# không số, không giá/tồn kho/khuyến mãi/đơn/đổi trả/bảo hành/chuyển máy, không mã nội bộ hay token PII, không markdown.
_EARLY_RISKY = re.compile(r"[\d<>*#_\[\]]|sku|giá|còn hàng|hết|có sẵn|kho|miễn phí|phí|giảm|khuyến|tặng|ưu đãi|voucher|mã|bảo hành|đổi|trả|"
                          r"hoàn|ship|giao|đơn|đặt|chuyển|nhân viên|người thật|nội bộ|vốn|sàn|cam kết|chắc chắn", re.I)


def early_safe(chunk: str) -> bool:
    from src.harness.guardrail import GuardrailAndFallback
    return bool(chunk) and len(chunk) <= 80 and not _EARLY_RISKY.search(chunk) and not GuardrailAndFallback.HUMAN_CLAIMS.search(chunk)


class _EarlyChunk:
    """TEXT_SINK của cuộc gọi: gom text đang stream, khi cụm đầu đã khép (có chữ phía sau) và an toàn thì đẩy vào hàng đợi đúng 1 lần."""

    def __init__(self, out: "queue.Queue"):
        self.out, self.buf, self.done = out, "", False

    def __call__(self, delta: Optional[str]) -> None:
        if self.done:
            return
        if delta is None:            # vòng stream thử lại: bỏ phần đã nhận
            self.buf = ""
            return
        self.buf += delta
        parts = split_for_speech(self.buf)
        if len(parts) < 2 and not (parts and len(parts[0]) > FIRST_MAX + 20):
            return                   # cụm đầu chưa khép
        self.done = True
        if early_safe(parts[0]):
            self.out.put(("early", parts[0]))


# Câu xác nhận khi LLM chuyển sang gọi tool tra cứu (chỉ tool CHỈ ĐỌC; tạo/sửa đơn, chuyển máy, hẹn gọi thì không nói trước).
# Câu cố định, không số, không khẳng định gì → không cần guardrail; TTS cache sẵn nên phát gần như ngay. Không ghi vào hội thoại/trace.
ACKS = (("policy", "Dạ để em xem quy định bên em cho mình ạ."),
        ("status", "Dạ để em kiểm tra lại đơn của mình ạ."),
        ("quote", "Dạ để em kiểm tra giá cho mình ạ."),
        ("basket", "Dạ để em kiểm tra giá cho mình ạ."),
        ("inventory", "Dạ để em xem kho cho mình ạ."),
        ("catalog", "Dạ để em tìm sản phẩm cho mình ạ."),
        ("shortlist", "Dạ để em tìm mẫu phù hợp cho mình ạ."))
_WRITE_TOOLS = ("create", "update", "transfer", "callback", "cancel")
ACK_ON = os.environ.get("CALL_TOOL_ACK", "1") != "0"


def ack_for(tool_names: List[str]) -> Optional[str]:
    names = [n.lower() for n in tool_names]
    if not names or any(w in n for n in names for w in _WRITE_TOOLS):
        return None
    for key, text in ACKS:
        if any(key in n for n in names):
            return text
    return None


def warm_tts() -> None:
    """Tổng hợp trước câu đệm + câu xác nhận (chạy nền lúc bắt đầu cuộc gọi)."""
    for t in [FILLER, RESTATE] + sorted({a for _, a in ACKS}):
        try:
            _tts(t)
        except Exception:   # noqa: BLE001 — TTS chưa sẵn sàng: lúc cần sẽ tổng hợp/đọc bằng trình duyệt
            return


RESTATE = "Dạ em xin nói lại cho rõ ạ."


def remaining_after(answer: str, spoken: Optional[str]) -> List[str]:
    """Các cụm còn phải đọc. Câu cuối (sau guardrail/lớp code) không còn bắt đầu bằng cụm đã đọc → báo nói lại rồi đọc cả câu,
    để khách không nghe hai ý trái nhau liền nhau mà không có lời giải thích."""
    if spoken and answer.startswith(spoken):
        return split_for_speech(answer[len(spoken):].strip())
    return ([RESTATE] if spoken else []) + split_for_speech(answer)


@router.get("/filler")
def call_filler(request: Request) -> Dict[str, Any]:
    """Câu đệm phát khi LLM chưa trả lời kịp (trình duyệt tải 1 lần lúc bắt đầu gọi)."""
    _require_local(request)
    return {"text": FILLER, **_audio(FILLER)}


def _start_turn(request: Request, store: Any, conv: Dict[str, Any], conversation_id: str, transcript: str, gate: Any = None) -> "queue.Queue":
    """Chạy một lượt ở luồng riêng; sự kiện (early / ack / done / error) vào hàng đợi trả về. gate: lượt chạy trước (src/harness/speculation.py)."""
    acc = _caller(store, conv["contact_id"], conv.get("customer_name"))
    q: "queue.Queue" = queue.Queue()

    def work() -> None:
        from src.harness.speculation import SPEC_GATE
        from src.llm.client import TEXT_SINK, TOOL_NOTICE
        if gate is not None:
            SPEC_GATE.set(gate)
        if _normalization_info("", transcript)["needs_confirmation"]:
            try:
                if gate is not None:
                    gate.wait()  # A discarded speculative transcript cannot write chat messages.
                reask = _reask_unclear_audio(request, conv, transcript)
                if reask:
                    q.put(("done", reask))
                    return
            except BaseException as e:
                q.put(("error", e))
                return
        if EARLY_SPEECH:
            TEXT_SINK.set(_EarlyChunk(q))
        if ACK_ON:
            acked = []

            def notice(names: List[str]) -> None:
                a = ack_for(names)
                if a and not acked:          # một câu xác nhận mỗi lượt
                    acked.append(a)
                    q.put(("ack", a))
            TOOL_NOTICE.set(notice)
        try:
            q.put(("done", run_customer_turn(request, acc, CustomerChatRequest(
                conversation_id=conversation_id, channel="hotline", message=transcript, is_audio=True))))
        except BaseException as e:   # noqa: BLE001 — chuyển lỗi (kể cả hủy lượt chạy trước) về luồng stream
            q.put(("error", e))

    threading.Thread(target=contextvars.copy_context().run, args=(work,), daemon=True).start()
    return q


# Lượt chạy trước theo cuộc gọi (mỗi cuộc tối đa 1). Tắt: CALL_SPECULATE=0.
SPECULATE = os.environ.get("CALL_SPECULATE", "1") != "0"
_DRAFTS: Dict[str, Dict[str, Any]] = {}


def _drop_draft(conversation_id: str) -> None:
    d = _DRAFTS.pop(conversation_id, None)
    if d:
        d["gate"].abort()            # luồng nháp dừng ở vòng stream kế tiếp / ở cổng, RAM + bộ nhớ trả về như trước lượt


@router.post("/{conversation_id}/speculate")
def call_speculate(conversation_id: str, request: Request, file: UploadFile = File(...)) -> Dict[str, Any]:
    """Khách vừa im ~200 ms: ASR + chạy trước lượt (tool ghi và chốt bộ nhớ chờ /turn_stream xác nhận đúng câu)."""
    _require_local(request)
    from src.harness.speculation import SpecGate
    store = _store(request)
    conv = _call_conv(store, conversation_id)
    _drop_draft(conversation_id)
    if not SPECULATE or conv.get("handoff_status") == "active":
        return {"draft_id": None}
    raw, transcript, asr_ms = _transcribe(conv, file)
    if not transcript:
        return {"draft_id": None, "asr_ms": asr_ms}
    gate = SpecGate()
    draft = {"id": uuid.uuid4().hex, "transcript": transcript, "gate": gate, "t0": time.perf_counter()}
    draft["q"] = _start_turn(request, store, conv, conversation_id, transcript, gate)
    _DRAFTS[conversation_id] = draft
    return {"draft_id": draft["id"], "transcript": transcript, "asr_ms": asr_ms}


@router.post("/{conversation_id}/speculate/abort")
def call_speculate_abort(conversation_id: str, request: Request) -> Dict[str, Any]:
    """Khách nói tiếp sau khoảng im ngắn: bỏ lượt chạy trước."""
    _require_local(request)
    _drop_draft(conversation_id)
    return {"ok": True}


@router.post("/{conversation_id}/turn_stream")
def call_turn_stream(conversation_id: str, request: Request, file: UploadFile = File(...), draft_id: Optional[str] = Form(None)):
    """Như /turn nhưng trả từng sự kiện (NDJSON) ngay khi có: asr → agent → audio từng cụm → done.
    Câu trả lời chỉ đọc SAU khi pipeline (kể cả guardrail) trả về — không đọc bản nháp chưa duyệt."""
    t_req = time.perf_counter()       # TTFA (BTC, eval/huong-dan-do-latency.md): từ VAD end-of-speech (= lúc nhận request, trang gửi ngay khi VAD chốt) tới byte audio đầu tiên backend phát
    _require_local(request)
    store = _store(request)
    conv = _call_conv(store, conversation_id)
    raw, transcript, asr_ms = _transcribe(conv, file)   # lỗi đầu vào → HTTP lỗi thường, trước khi mở stream

    def events():
        ttfa: Dict[str, int] = {}

        def line(obj: Dict[str, Any]) -> bytes:
            if obj.get("stage") == "audio" and "ttfa_ms" not in ttfa:      # byte audio đầu tiên: câu xác nhận / cụm đọc sớm / cụm đầu câu trả lời
                ttfa["ttfa_ms"] = round((time.perf_counter() - t_req) * 1000)
                obj["ttfa_ms"] = ttfa["ttfa_ms"]
            if obj.get("stage") == "done":
                obj["ttfa_ms"] = ttfa.get("ttfa_ms")
                if ttfa.get("ttfa_ms") is not None and getattr(request.app.state, "metrics", None) is not None:
                    from monitoring.metrics import TTFA_SECONDS
                    request.app.state.metrics.observe("ttfa_seconds", ttfa["ttfa_ms"] / 1000, TTFA_SECONDS, {"source": "api"})
            if obj.get("stage") == "error" and getattr(request.app.state, "metrics", None) is not None:
                request.app.state.metrics.inc("turn_errors_total", {"source": "api", "channel": "hotline"})
            return (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")

        try:
            yield line({"stage": "asr", "transcript": transcript, "transcript_raw": raw, "asr_ms": asr_ms, **_normalization_info(raw, transcript)})
            t1 = time.perf_counter()
            since = lambda: round((time.perf_counter() - t1) * 1000)
            spoken, idx = None, 0
            if transcript:
                d = _DRAFTS.get(conversation_id)
                use = bool(d and draft_id and d["id"] == draft_id and same_utterance(d["transcript"], transcript))
                if d and not use:
                    _drop_draft(conversation_id)
                if use:                      # bản nháp đã chạy từ lúc khách vừa im: chốt, đọc tiếp hàng đợi của nó
                    _DRAFTS.pop(conversation_id, None)
                    d["gate"].commit()
                    q = d["q"]
                    spec_head_ms = round((time.perf_counter() - d["t0"]) * 1000)
                else:
                    q = _start_turn(request, store, conv, conversation_id, transcript)
                    spec_head_ms = 0
                while True:
                    kind, val = q.get()
                    if kind == "early":      # TTS cụm đầu chạy song song với phần còn lại của pipeline
                        spoken = val
                        yield line({"stage": "audio", "index": idx, "text": val, "early": True, **_audio(val), "at_ms": since()})
                        idx += 1
                    elif kind == "ack":
                        yield line({"stage": "audio", "index": idx, "text": val, "ack": True, **_audio(val), "at_ms": since()})
                        idx += 1
                    elif kind == "error":
                        raise val
                    else:
                        res = val
                        break
                handoff = bool(res.get("handoff_active"))
                answer = _with_web_handoff_guide(res.get("answer"), handoff)
                agent_ms = since()
            else:
                answer, handoff, agent_ms = NOT_HEARD, conv.get("handoff_status") == "active", 0
            ticket_id = res.get("handoff_ticket_id") if transcript else conv.get("handoff_ticket_id")
            rest = remaining_after(answer, spoken)
            yield line({
                "stage": "agent",
                "answer": answer,
                "handoff_active": handoff,
                "handoff_ticket_id": ticket_id,
                "web_chat_url": _web_chat_url(conv["contact_id"]) if handoff else None,
                "agent_ms": agent_ms,
                "speculative": bool(transcript) and spec_head_ms > 0,
                "spec_head_ms": spec_head_ms if transcript else 0,
                "early_text": spoken,
                "early_mismatch": bool(spoken) and not answer.startswith(spoken),
            })
            for i, chunk in enumerate(rest, start=idx):
                yield line({"stage": "audio", "index": i, "text": chunk, **_audio(chunk), "at_ms": since()})
            yield line({"stage": "done"})
        except Exception as e:  # lỗi giữa stream: báo cho trang thay vì cắt ngang
            logger.exception("[call] turn_stream lỗi")
            yield line({"stage": "error", "detail": f"{type(e).__name__}: {str(e)[:200]}"})

    return StreamingResponse(events(), media_type="application/x-ndjson")


@router.post("/{conversation_id}/end")
def end_call(conversation_id: str, request: Request) -> Dict[str, Any]:
    _require_local(request)
    store, p = _store(request), _pipeline(request)
    conv = store.get_conversation(conversation_id)
    if conv is None or conv.get("channel") != "hotline":
        raise HTTPException(404, "Không tìm thấy cuộc gọi.")
    if conv.get("ended") or (conv.get("handoff_brief") or {}).get("call_ended"):
        return {
            "conversation_id": conversation_id,
            "ended": True,
            "handoff_active": conv.get("handoff_status") == "active",
        }
    sess = request.app.state.sessions.get(conv["session_id"]) if conv.get("session_id") else None
    with p.lock:
        if sess and not sess.ended:
            try:
                p.end_call(sess.contact_id, trigger="end")   # chốt bộ nhớ: lần gọi sau có Call Brief của cuộc này
            except Exception:
                logger.warning("[call] chốt cuộc gọi lỗi %s", conversation_id, exc_info=True)
            sess.ended = True
    hb = dict(conv.get("handoff_brief") or {})
    if conv.get("handoff_status") == "active":
        if hb.get("handoff_via_web"):
            hb["call_ended"] = True
            store.update_handoff_brief(conversation_id, hb)
            store.add_message(
                conversation_id,
                "system",
                "Khách đã cúp máy Hotline — phiên hand-off vẫn đang mở để chat trực tiếp trên web.",
                sender_name="Hệ thống",
            )
            return {
                "conversation_id": conversation_id,
                "ended": True,
                "handoff_active": True,
                "web_chat_url": _web_chat_url(conv["contact_id"]),
            }
        store.end_handoff(conversation_id, close_conversation=True)
    else:
        store.mark_ended(conversation_id)
    store.add_message(conversation_id, "system", "Khách đã cúp máy.", sender_name="Hệ thống")
    return {"conversation_id": conversation_id, "ended": True}
