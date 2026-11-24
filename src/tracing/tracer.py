"""
Turn Tracer Module: Ghi nhận log trace chuẩn JSONL theo schema BTC (schemas/trace_log.schema.json).
Cung cấp dữ liệu trực tiếp cho script reference_eval.py.

Latency KHÔNG được bịa ở đây: caller phải truyền số đo thật (perf_counter ở ranh giới
harness). Không có giá trị mặc định cố định/ngẫu nhiên nào (B1).
"""
import os
import json
from typing import Dict, Any, List, Optional

INPUT_MODES = ("clean", "asr_transcript", "chat_teencode")

# Cờ env của hệ thống (launch.sh đặt) — ghi vào mỗi dòng trace để lần chạy TỰ nói nó chạy cấu hình nào.
# Cờ KHÔNG có trong chuỗi này = dùng mặc định của commit (commit.txt trong thư mục runs ghi commit).
FLAG_PREFIXES = ("LLM_", "POLICY_", "READER_", "PARALLEL_", "HANDOFF_", "RECEIVED_", "LOOKUP_",
                 "EARLY_", "LATE_", "DRIVER_", "NUDGE_", "PREFETCH_", "SHORTLIST_", "RERANK_",
                 "TOOL_FIRST_", "VECTOR_BACKEND", "PROMPT_CACHE_", "GATE_")
_SECRET_PARTS = ("KEY", "TOKEN", "SECRET", "PASSWORD")


def run_flags() -> str:
    """Các cờ env đang đặt, dạng "A=1;B=on" (đã bỏ mọi tên trông như bí mật). Không cache: env có thể đổi giữa các lượt."""
    return ";".join(f"{k}={os.environ[k].strip()}" for k in sorted(os.environ)
                    if k.startswith(FLAG_PREFIXES) and not any(s in k.upper() for s in _SECRET_PARTS))


class TurnTracer:
    def __init__(self, trace_file: str = "runs/ui_session.jsonl"):
        self.trace_file = trace_file
        os.makedirs(os.path.dirname(os.path.abspath(trace_file)), exist_ok=True)

    def log(self, run_id: str, config: str, scenario_id: str, call: str, turn: int,
            customer_text: str, agent_text: str, questions: List[Dict[str, Any]],
            claims: List[Dict[str, Any]], facts_used: List[str], tool_calls: List[Dict[str, Any]],
            ttft_ms: int, total_ms: int, llm_cost: Optional[Dict[str, Any]] = None,
            call_brief_latency_ms: Optional[int] = None,
            memory_writes: Optional[List[Dict[str, Any]]] = None,
            customer_input_mode: str = "clean",
            extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:

        if customer_input_mode not in INPUT_MODES:
            raise ValueError(f"customer_input_mode phải thuộc {INPUT_MODES}, nhận '{customer_input_mode}'")

        record = {
            "run_id": run_id,
            "config": config,
            "scenario_id": scenario_id,
            "call": call,
            "turn": turn,
            "customer_text": customer_text,
            "agent_text": agent_text,
            "questions": questions,
            "claims": claims,
            "facts_used": facts_used,
            "tool_calls": tool_calls,
            "latency": {
                "ttft_ms": int(ttft_ms),
                "total_ms": int(total_ms),
            },
            # Chỉ có giá trị ở turn 1 của call_2/call_3 (đo từ lúc nhận diện khách tới khi Call Brief sẵn sàng).
            "call_brief_latency_ms": None if call_brief_latency_ms is None else int(call_brief_latency_ms),
            "memory_writes": memory_writes or [],
            "customer_input_mode": customer_input_mode,
            "run_flags": run_flags(),
        }
        if llm_cost:
            # Field tùy chọn (không có trong required[]) — an toàn với trace_log.schema.json
            # vì schema không khóa additionalProperties.
            record["llm_cost"] = llm_cost
        if extra:
            record.update(extra)

        with open(self.trace_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        return record


def measure_latency(t_start: float, t_end: float, llm_timing: Optional[Dict[str, Any]] = None) -> Dict[str, int]:
    """Quy đổi mốc perf_counter (giây) tại ranh giới harness thành ttft_ms/total_ms.
    - Nhánh có LLM (stream): TTFT = thời gian chuẩn bị trước LLM + thời gian tới token text đầu
      tiên của vòng trả lời cuối. Lưu ý: guardrail chạy SAU khi sinh xong, nên nếu UI stream thật
      cho khách thì phải đệm token tới khi guardrail duyệt — đây là số đo của mô hình, ghi rõ ở báo cáo.
    - Nhánh không-LLM (rule-based): không stream -> TTFT = Total (đúng hướng dẫn BTC, quy tắc 7)."""
    total_ms = int(round((t_end - t_start) * 1000))
    if llm_timing and "ttft_ms" in llm_timing and "started_at" in llm_timing:
        pre_ms = (llm_timing["started_at"] - t_start) * 1000
        llm_timing["pre_llm_ms"] = int(round(pre_ms))      # phần code trước vòng LLM đầu → latency_detail (monitoring_extras chạy sau hàm này)
        ttft_ms = int(round(pre_ms + llm_timing["ttft_ms"]))
        ttft_ms = min(ttft_ms, total_ms)
    else:
        ttft_ms = total_ms
    return {"ttft_ms": ttft_ms, "total_ms": total_ms}


def monitoring_extras(meta: Dict[str, Any]) -> Dict[str, Any]:
    """Trường phụ của dòng trace cho giám sát (Grafana): phân rã TTFT theo vòng LLM + kết quả guardrail. Chỉ thêm khi có dữ liệu; không khóa trong schema BTC."""
    lt = meta.get("llm_timing") or {}
    out: Dict[str, Any] = {}
    if "rounds_before_first_token" in lt:
        out["latency_detail"] = {k: lt[k] for k in ("rounds_before_first_token", "round_ms", "tool_ms", "final_round_ttft_ms", "prompt_tokens", "cached_tokens", "reader_ms", "reader_calls", "reader_parallel", "nudged", "required_no_tool", "hedged_rounds", "pre_llm_ms") if k in lt}
    if meta.get("violation") or meta.get("guardrail_approved") is False:
        out["guardrail"] = {"approved": bool(meta.get("guardrail_approved")), "violation": meta.get("violation")}
    return out
