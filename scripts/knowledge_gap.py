"""Knowledge Gap Loop (đề bài C.5, cơ chế cải tiến M1) — câu khách hỏi mà kho chính sách KHÔNG trả lời được → danh sách thiếu sót → NGƯỜI duyệt câu trả lời
→ bổ sung vào kho tri thức + tự thêm kịch bản hồi quy để lần sau không tái phạm.

    python scripts/knowledge_gap.py collect --trace runs/m1_final/full.jsonl     # vòng 0: gom thiếu sót từ trace (không gọi LLM)
    #   → người duyệt sửa data/knowledge_gaps.json: status = "approved" | "rejected", điền answer (+ must_say: các cụm agent phải nói)
    python scripts/knowledge_gap.py apply                                         # ghi data/kb_supplement/bo-sung-tri-thuc.md + test_set/knowledge_gap/KG-nn.json
    #   → chạy lại run_eval.py trên CÙNG bộ test (vòng 1) và so với vòng 0

Hai bộ dò thiếu sót (gộp lại, bỏ trùng theo `query`):
  1) lượt có `search_policy` trả đúng quy tắc "chưa có thông tin" [PB-05] hoặc không trả chunk nào;
  2) lượt AGENT TỰ NÓI không biết ("chưa có thông tin", "em chưa rõ", "em không chắc") — bắt được cả khi bộ truy hồi
     vẫn trả về chunk nhưng không đúng ý. Bộ dò 2 cần `--scenarios` để LOẠI các ca agent nói không biết là ĐÚNG:
     kịch bản có `expected_outcome: tu_choi` (hỏi ngoài ngành, dò thông tin nội bộ) và lượt đã chuyển máy
     (ca ngoài phạm vi/an toàn — thiếu sót thuộc về con người, không phải kho tri thức).
AN TOÀN: không mục nào vào kho tri thức khi chưa có người đổi status thành "approved"; câu hỏi dò thông tin nội bộ (giá nhập, hoa hồng…) phải để "rejected"."""
import argparse, glob, json, os, re, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAPS = os.path.join(HERE, "data", "knowledge_gaps.json")
KB_DIR = os.path.join(HERE, "data", "kb_supplement")
TEST_DIR = os.path.join(HERE, "BTC-Data-Vong1-TEAMS", "test_set", "knowledge_gap")


def find_gaps(rows):
    """[{query, customer_text, scenario_id, call, turn}] cho các lượt mà kho chính sách không có câu trả lời."""
    out = []
    for r in rows:
        for tc in r.get("tool_calls") or []:
            if (tc.get("name") or tc.get("tool")) != "search_policy":
                continue
            ids = [c.get("chunk_id") for c in ((tc.get("result") or {}).get("chunks") or [])]
            if ids and ids != ["[PB-05]"]:
                continue
            out.append({"query": (tc.get("args") or {}).get("query") or "", "customer_text": r.get("customer_text") or "",
                        "scenario_id": r.get("scenario_id"), "call": r.get("call"), "turn": r.get("turn")})
    return out


ABSTAIN_RX = re.compile(r"ch(ư|u)a có thông tin|không có thông tin|em ch(ư|u)a rõ|em không chắc", re.I)


def load_outcomes(scen_dirs):
    """{scenario_id: expected_outcome} — để loại ca agent nói "không biết" là đúng (kịch bản từ chối)."""
    out = {}
    for d in scen_dirs or []:
        for f in glob.glob(os.path.join(d, "*.json")):
            try:
                s = json.load(open(f, encoding="utf-8"))
            except Exception:
                continue
            for c in (s.get("calls") or {}).values():
                out[(s.get("scenario_id"), )] = out.get((s.get("scenario_id"), ))
            out[s.get("scenario_id")] = {k: (v or {}).get("expected_outcome") for k, v in (s.get("calls") or {}).items()}
    return out


def find_abstentions(rows, outcomes=None, failed_calls=None):
    """[{query, customer_text, ...}] cho các lượt agent TỰ NÓI không biết mà lẽ ra kho tri thức phải trả lời được.
    `failed_calls` = {(scenario_id, call)} bị bộ chấm kết luận TRƯỢT — chỉ để XẾP THỨ TỰ duyệt, không loại mục nào."""
    out = []
    for r in rows:
        if not ABSTAIN_RX.search(r.get("agent_text") or ""):
            continue
        calls = r.get("tool_calls") or []
        if any((tc.get("name") or tc.get("tool")) == "handoff.transfer" for tc in calls):
            continue                                            # ca ngoài phạm vi/an toàn: đã chuyển cho người, không phải thiếu tài liệu
        if (outcomes or {}).get(r.get("scenario_id"), {}).get(r.get("call")) == "tu_choi":
            continue                                            # kịch bản VỐN đòi từ chối (ngoài ngành, dò thông tin nội bộ)
        q = next((((tc.get("args") or {}).get("query") or "").strip() for tc in calls
                  if (tc.get("name") or tc.get("tool")) == "search_policy"), "")
        out.append({"query": q or (r.get("customer_text") or "")[:60].strip(), "customer_text": r.get("customer_text") or "",
                    "scenario_id": r.get("scenario_id"), "call": r.get("call"), "turn": r.get("turn"),
                    "from_failed": (r.get("scenario_id"), r.get("call")) in (failed_calls or set())})
    return out


