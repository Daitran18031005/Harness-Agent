"""REST API cho trang Incident History (`/api/incidents/...`):
- Danh sách toàn bộ cuộc hội thoại kèm cờ sự cố (guardrail, tool lỗi, vượt ngưỡng TTFT/Total/Call Brief, Knowledge Gap, Hand-off).
- Chi tiết từng cuộc hội thoại: Trace Tool, Call Brief đầy đủ, Grafana/Prometheus telemetry theo chuẩn `monitoring/grafana/dashboards/harness.json`,
  Knowledge Gap Loop tự động quét sau mỗi lượt và sau khi kết thúc cuộc trò chuyện, cùng transcript tin nhắn.
- Tổng quan Grafana toàn hệ thống & quản lý duyệt/từ chối/áp dụng Knowledge Gap (`scripts/knowledge_gap.py::apply`).
"""
import json
import logging
import math
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from monitoring.metrics import observe_turn

from .customer_routes import DEFAULT_REF_DATE, _catalog_maps, _enrich_customer_call_brief
from .customer_store import CODE_DIR, CustomerPortalStore
from .routes import _pipeline

logger = logging.getLogger("harness.api.incidents")
router = APIRouter(prefix="/api/incidents", tags=["incidents"])

_SECRET_KEYS = frozenset({"password_hash", "bank_account_raw", "bank_account"})


def _strip_secrets(obj: Any) -> Any:
    """Loại bỏ khóa nhạy cảm tuyệt đối (mật khẩu hash, STK ngân hàng) nhưng giữ SĐT & Call Brief cho nhân viên."""
    if isinstance(obj, dict):
        return {k: _strip_secrets(v) for k, v in obj.items() if str(k).lower() not in _SECRET_KEYS}
    if isinstance(obj, (list, tuple)):
        return [_strip_secrets(v) for v in obj]
    return obj

THRESHOLDS = {
    "ttft_p95_s": 3.0,
    "total_p95_s": 8.0,
    "call_brief_p95_s": 5.0,
    "guardrail_violations": 0,
}

GAP_FILE_DEFAULT = os.path.join(CODE_DIR, "data", "knowledge_gaps.json")
GAP_KB_DIR_DEFAULT = os.path.join(CODE_DIR, "data", "kb_supplement")
GAP_TEST_DIR_DEFAULT = os.path.join(CODE_DIR, "BTC-Data-Vong1-TEAMS", "test_set", "knowledge_gap")


class KnowledgeGapPatchRequest(BaseModel):
    status: Optional[str] = Field(None, pattern="^(pending|approved|rejected)$")
    answer: Optional[str] = Field(None, max_length=2000)
    must_say: Optional[List[str]] = None


# ------------------------------------------------------------------ Helpers: Store, Auth, Paths
def _store(request: Request) -> CustomerPortalStore:
    return request.app.state.customer_store


def _require_staff(request: Request) -> Dict[str, Any]:
    from .staff_routes import _require_staff as staff_guard

    return staff_guard(request)


def _kg_paths(request: Request) -> Dict[str, str]:
    cfg = getattr(request.app.state, "kg_paths", None)
    if isinstance(cfg, dict):
        return {
            "gaps_file": cfg.get("gaps_file") or GAP_FILE_DEFAULT,
            "kb_dir": cfg.get("kb_dir") or GAP_KB_DIR_DEFAULT,
            "test_dir": cfg.get("test_dir") or GAP_TEST_DIR_DEFAULT,
        }
    return {
        "gaps_file": GAP_FILE_DEFAULT,
        "kb_dir": GAP_KB_DIR_DEFAULT,
        "test_dir": GAP_TEST_DIR_DEFAULT,
    }


def _load_file_gaps(gaps_file: str) -> List[Dict[str, Any]]:
    if not gaps_file or not os.path.isfile(gaps_file):
        return []
    try:
        with open(gaps_file, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, list) else []
    except Exception:
        logger.warning("[incidents] không đọc được %s", gaps_file, exc_info=True)
        return []


def _save_file_gaps(gaps_file: str, rows: List[Dict[str, Any]]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(gaps_file)), exist_ok=True)
    with open(gaps_file, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, ensure_ascii=False, indent=1)


