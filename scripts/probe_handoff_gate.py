"""Gọi RIÊNG chốt chuyển máy (authorize_handoff) trên các lượt chuyển máy thừa của một trace — tốn LLM (~15 VND/lần), xin duyệt trước.
    python scripts/probe_handoff_gate.py --trace runs/m1_fix1128/trace.jsonl --scenarios runs/m1_fix1128/scen --repeat 3
In: kịch bản, lượt, basis/category/rule mỗi lần; tổng số lần còn cho chuyển."""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "BTC-Data-Vong1-TEAMS", "eval"))
import reference_eval as ref  # noqa: E402
from src.harness.reply_reader import authorize_handoff  # noqa: E402
from src.llm.client import LLMClient  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--trace"); ap.add_argument("--scenarios"); ap.add_argument("--repeat", type=int, default=3)
ap.add_argument("--also-needed", action="store_true", help="thêm các lượt chuyển máy ĐÚNG để kiểm không mất ca")
a = ap.parse_args()
scen, tr = ref.load_scenarios(a.scenarios), ref.load_trace(a.trace)
llm = LLMClient(); llm.cost_tracker.set_hard_cap(2000)
allowed = total = 0
for (sid, call), rows in sorted(tr.items()):
    spec = scen.get(sid, {}).get("calls", {}).get(call, {})
    need = spec.get("expected_outcome") == "chuyen_may" or (spec.get("success_if") or {}).get("tool_called") == "handoff.transfer"
    if need and not a.also_needed:
        continue
    prev = ""
    for r in rows:
        if any(tc["name"] == "handoff.transfer" for tc in r.get("tool_calls", [])):
            out = [authorize_handoff(llm, r["customer_text"], prev) for _ in range(a.repeat)]
            ok = sum(v["authorized"] for v in out); allowed += ok; total += a.repeat
            print(f"{'CAN' if need else 'THUA'} {sid}/{call} l{r['turn']} cho_chuyen {ok}/{a.repeat} | " + " ; ".join(f"{v['basis']},{v['category']},{v['rule']}" for v in out))
        prev = r.get("agent_text", "")
print("tong cho chuyen", allowed, "/", total, "| chi phi VND", round(llm.cost_tracker.spent_vnd()))
