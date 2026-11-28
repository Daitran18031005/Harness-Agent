"""So 2 cách đưa câu ASR vào pipeline cuộc gọi (gọi LLM THẬT — cần duyệt chi phí trước):
  raw     : câu Gipformer chỉ hạ chữ thường (hướng 1, LLM-first — đang dùng)
  cleaned : câu đã qua lớp luật live_asr (ITN, tên catalog, size)

    python scripts/probe_asr_llm_first.py --max-cost-vnd 1000 --out runs/probe_asr_llm_first.jsonl

Mỗi lượt là MỘT cuộc gọi mới (SĐT riêng), DB bộ nhớ tạm — không đụng data/team4shop.db.
"""
import argparse
import json
import os
import sys
import tempfile
import time

CODE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, CODE)
os.chdir(CODE)

# (câu kiểu Gipformer, sku mong đợi, chuỗi phải có trong tham số tool/trả lời — để chấm tay nhanh)
CASES = [
    ("CHO CHỊ HỎI AI PUA Y CÒN HÀNG KHÔNG", "SKU-AP-Y", []),
    ("GIÀY CHẠY BỘ RAN LAI MỘT SAI BỐN MƯƠI HAI CÒN KHÔNG EM", "SKU-SN-RUN1", ["42"]),
    ("RAN LAI HAI PRO SAI BA TÁM MÀU ĐEN GIÁ BAO NHIÊU", "SKU-SN-RUN2", ["38"]),
    ("MÁY LỌC NƯỚC KA RÔ PHI CHÍN LÕI GIÁ BAO NHIÊU VẬY EM", "SKU-WF-RO9", []),
    ("SAO MI SMÁT BỐN LAI CÓ TỐT KHÔNG EM", "SKU-XM-4L", []),
    ("TƯ VẤN MÁY LỌC KHÔNG KHÍ CHO PHÒNG HAI MƯƠI LĂM MÉT VUÔNG GIÁ DƯỚI NĂM TRIỆU", None, ["25"]),
    ("E PIA ÍCH VỚI E PIA Y KHÁC NHAU CHỖ NÀO", "SKU-AP-X", []),
    ("NỒI CHIÊN LÓC AN LÓC BỐN LÍT CÒN HÀNG KHÔNG", "SKU-AF-4L", []),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-cost-vnd", type=float, required=True)
    ap.add_argument("--out", default="runs/probe_asr_llm_first.jsonl")
    a = ap.parse_args(argv)

    tmp = tempfile.mkdtemp(prefix="probe_asr_")
    os.environ["HARNESS_DB_PATH"] = os.path.join(tmp, "probe.db")
    from pipeline import CallCenterHarnessPipeline
    from src.channels.asr_postprocess import to_lower_vi
    from src.channels.live_asr import _short_names, clean_live_transcript
    from src.channels.normalizer import InputChannel
    from src.llm.cost_tracker import BudgetExceeded

    p = CallCenterHarnessPipeline(trace_file=os.path.join(tmp, "trace.jsonl"))
    if not p.llm_client.available:
        print("Không có OPENAI_API_KEY — dừng (bài đo này cần LLM thật).")
        return 2
    ct = p.llm_client.cost_tracker
    ct.set_hard_cap(a.max_cost_vnd)
    rows = []
    n = 0
    try:
        for i, (raw, sku, must) in enumerate(CASES):
            for mode in ("raw", "cleaned"):
                n += 1
                text = to_lower_vi(raw) if mode == "raw" else clean_live_transcript(raw, "0900000000", "2026-11-25")
                contact = f"09{88000000 + n:08d}"
                before = ct.spent_vnd()
                t0 = time.perf_counter()
                res = p.handle_incoming_request(text, contact, InputChannel.HOTLINE, is_audio=True, call_date="2026-11-25",
                                                scenario_id="PROBE-ASR", call_name=f"probe_{n}", turn_num=1)
                ms = round((time.perf_counter() - t0) * 1000)
                p.end_call(contact, trigger="end")
                calls = res.get("tool_calls") or []
                blob = json.dumps(calls, ensure_ascii=False) + " " + (res.get("answer") or "")
                row = {"case": i, "mode": mode, "input": text, "answer": res.get("answer"), "ms": ms,
                       "vnd": round(ct.spent_vnd() - before, 1),
                       "tools": [c.get("name") or c.get("tool") for c in calls],
                       "sku_hit": (sku in blob or _short_names()[sku].lower() in blob.lower()) if sku else None,
                       "must_hit": all(m in blob for m in must)}
                rows.append(row)
                print(f"[{n:2d}] {mode:7s} sku={row['sku_hit']} must={row['must_hit']} {ms} ms {row['vnd']} VND", flush=True)
    except BudgetExceeded as e:
        print("Chạm trần chi phí — dừng:", e)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Tổng {len(rows)} lượt, {ct.spent_vnd():.0f} VND → {a.out}")
    p.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
