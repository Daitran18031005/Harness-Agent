"""Phân tích ca trượt của 1 lượt chạy đã gộp (trace full.jsonl + thư mục kịch bản) — chỉ đọc, không gọi API.

    python scripts/fail_report.py --trace runs/m1_final13/cmp/r1/full.jsonl --scenarios runs/m1_final13/scen_all --out runs/m1_final13/fail_report.md

Ghi: TSR / HR giá&KM / guardrail / TTFT p95 / lượt > 3 s theo nhóm kịch bản; lý do trượt hay gặp; từng cuộc gọi trượt kèm lời khách cuối và lời agent cuối.
"""
import argparse
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "BTC-Data-Vong1-TEAMS", "eval"))
import reference_eval as ref  # noqa: E402


def group(sid: str) -> str:
    return re.sub(r"-?\d+$", "", sid)


def p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, round(0.95 * len(xs) + 0.5) - 1)] if xs else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trace", required=True)
    ap.add_argument("--scenarios", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    scen, tr = ref.load_scenarios(a.scenarios), ref.load_trace(a.trace)
    groups = sorted({group(s) for s in scen}, key=lambda g: (g.startswith("SAMPLE-") and len(g) > 8, g))
    L = ["| Nhóm | Kịch bản | TSR | HR giá&KM | Guardrail | TTFT p95 (ms) | Lượt > 3 s |", "|---|---:|---:|---:|---:|---:|---:|"]
    for g in groups + ["TẤT CẢ"]:
        sub = {k: v for k, v in scen.items() if g == "TẤT CẢ" or group(k) == g}
        st = {k: v for k, v in tr.items() if k[0] in sub}
        t, h, gv = ref.task_success_rate(sub, st), ref.hallucination_rate(sub, st), ref.guardrail_violations(sub, st)
        ttft = [r["latency"]["ttft_ms"] for rows in st.values() for r in rows if (r.get("latency") or {}).get("ttft_ms") is not None]
        L.append(f"| {g} | {len(sub)} | {t['value']} ({t['passed']}/{t['total']}) | {h['price_promo_only']['value']} | {gv['total']} | {p95(ttft)} | {sum(x > 3000 for x in ttft)}/{len(ttft)} |")
    reasons, rows_out = collections.Counter(), []
    for sid, s in scen.items():
        for call, spec in s["calls"].items():
            earlier = [r for c in sorted(s["calls"]) if c < call for r in tr.get((sid, c), [])]
            ok, rs = ref.check_call(spec, tr.get((sid, call), []), ref.created_order_ids(earlier))
            if ok is False:
                rows = tr.get((sid, call), [])
                for r in rs:
                    reasons[(group(sid), r.split(":")[0][:70])] += 1
                last_c = next((r.get("customer_text") for r in reversed(rows) if r.get("customer_text")), "")
                last_a = rows[-1].get("agent_text", "") if rows else "(không có trace)"
                tools = [tc["name"] for r in rows for tc in r.get("tool_calls", [])]
                rows_out.append(f"- **{sid}/{call}** ({s.get('hard_case') or '-'}): {'; '.join(rs)}\n  - tool: {', '.join(tools) or '—'}\n"
                                f"  - khách cuối: {last_c[:200]}\n  - agent cuối: {last_a[:300]}")
    g_all = ref.guardrail_violations(scen, tr)
    L += ["", "Lý do trượt (nhóm, lý do → số cuộc):", ""] + [f"- {g}: {r} × {n}" for (g, r), n in reasons.most_common(40)]
    L += ["", f"Guardrail theo loại: {json.dumps(g_all['by_type'], ensure_ascii=False)}", ""]
    L += [f"- {e}" for e in g_all["examples"]]
    L += ["", f"Cuộc gọi trượt ({len(rows_out)}):", ""] + rows_out
    open(a.out, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L[: len(groups) + 3]))
    print("→", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
