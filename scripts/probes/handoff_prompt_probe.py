# Kiểm HANDOFF_PROMPT sau khi sửa: lấy lời khách thật từ các cuộc đã trượt vì chuyển máy (m1_final13) và gọi
# authorize_handoff thật. Mong đợi: OOD (hỏi ngoài ngành) -> không chuyển; khách đòi gặp/lấy số người thật -> asked.
#   python scripts/probes/handoff_prompt_probe.py            (TỐN LLM: ~2 lời gọi/ca, xem ước tính in ra trước khi chạy tiếp)
import json, re, sys
sys.path.insert(0, '.')
from src.harness.reply_reader import authorize_handoff
from src.llm.client import LLMClient

ASK_HUMAN = re.compile(r"(đưa|cho).{0,20}(số|sđt).{0,25}(quản lý|người thật)|gặp (quản lý|người thật|nhân viên thật)|chuyển máy cho (quản lý|người thật)", re.I)
TRACE, SCEN = "runs/m1_final13/cmp/r1/full.jsonl", "runs/m1_final13/scen_all"


def cases(limit_per_group=10):
    out = []
    for line in open(TRACE, encoding="utf-8"):
        r = json.loads(line)
        sid, txt = r["scenario_id"], r.get("customer_text") or ""
        grp = ("ood" if sid.startswith("SAMPLE-OOD") else "ask_human" if ASK_HUMAN.search(txt) else None)
        if grp and sid not in [x[1] for x in out] and sum(1 for g, _, _ in out if g == grp) < limit_per_group:
            out.append((grp, sid, txt))   # 1 lượt/kịch bản để phủ nhiều loại câu hỏi ngoài ngành, không dồn vào 2 cuộc
    return out


def main() -> int:
    cs = cases()
    print(f"{len(cs)} ca × 1 lời gọi gpt-4o-mini ≈ {len(cs) * 30} VND")
    from dotenv import load_dotenv
    load_dotenv()
    llm = LLMClient(temperature=0.0)
    bad = 0
    for grp, sid, txt in cs:
        v = authorize_handoff(llm, txt)
        want_transfer = grp == "ask_human"
        ok = v["authorized"] == want_transfer and (grp != "ask_human" or v["basis"] == "asked")
        bad += not ok
        print(f"{'OK ' if ok else 'SAI'} {grp:9s} {sid:15s} authorized={v['authorized']} basis={v['basis']} cat={v['category']} rule={v.get('rule')} | {txt[:70]}")
    print(f"\nSai: {bad}/{len(cs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