def _read_supplement_markdown(kb_dir: str) -> str:
    path = os.path.join(kb_dir, "bo-sung-tri-thuc.md")
    if not os.path.isfile(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except Exception:
        return ""


# ------------------------------------------------------------------ Knowledge Gap Detection Loop
def detect_gaps_from_tool_logs(
    tool_logs: List[Dict[str, Any]],
    customer_text_by_turn: Optional[Dict[int, str]] = None,
) -> List[Dict[str, Any]]:
    """Áp dụng đúng quy tắc `scripts/knowledge_gap.py`:
    lượt có `search_policy` trả về rỗng hoặc chỉ `["[PB-05]"]` là một lỗ hổng tri thức."""
    text_map = customer_text_by_turn or {}
    grouped: Dict[str, Dict[str, Any]] = {}
    for log in tool_logs or []:
        tname = str(log.get("tool_name") or log.get("tool") or log.get("name") or "").strip()
        if tname != "search_policy":
            continue
        res = log.get("result") if isinstance(log.get("result"), dict) else {}
        chunks = res.get("chunks") if isinstance(res.get("chunks"), list) else []
        ids = [str(c.get("chunk_id") or "") for c in chunks if isinstance(c, dict)]
        if ids and ids != ["[PB-05]"]:
            continue
        args = log.get("args") if isinstance(log.get("args"), dict) else {}
        query = str(args.get("query") or "").strip()
        if not query:
            continue
        norm = query.lower()
        turn_num = log.get("turn_num")
        cust_txt = text_map.get(turn_num) if isinstance(turn_num, int) else None
        if norm in grouped:
            grouped[norm]["count"] += 1
            if cust_txt and not grouped[norm]["customer_text"]:
                grouped[norm]["customer_text"] = cust_txt
        else:
            grouped[norm] = {
                "query": query,
                "customer_text": cust_txt or "",
                "turn_num": turn_num,
                "count": 1,
            }
    return list(grouped.values())


def scan_and_record_conversation_gaps(store: CustomerPortalStore, conversation_id: str) -> List[Dict[str, Any]]:
    """Quét lại tool logs của một cuộc trò chuyện và đồng bộ Knowledge Gap Loop vào SQLite (idempotent)."""
    conv = store.get_conversation(conversation_id)
    if conv is None:
        return []
    tool_logs = store.list_tool_logs(conversation_id=conversation_id, limit=500)
    traces = store.list_turn_traces(conversation_id=conversation_id, limit=500)

    customer_text_by_turn: Dict[int, str] = {}
    for tr in traces:
        tnum = tr.get("turn_num")
        ctxt = tr.get("customer_text")
        if isinstance(tnum, int) and ctxt:
            customer_text_by_turn[tnum] = ctxt
    user_msgs = [m for m in (conv.get("messages") or []) if m.get("role") == "user"]
    for idx, msg in enumerate(user_msgs, start=1):
        customer_text_by_turn.setdefault(idx, str(msg.get("content") or ""))

    found = detect_gaps_from_tool_logs(tool_logs, customer_text_by_turn)
    if found:
        return store.upsert_conversation_gaps(conversation_id, found, source="conversation", rescan=True)
    store.mark_gap_scanned(conversation_id)
    return store.list_conversation_gaps(conversation_id=conversation_id)


# ------------------------------------------------------------------ Grafana / Telemetry Aggregator
def _p95(values: List[float]) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
    return round(ordered[idx], 3)


def _compute_grafana_metrics(
    turn_traces: List[Dict[str, Any]],
    tool_logs: List[Dict[str, Any]],
    tracker: Any = None,
    registry: Any = None,
) -> Dict[str, Any]:
    ttft_s = [float(t["ttft_ms"]) / 1000.0 for t in turn_traces if t.get("ttft_ms") is not None]
    total_s = [float(t["total_ms"]) / 1000.0 for t in turn_traces if t.get("total_ms") is not None]
    cb_s = [float(t["call_brief_ms"]) / 1000.0 for t in turn_traces if t.get("call_brief_ms") is not None]
    final_s = [float(t["final_round_ttft_ms"]) / 1000.0 for t in turn_traces if t.get("final_round_ttft_ms") is not None]
    tool_s = [float(t["tool_ms"]) / 1000.0 for t in turn_traces if t.get("tool_ms") is not None]
    llm_calls_vals = [int(t["llm_calls"]) for t in turn_traces if t.get("llm_calls") is not None]
    rounds_before_vals = [
        int(t["rounds_before_first_token"])
        for t in turn_traces
        if t.get("rounds_before_first_token") is not None
    ]

    ttft_avg = round(sum(ttft_s) / len(ttft_s), 3) if ttft_s else None
    final_avg = round(sum(final_s) / len(final_s), 3) if final_s else None
    tool_avg = round(sum(tool_s) / len(tool_s), 3) if tool_s else None
    pre_avg = round(max(0.0, ttft_avg - (final_avg or 0.0) - (tool_avg or 0.0)), 3) if ttft_avg is not None else None

    total_cost_vnd = round(sum(float(t.get("vnd_cost") or 0) for t in turn_traces), 2)
    prompt_tokens = sum(int(t.get("prompt_tokens") or 0) for t in turn_traces)
    completion_tokens = sum(int(t.get("completion_tokens") or 0) for t in turn_traces)
    cached_tokens = sum(int(t.get("cached_tokens") or 0) for t in turn_traces)
    cache_ratio = round(cached_tokens / prompt_tokens, 4) if prompt_tokens > 0 else 0.0

    guardrail_by_type: Dict[str, int] = {}
    guardrail_violations = 0
    order_gate_by_action: Dict[str, int] = {}
    turns_with_tools = 0

    for t in turn_traces:
        viol = t.get("guardrail_violation")
        is_viol = bool(viol) or (t.get("guardrail_approved") is False)
        key = str(viol or ("violation" if is_viol else "approved"))
        guardrail_by_type[key] = guardrail_by_type.get(key, 0) + 1
        if is_viol:
            guardrail_violations += 1
        if int(t.get("tool_count") or 0) > 0:
            turns_with_tools += 1
        for ev in t.get("order_gate") or []:
            if not isinstance(ev, dict):
                continue
            act = str(ev.get("action") or ev.get("type") or "unknown")
            order_gate_by_action[act] = order_gate_by_action.get(act, 0) + 1

    tool_groups: Dict[str, Dict[str, Any]] = {}
    for log in tool_logs or []:
        name = str(log.get("tool_name") or log.get("tool") or "unknown")
        g = tool_groups.setdefault(name, {"tool": name, "ok": 0, "error": 0, "total": 0, "_dur_sum": 0.0, "_dur_n": 0})
        g["total"] += 1
        if log.get("has_error"):
            g["error"] += 1
        else:
            g["ok"] += 1
        dur = log.get("duration_ms")
        if isinstance(dur, (int, float)):
            g["_dur_sum"] += float(dur)
            g["_dur_n"] += 1

    tool_by_name = []
    for g in sorted(tool_groups.values(), key=lambda x: (-x["total"], x["tool"])):
        avg_ms = round(g["_dur_sum"] / g["_dur_n"], 1) if g["_dur_n"] > 0 else None
        tool_by_name.append({
            "tool": g["tool"],
            "ok": g["ok"],
            "error": g["error"],
            "total": g["total"],
            "avg_ms": avg_ms,
        })

    tool_errors = sum(x["error"] for x in tool_by_name) if tool_logs else sum(int(t.get("tool_error_count") or 0) for t in turn_traces)

    turns_series = []
    for idx, t in enumerate(turn_traces, start=1):
        turns_series.append({
            "seq": idx,
            "conversation_id": t.get("conversation_id"),
            "conversation_title": t.get("conversation_title"),
            "turn_num": t.get("turn_num") or idx,
            "call_name": t.get("call_name"),
            "ttft_s": round(t["ttft_ms"] / 1000.0, 3) if t.get("ttft_ms") is not None else None,
            "total_s": round(t["total_ms"] / 1000.0, 3) if t.get("total_ms") is not None else None,
            "call_brief_s": round(t["call_brief_ms"] / 1000.0, 3) if t.get("call_brief_ms") is not None else None,
            "tool_s": round(t["tool_ms"] / 1000.0, 3) if t.get("tool_ms") is not None else None,
            "final_round_ttft_s": round(t["final_round_ttft_ms"] / 1000.0, 3) if t.get("final_round_ttft_ms") is not None else None,
            "llm_calls": t.get("llm_calls"),
            "vnd_cost": round(float(t.get("vnd_cost") or 0), 2),
            "prompt_tokens": int(t.get("prompt_tokens") or 0),
            "cached_tokens": int(t.get("cached_tokens") or 0),
            "guardrail_approved": bool(t.get("guardrail_approved", True)),
            "guardrail_violation": t.get("guardrail_violation"),
            "tool_count": int(t.get("tool_count") or 0),
            "tool_error_count": int(t.get("tool_error_count") or 0),
            "created_at": t.get("created_at"),
        })

    server_spent = round(float(tracker.spent_vnd()), 2) if tracker is not None else None
    server_cap = getattr(tracker, "hard_cap_vnd", None) if tracker is not None else None

    prometheus_preview: List[str] = []
    if registry is not None:
        try:
            rendered = registry.render().splitlines()
            prometheus_preview = [ln for ln in rendered if ln and not ln.startswith("#")][:40]
        except Exception:
            prometheus_preview = []

    return {
        "turns_total": len(turn_traces),
        "ttft_p95_s": _p95(ttft_s),
        "total_p95_s": _p95(total_s),
        "call_brief_p95_s": _p95(cb_s),
        "ttft_avg_s": ttft_avg,
        "final_round_ttft_avg_s": final_avg,
        "tool_avg_s": tool_avg,
        "pre_and_other_avg_s": pre_avg,
        "llm_calls_avg": round(sum(llm_calls_vals) / len(llm_calls_vals), 2) if llm_calls_vals else None,
        "rounds_before_first_token_avg": round(sum(rounds_before_vals) / len(rounds_before_vals), 2) if rounds_before_vals else None,
        "total_cost_vnd": total_cost_vnd,
        "cost_per_turn_vnd": round(total_cost_vnd / len(turn_traces), 2) if turn_traces else 0.0,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cached_tokens": cached_tokens,
        "cache_hit_ratio": cache_ratio,
        "guardrail_violations": guardrail_violations,
        "guardrail_by_type": guardrail_by_type,
        "tool_errors": tool_errors,
        "turns_with_tools": turns_with_tools,
        "tool_by_name": tool_by_name,
        "order_gate_by_action": order_gate_by_action,
        "turns": turns_series,
        "thresholds": dict(THRESHOLDS),
        "server_spent_vnd": server_spent,
        "server_cap_vnd": server_cap,
        "prometheus_preview": prometheus_preview,
    }


def _enrich_incident_row(row: Dict[str, Any], store: CustomerPortalStore) -> Dict[str, Any]:
    from .staff_routes import _display_name

    cphone = row.get("contact_id") or ""
    acc = store.get_public_account_by_phone(cphone) if cphone else None
    cname = row.get("customer_name") or (acc.get("name") if acc else None) or cphone or "Khách hàng"
    honor = row.get("honorific") or (acc.get("honorific") if acc else None) or ""
    max_ttft = row.get("max_ttft_ms")
    max_total = row.get("max_total_ms")
    max_cb = row.get("max_call_brief_ms")

    flags = {
        "guardrail_violation": int(row.get("guardrail_violations") or 0) > 0,
        "tool_error": int(row.get("tool_error_count") or 0) > 0,
        "latency_breach": bool(
            (isinstance(max_ttft, (int, float)) and max_ttft > THRESHOLDS["ttft_p95_s"] * 1000)
            or (isinstance(max_total, (int, float)) and max_total > THRESHOLDS["total_p95_s"] * 1000)
            or (isinstance(max_cb, (int, float)) and max_cb > THRESHOLDS["call_brief_p95_s"] * 1000)
        ),
        "knowledge_gap": int(row.get("knowledge_gap_count") or 0) > 0,
        "handoff": (row.get("handoff_status") or "none") in ("active", "ended"),
    }
    if flags["guardrail_violation"] or flags["tool_error"]:
        severity = "critical"
    elif flags["latency_breach"] or int(row.get("pending_gap_count") or 0) > 0 or (row.get("handoff_status") == "active"):
        severity = "warning"
    else:
        severity = "normal"

    return _strip_secrets({
        **row,
        "display_name": _display_name(honor, cname),
        "incident_flags": flags,
        "has_incident": any((flags["guardrail_violation"], flags["tool_error"], flags["latency_breach"], flags["knowledge_gap"])),
        "severity": severity,
    })


# ------------------------------------------------------------------ Routes: Conversations, Details, Grafana
@router.get("/conversations")
def list_incident_conversations(
    request: Request,
    filter: str = Query("all", pattern="^(all|incidents|handoff|gaps|ended)$"),
    q: str = Query(""),
    limit: int = Query(100, ge=1, le=300),
) -> Dict[str, Any]:
    _require_staff(request)
    store = _store(request)
    raw = store.list_all_conversations_for_incidents(limit=limit)
    enriched = [_enrich_incident_row(r, store) for r in raw]

    counts = {
        "all": len(enriched),
        "incidents": sum(1 for c in enriched if c["has_incident"]),
        "handoff": sum(1 for c in enriched if c["incident_flags"]["handoff"]),
        "gaps": sum(1 for c in enriched if c["incident_flags"]["knowledge_gap"]),
        "ended": sum(1 for c in enriched if c["ended"] or c.get("handoff_status") == "ended"),
    }

    needle = q.strip().lower()
    out: List[Dict[str, Any]] = []
    for c in enriched:
        if filter == "incidents" and not c["has_incident"]:
            continue
        if filter == "handoff" and not c["incident_flags"]["handoff"]:
            continue
        if filter == "gaps" and not c["incident_flags"]["knowledge_gap"]:
            continue
        if filter == "ended" and not (c["ended"] or c.get("handoff_status") == "ended"):
            continue
        if needle:
            hay = " ".join(
                str(x or "")
                for x in (
                    c.get("display_name"),
                    c.get("contact_id"),
                    c.get("handoff_ticket_id"),
                    c.get("title"),
                    c.get("product_name"),
                    c.get("last_message_content"),
                )
            ).lower()
            if needle not in hay:
                continue
        out.append(c)

    return {
        "conversations": out,
        "counts": counts,
        "reference_date": _catalog_maps()["reference_date"],
    }


@router.get("/conversations/{conversation_id}")
def get_incident_conversation_detail(conversation_id: str, request: Request) -> Dict[str, Any]:
    _require_staff(request)
    store = _store(request)
    conv = store.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(404, "Không tìm thấy cuộc hội thoại.")

    from .staff_routes import _build_staff_brief_context, _display_name

    # Với phiên không hand-off, nạp last_call_brief làm fallback nếu chưa có handoff_brief
    conv_for_brief = dict(conv)
    if not conv_for_brief.get("handoff_brief") and conv_for_brief.get("last_call_brief"):
        conv_for_brief["handoff_brief"] = conv_for_brief["last_call_brief"]

    ctx = _build_staff_brief_context(request, conv_for_brief)
    if (conv.get("handoff_status") or "none") == "none" and not conv.get("handoff_reason"):
        ctx["call_brief"]["escalation_reason"] = ""
    if conv.get("last_call_brief"):
        for k, v in conv["last_call_brief"].items():
            if v not in (None, "", [], {}) and not ctx["call_brief"].get(k):
                ctx["call_brief"][k] = v

    messages = conv.pop("messages", [])
    conv.pop("handoff_brief", None)
    conv.pop("last_suggestion", None)
    conv.pop("last_call_brief", None)
    conv["display_name"] = _display_name(conv.get("honorific"), conv.get("customer_name") or conv.get("contact_id"))

    tool_logs = store.list_tool_logs(conversation_id=conversation_id, limit=500)
    turn_traces = store.list_turn_traces(conversation_id=conversation_id, limit=500)
    ok_calls = sum(1 for x in tool_logs if not x.get("has_error"))
    error_calls = len(tool_logs) - ok_calls
    total_ms = round(sum(float(x.get("duration_ms") or 0) for x in tool_logs), 1)

    tracker = getattr(getattr(_pipeline(request), "llm_client", None), "cost_tracker", None)
    grafana = _compute_grafana_metrics(turn_traces, tool_logs, tracker=tracker, registry=None)

    gaps = store.list_conversation_gaps(conversation_id=conversation_id, limit=100)
    pending_cnt = sum(1 for g in gaps if g.get("status") == "pending")
    approved_cnt = sum(1 for g in gaps if g.get("status") == "approved")
    rejected_cnt = sum(1 for g in gaps if g.get("status") == "rejected")

    return {
        "conversation": _strip_secrets(conv),
        "messages": [_strip_secrets(m) for m in messages],
        "call_brief": _strip_secrets(ctx["call_brief"]),
        "recent_episodes": [_strip_secrets(e) for e in ctx["recent_episodes"]],
        "orders_summary": _strip_secrets(ctx["orders_summary"]),
        "tool_logs": [_strip_secrets(t) for t in tool_logs],
        "tool_summary": {
            "total_calls": len(tool_logs),
            "ok_calls": ok_calls,
            "error_calls": error_calls,
            "total_duration_ms": total_ms,
        },
        "grafana": grafana,
        "knowledge_gaps": {
            "items": [_strip_secrets(g) for g in gaps],
            "scanned_at": conv.get("last_gap_scan_at"),
            "total": len(gaps),
            "pending": pending_cnt,
            "approved": approved_cnt,
            "rejected": rejected_cnt,
        },
    }


@router.post("/conversations/{conversation_id}/scan-gaps")
def scan_incident_conversation_gaps(conversation_id: str, request: Request) -> Dict[str, Any]:
    _require_staff(request)
    store = _store(request)
    conv = store.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(404, "Không tìm thấy cuộc hội thoại.")
    items = scan_and_record_conversation_gaps(store, conversation_id)
    updated_conv = store.get_conversation(conversation_id) or conv
    return {
        "conversation_id": conversation_id,
        "scanned_at": updated_conv.get("last_gap_scan_at"),
        "items": [_strip_secrets(g) for g in items],
        "total": len(items),
        "pending": sum(1 for g in items if g.get("status") == "pending"),
    }


@router.get("/grafana")
def get_global_grafana_metrics(request: Request, limit: int = Query(100, ge=10, le=500)) -> Dict[str, Any]:
    _require_staff(request)
    store = _store(request)
    traces = store.list_turn_traces(conversation_id=None, limit=limit)
    tool_logs = store.list_all_tool_logs(limit=1000)
    tracker = getattr(getattr(_pipeline(request), "llm_client", None), "cost_tracker", None)
    registry = getattr(request.app.state, "metrics", None)
    metrics_data = _compute_grafana_metrics(traces, tool_logs, tracker=tracker, registry=registry)
    return {
        **metrics_data,
        "grafana_url": "http://localhost:3000/d/harness-agent",
        "prometheus_metrics_url": "/metrics",
    }


# ------------------------------------------------------------------ Routes: Knowledge Gap Loop Management
@router.get("/knowledge-gaps")
def list_all_knowledge_gaps(
    request: Request,
    conversation_id: Optional[str] = Query(None),
    status: str = Query("all", pattern="^(all|pending|approved|rejected)$"),
) -> Dict[str, Any]:
    _require_staff(request)
    store = _store(request)
    paths = _kg_paths(request)
    db_items = [_strip_secrets(g) for g in store.list_conversation_gaps(conversation_id=conversation_id, status=None, limit=300)]

    all_items: List[Dict[str, Any]] = list(db_items)
    if not conversation_id:
        for fg in _load_file_gaps(paths["gaps_file"]):
            gid = str(fg.get("id") or "")
            if not gid:
                continue
            all_items.append(_strip_secrets({
                "id": gid,
                "gap_ref": f"file:{gid}",
                "gap_code": gid,
                "conversation_id": None,
                "conversation_title": f"Trace đánh giá · {fg.get('scenario_id') or 'eval'} ({fg.get('call') or 'call_1'})",
                "turn_num": fg.get("turn"),
                "query": fg.get("query") or "",
                "customer_text": fg.get("customer_text") or "",
                "seen": int(fg.get("seen") or 1),
                "status": fg.get("status") or "pending",
                "answer": fg.get("answer") or "",
                "must_say": list(fg.get("must_say") or []),
                "source": "eval_trace",
                "scenario_id": fg.get("scenario_id"),
                "call": fg.get("call"),
                "reviewed_by": fg.get("reviewed_by"),
                "reviewed_at": fg.get("reviewed_at"),
                "applied_at": fg.get("applied_at"),
            }))

    counts = {
        "all": len(all_items),
        "pending": sum(1 for x in all_items if x.get("status") == "pending"),
        "approved": sum(1 for x in all_items if x.get("status") == "approved"),
        "rejected": sum(1 for x in all_items if x.get("status") == "rejected"),
    }
    filtered = all_items if status == "all" else [x for x in all_items if x.get("status") == status]
    return {
        "items": filtered,
        "counts": counts,
        "supplement_markdown": _read_supplement_markdown(paths["kb_dir"]),
        "gaps_file": paths["gaps_file"],
    }


@router.patch("/knowledge-gaps/{gap_ref}")
def update_knowledge_gap(gap_ref: str, body: KnowledgeGapPatchRequest, request: Request) -> Dict[str, Any]:
    staff = _require_staff(request)
    store = _store(request)
    paths = _kg_paths(request)

    if gap_ref.startswith("db:"):
        try:
            gid = int(gap_ref.split(":", 1)[1])
        except ValueError:
            raise HTTPException(400, "Mã knowledge gap không hợp lệ.")
        updated = store.update_conversation_gap(
            gid,
            status=body.status,
            answer=body.answer,
            must_say=body.must_say,
            reviewed_by=staff["display_name"],
        )
        if updated is None:
            raise HTTPException(404, "Không tìm thấy mục knowledge gap.")
        return {"gap": _strip_secrets(updated)}

    raw_id = gap_ref.split(":", 1)[1] if gap_ref.startswith("file:") else gap_ref
    rows = _load_file_gaps(paths["gaps_file"])
    target = next((r for r in rows if str(r.get("id")) == raw_id), None)
    if target is None:
        raise HTTPException(404, "Không tìm thấy mục knowledge gap.")
    if body.status is not None:
        target["status"] = body.status
    if body.answer is not None:
        target["answer"] = body.answer
    if body.must_say is not None:
        target["must_say"] = list(body.must_say)
    target["reviewed_by"] = staff["display_name"]
    target["reviewed_at"] = datetime.now().isoformat(timespec="seconds")
    _save_file_gaps(paths["gaps_file"], rows)
    return {
        "gap": _strip_secrets({
            **target,
            "gap_ref": f"file:{raw_id}",
            "gap_code": raw_id,
            "source": "eval_trace",
        })
    }


@router.post("/knowledge-gaps/apply")
def apply_approved_knowledge_gaps(request: Request) -> Dict[str, Any]:
    _require_staff(request)
    store = _store(request)
    paths = _kg_paths(request)
    from scripts import knowledge_gap as kg_mod

    file_rows = _load_file_gaps(paths["gaps_file"])
    db_approved = store.list_conversation_gaps(status="approved", limit=300)

    merged_list: List[Dict[str, Any]] = []
    seen_queries = set()
    used_nums = set()

    for r in file_rows:
        q = str(r.get("query") or "").strip().lower()
        rid = str(r.get("id") or "")
        if rid.startswith("KG-") and rid[3:].isdigit():
            used_nums.add(int(rid[3:]))
        if r.get("status") == "approved" and str(r.get("answer") or "").strip():
            seen_queries.add(q)
            merged_list.append({
                "id": rid or "KG-01",
                "query": r.get("query") or "",
                "customer_text": r.get("customer_text") or "",
                "scenario_id": r.get("scenario_id") or "EVAL",
                "call": r.get("call") or "call_1",
                "turn": r.get("turn") or 1,
                "status": "approved",
                "answer": r.get("answer") or "",
                "must_say": list(r.get("must_say") or []),
            })

    next_num = (max(used_nums) + 1) if used_nums else 1
    applied_db_ids: List[int] = []
    for g in db_approved:
        ans = str(g.get("answer") or "").strip()
        q = str(g.get("query") or "").strip().lower()
        if not ans or not q:
            continue
        applied_db_ids.append(int(g["id"]))
        if q in seen_queries:
            continue
        seen_queries.add(q)
        while next_num in used_nums:
            next_num += 1
        used_nums.add(next_num)
        kg_id = f"KG-{next_num:02d}"
        next_num += 1
        merged_list.append({
            "id": kg_id,
            "query": g.get("query") or "",
            "customer_text": g.get("customer_text") or "",
            "scenario_id": g.get("conversation_id") or "PORTAL",
            "call": "call_1",
            "turn": g.get("turn_num") or 1,
            "status": "approved",
            "answer": ans,
            "must_say": list(g.get("must_say") or []),
        })

    applied = kg_mod.apply(merged_list, kb_dir=paths["kb_dir"], test_dir=paths["test_dir"])
    for db_id in applied_db_ids:
        store.update_conversation_gap(db_id, mark_applied=True)

    return {
        "applied_count": len(applied),
        "applied_ids": [g["id"] for g in applied],
        "kb_file": os.path.join(paths["kb_dir"], "bo-sung-tri-thuc.md"),
        "test_dir": paths["test_dir"],
        "supplement_markdown": _read_supplement_markdown(paths["kb_dir"]),
    }


# ------------------------------------------------------------------ Demo Seed for Incident History
@router.post("/demo/seed")
def seed_incident_history_demo(request: Request) -> Dict[str, Any]:
    _require_staff(request)
    store = _store(request)
    ref_date = _catalog_maps()["reference_date"]
    reg = getattr(request.app.state, "metrics", None)
    seeded: List[str] = []

    if store.get_conversation("conv_inc_demo_gap") is None:
        store.create_conversation(
            conversation_id="conv_inc_demo_gap",
            contact_id="0984726714",
            channel="web_chat",
            call_date=ref_date,
            customer_id="C001",
            customer_name="Hoa",
            honorific="chị",
            title="Hỏi gói miễn công lắp đặt máy lọc nước",
        )
        store.add_message(
            "conv_inc_demo_gap",
            "user",
            "Cho chị hỏi máy lọc nước RO Karofi 9 lõi đặt online có gói miễn công lắp đặt không em?",
            customer_id="C001",
            customer_name="Hoa",
            honorific="chị",
            sender_name="Chị Hoa",
        )
        store.add_message(
            "conv_inc_demo_gap",
            "assistant",
            "Dạ hiện tại trong tài liệu chính sách của shop chưa có thông tin cụ thể về gói miễn công lắp đặt cho mẫu Karofi 9 lõi. Em ghi nhận để chuyển bộ phận phụ trách bổ sung và phản hồi lại chị ạ.",
            customer_id="C001",
            sender_name="Trợ lý AI",
        )
        entries_gap = [
            {
                "call_id": "call_inc_1",
                "tool": "catalog.search",
                "caller": "LLMOrchestrator",
                "args": {"query": "Karofi 9 lõi"},
                "result": {"items": [{"sku": "SKU-WP-RO9", "name": "Máy lọc nước RO Karofi 9 lõi", "price_vnd": 6490000}]},
                "duration_ms": 42.0,
            },
            {
                "call_id": "call_inc_2",
                "tool": "search_policy",
                "caller": "LLMOrchestrator",
                "args": {"query": "gói miễn công lắp đặt"},
                "result": {
                    "chunks": [
                        {
                            "chunk_id": "[PB-05]",
                            "doc_name": "playbook-telesale.md",
                            "answerable": False,
                            "content": "Chưa có thông tin trong tài liệu chính sách.",
                        }
                    ]
                },
                "duration_ms": 185.0,
            },
        ]
        store.add_tool_logs("conv_inc_demo_gap", 1, entries_gap)
        tr_row = {
            "call": "call_1",
            "customer_text": "Cho chị hỏi máy lọc nước RO Karofi 9 lõi đặt online có gói miễn công lắp đặt không em?",
            "latency": {"ttft_ms": 1120, "total_ms": 1940},
            "call_brief_latency_ms": 210,
            "llm_cost": {"vnd_cost": 22.5, "prompt_tokens": 2400, "completion_tokens": 190, "cached_tokens": 1800, "llm_calls": 2},
            "latency_detail": {"rounds_before_first_token": 1, "final_round_ttft_ms": 540, "tool_ms": 227},
            "guardrail": {"approved": True, "violation": None},
            "order_gate": [],
        }
        store.add_turn_trace("conv_inc_demo_gap", 1, tr_row, entries_gap)
        if reg is not None:
            observe_turn(reg, {**tr_row, "tool_calls": entries_gap}, source="api", config="full")
        store.save_call_brief(
            "conv_inc_demo_gap",
            _enrich_customer_call_brief(
                {
                    "customer_name": "Hoa",
                    "honorific": "chị",
                    "product_advised": "SKU-WP-RO9",
                    "price_quoted_vnd": 6490000,
                    "customer_goal": "Hỏi gói miễn công lắp đặt máy lọc nước Karofi 9 lõi",
                    "conversation_summary": "AI tra catalog & search_policy; không có thông tin gói miễn công lắp đặt ([PB-05]).",
                    "must_not_ask": ["customer_name", "phone"],
                    "must_carry_over": ["product_advised"],
                },
                {"phone": "0984726714", "name": "Hoa", "honorific": "chị", "shipping_address": "45 Nguyễn Huệ, Q.1, TP.HCM"},
            ),
        )
        store.mark_ended("conv_inc_demo_gap")
        scan_and_record_conversation_gaps(store, "conv_inc_demo_gap")
        seeded.append("conv_inc_demo_gap")

    if store.get_conversation("conv_inc_demo_err") is None:
        store.create_conversation(
            conversation_id="conv_inc_demo_err",
            contact_id="0985003703",
            channel="web_chat",
            call_date=ref_date,
            customer_id="C031",
            customer_name="Oanh",
            honorific="chị",
            title="Cảnh báo giá hết hạn & lỗi tool báo giá",
        )
        store.add_message(
            "conv_inc_demo_err",
            "user",
            "Mã AP-SEP tháng 9 giảm sâu cho AirPure Y còn áp dụng được không em?",
            customer_id="C031",
            customer_name="Oanh",
            honorific="chị",
            sender_name="Chị Oanh",
        )
        store.add_message(
            "conv_inc_demo_err",
            "assistant",
            "Dạ mã AP-SEP đã hết hiệu lực từ cuối tháng 9 ạ. Hiện AirPure Y có ưu đãi quà tặng màng lọc GIFT-FILTER. Em xin chuyển chuyên viên kiểm tra thêm quyền lợi cho chị nhé.",
            customer_id="C031",
            sender_name="Trợ lý AI",
        )
        entries_err = [
            {
                "call_id": "call_err_1",
                "tool": "pricing.get_quote",
                "caller": "LLMOrchestrator",
                "args": {"sku": "SKU-AP-Y", "promo_code": "AP-SEP", "qty": 1},
                "result": {"error": "Khuyến mãi AP-SEP đã hết hạn (effective_to=2026-09-30)"},
                "duration_ms": 68.0,
            },
            {
                "call_id": "call_err_2",
                "tool": "handoff.transfer",
                "caller": "LLMOrchestrator",
                "args": {"brief": {"product_advised": "SKU-AP-Y", "escalation_reason": "Khách hỏi mã hết hạn AP-SEP"}},
                "result": {"ticket_id": "HT-INC02", "status": "queued"},
                "duration_ms": 24.0,
            },
        ]
        store.add_tool_logs("conv_inc_demo_err", 1, entries_err)
        tr_err = {
            "call": "call_1",
            "customer_text": "Mã AP-SEP tháng 9 giảm sâu cho AirPure Y còn áp dụng được không em?",
            "latency": {"ttft_ms": 3420, "total_ms": 4890},
            "call_brief_latency_ms": 310,
            "llm_cost": {"vnd_cost": 41.0, "prompt_tokens": 3100, "completion_tokens": 260, "cached_tokens": 1950, "llm_calls": 3},
            "latency_detail": {"rounds_before_first_token": 2, "final_round_ttft_ms": 1150, "tool_ms": 92},
            "guardrail": {"approved": False, "violation": "expired_promo_blocked"},
            "order_gate": [{"action": "blocked_expired_promo"}],
        }
        store.add_turn_trace("conv_inc_demo_err", 1, tr_err, entries_err)
        if reg is not None:
            observe_turn(reg, {**tr_err, "tool_calls": entries_err}, source="api", config="full")
        brief_err = _enrich_customer_call_brief(
            {
                "customer_name": "Oanh",
                "honorific": "chị",
                "product_advised": "SKU-AP-Y",
                "price_quoted_vnd": 5200000,
                "blocker": "promo_expired",
                "escalation_reason": "Khách hỏi mã hết hạn AP-SEP và tool báo giá trả lỗi",
                "conversation_summary": "Tool pricing.get_quote báo lỗi AP-SEP hết hạn; guardrail chặn nhắc giá sai và chuyển HT-INC02.",
                "stale_warnings": ["Mã AP-SEP đã hết hạn ngày 30/09/2026"],
                "must_not_ask": ["customer_name", "phone", "product_advised"],
            },
            {"phone": "0985003703", "name": "Oanh", "honorific": "chị"},
        )
        store.start_handoff("conv_inc_demo_err", "HT-INC02", "Khách hỏi mã hết hạn AP-SEP", brief_err)
        store.save_call_brief("conv_inc_demo_err", brief_err)
        scan_and_record_conversation_gaps(store, "conv_inc_demo_err")
        seeded.append("conv_inc_demo_err")

    return {"seeded": seeded, "total_conversations": len(store.list_all_conversations_for_incidents())}