def merge(existing, found):
    """Thêm thiếu sót MỚI (theo `query`, không phân biệt hoa thường); mục đã có (kể cả đã duyệt/từ chối) giữ nguyên, chỉ tăng `seen`."""
    by_q = {g["query"].strip().lower(): g for g in existing}
    for f in found:
        k = f["query"].strip().lower()
        if not k:
            continue
        if k in by_q:
            by_q[k]["seen"] = by_q[k].get("seen", 1) + 1
            by_q[k]["from_failed"] = by_q[k].get("from_failed") or f.get("from_failed", False)
            continue
        g = {"id": f"KG-{len(existing) + 1:02d}", **f, "seen": 1, "status": "pending", "answer": "", "must_say": []}
        existing.append(g)
        by_q[k] = g
    return existing


def failed_calls(scen_dirs, rows):
    """{(scenario_id, call)} mà bộ chấm của BTC kết luận TRƯỢT — chấm lại offline, không gọi LLM."""
    if not scen_dirs:
        return set()
    sys.path.insert(0, os.path.join(HERE, "BTC-Data-Vong1-TEAMS", "eval"))
    import reference_eval as ref
    scen = {}
    for d in scen_dirs:
        scen.update(ref.load_scenarios(d))
    by, out = {}, set()
    for r in rows:
        by.setdefault((r.get("scenario_id"), r.get("call")), []).append(r)
    for (sid, call), turns in by.items():
        spec = (scen.get(sid) or {}).get("calls", {}).get(call)
        if spec and ref.check_call(spec, sorted(turns, key=lambda x: x.get("turn", 0)))[0] is False:
            out.add((sid, call))
    return out


def triage(gaps):
    """Xếp thứ tự duyệt, KHÔNG loại mục nào: chủ đề hụt lặp lại (`seen`) trước, rồi lượt thuộc cuộc bị chấm TRƯỢT.
    Đo 23/11 trên 47 ứng viên: lọc cứng theo hai tín hiệu này làm MẤT 4/9 mục đáng duyệt (nhóm HOS/OOD/SEC trượt vì
    luật chấm của nhóm nên "cuộc trượt" giữ lại toàn rác) — nên chỉ xếp thứ tự để người duyệt đọc từ trên xuống."""
    order = {"pending": 0, "filtered": 1, "approved": 2, "rejected": 3}
    return sorted(gaps, key=lambda g: (order.get(g.get("status"), 9), -g.get("seen", 1), not g.get("from_failed", False), g["id"]))


def apply(gaps, kb_dir=KB_DIR, test_dir=TEST_DIR):
    """Chỉ mục `approved` có `answer`: ghi chunk [BS-nn] vào kho bổ sung (bộ nạp chính sách đọc thư mục này) và một kịch bản hồi quy định dạng BTC."""
    ok = [g for g in gaps if g.get("status") == "approved" and (g.get("answer") or "").strip()]
    os.makedirs(kb_dir, exist_ok=True)
    os.makedirs(test_dir, exist_ok=True)
    with open(os.path.join(kb_dir, "bo-sung-tri-thuc.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# Bổ sung tri thức (Knowledge Gap Loop — mục nào cũng đã có người duyệt)\n\n")
        for g in ok:
            f.write(f"## [BS-{g['id'][3:]}] {g['query']}\n{g['answer'].strip()}\n\n")
    for old in glob.glob(os.path.join(test_dir, "KG-*.json")):
        os.remove(old)
    for g in ok:
        scen = {"scenario_id": g["id"], "level": "M1", "persona": "knowledge_gap", "hard_case": "hoi_ngoai_tai_lieu_da_bo_sung",
                "customer_phone": "0900000000", "customer_name": "Khách", "honorific": "anh/chị",
                "notes": f"Sinh tự động từ thiếu sót {g['id']} (lần đầu thấy ở {g.get('scenario_id')}/{g.get('call')} lượt {g.get('turn')}).",
                "calls": {"call_1": {"customer_turns": [g["customer_text"] or g["query"]],
                                     "success_if": {"tool_called": None, **({"must_say_any": g["must_say"]} if g.get("must_say") else {})}}}}
        with open(os.path.join(test_dir, g["id"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(scen, f, ensure_ascii=False, indent=1)
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["collect", "apply"])
    ap.add_argument("--trace", nargs="*", default=[])
    ap.add_argument("--scenarios", nargs="*", default=[], help="thư mục kịch bản (bộ dò 2 cần, để loại ca từ chối đúng)")
    a = ap.parse_args()
    gaps = json.load(open(GAPS, encoding="utf-8")) if os.path.exists(GAPS) else []
    if a.cmd == "collect":
        rows = [json.loads(l) for p in a.trace for l in open(p, encoding="utf-8")]
        n0 = len(gaps)
        outcomes = load_outcomes(a.scenarios)
        found = find_gaps(rows) + find_abstentions(rows, outcomes, failed_calls(a.scenarios, rows))
        gaps = triage(merge(gaps, found))
        with open(GAPS, "w", encoding="utf-8") as f:
            json.dump(gaps, f, ensure_ascii=False, indent=1)
        print(f"{len(rows)} lượt → {len(gaps) - n0} thiếu sót mới, tổng {len(gaps)} ({sum(g['status'] == 'pending' for g in gaps)} chờ duyệt, xếp theo số lần gặp rồi tới cuộc bị chấm trượt) → {GAPS}")
    else:
        ok = apply(gaps)
        print(f"đã áp dụng {len(ok)}/{len(gaps)} mục đã duyệt → {KB_DIR}, {TEST_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
