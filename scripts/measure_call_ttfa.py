"""Đo TTFA của cuộc gọi hotline với LLM THẬT (gọi API trả phí — chỉ chạy khi đã được duyệt chi phí).

    python scripts/measure_call_ttfa.py --max-cost-vnd 3000 --out runs/call_ttfa_<ngày>.json

Chạy trên BẢN SAO DB demo (không ghi vào data/team4shop.db), qua đúng API /api/call/* với pipeline, guardrail, TTS VieNeu thật.
ASR được thay bằng câu chữ cố định kiểu Gipformer (chặng ASR đo riêng ~0,1 s/câu 4 s) để mọi lần đo cùng đầu vào.
TTFA nội dung (từ lúc VAD báo ngừng nói) = ASR + Agent + TTS cụm đầu. Âm thanh đầu = min(nội dung, câu đệm phát ở 1,2 s).
"""
import argparse
import json
import os
import shutil
import statistics
import sys
import tempfile
import time
from unittest import mock

CODE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, CODE)
os.chdir(CODE)

ASR_MS = 100           # trung vị Gipformer đo 28/11 trên máy demo (đoạn 4 s)
FILLER_AT_MS = 1200
SPEC_WINDOW_MS = 500   # trang gọi: bản nháp lúc im 200 ms, VAD chốt lúc im 700 ms    # trang hotline phát câu đệm sau 1,2 s nếu chưa có nội dung

CALLS = [
    ("0984726714", None, ["GIÁ VẪN NHƯ HÔM TRƯỚC ĐÚNG KHÔNG EM", "CÒN HÀNG KHÔNG EM", "OK CHỊ LẤY GIAO VỀ ĐỊA CHỈ CŨ NHÉ", "CẢM ƠN EM"]),
    ("0911777001", "Chị Mai", ["TƯ VẤN MÁY LỌC KHÔNG KHÍ CHO PHÒNG HAI MƯƠI LĂM MÉT VUÔNG CÓ TRẺ NHỎ", "GIÁ DƯỚI NĂM TRIỆU THÌ CÓ MẪU NÀO",
                               "AI PUA Y CÓ KHUYẾN MÃI GÌ KHÔNG", "BẢO HÀNH BAO LÂU EM"]),
    ("0911777002", "Anh Nam", ["GIÀY CHẠY BỘ RAN LAI MỘT SAI BỐN MƯƠI HAI CÒN KHÔNG", "CÓ MÀU ĐEN KHÔNG EM", "ĐỔI TRẢ THẾ NÀO",
                               "PHÍ SHIP BAO NHIÊU"]),
    ("0911777003", "Chị Thu", ["MÁY LỌC NƯỚC KA RÔ PHI CHÍN LÕI GIÁ BAO NHIÊU", "CÓ LẮP ĐẶT TẠI NHÀ KHÔNG", "BÊN KIA BÁN RẺ HƠN HAI TRĂM NGHÌN",
                               "THÔI ĐỂ CHỊ HỎI CHỒNG ĐÃ"]),
    ("0911777004", "Anh Hùng", ["QUẠT THÁP SAO MI CÒN HÀNG KHÔNG", "SO VỚI QUẠT ĐỨNG SEN KÔ THÌ SAO", "CHO ANH GẶP NHÂN VIÊN"]),
    # 28/11 bổ sung để đủ ≥ 60 lượt cho p95 (nhiều lượt phải tra chính sách / giá / kho — đúng loại lượt làm đuôi p95)
    ("0911777005", "Chị Lan", ["MÁY HÚT SỮA ĐIỆN ĐÔI GIÁ BAO NHIÊU EM", "PHỄU CÓ MẤY CỠ", "MUA RỒI KHÔNG VỪA THÌ ĐỔI ĐƯỢC KHÔNG",
                               "CÓ KHUYẾN MÃI GÌ KHÔNG", "BẢO HÀNH MẤY THÁNG", "ĐỂ CHỊ SUY NGHĨ THÊM"]),
    ("0911777006", "Anh Tuấn", ["MÁY LỌC KHÔNG KHÍ CHO PHÒNG BA MƯƠI MÉT VUÔNG", "NHÀ ANH CÓ NGƯỜI BỊ HEN THÌ MẪU NÀO TỐT", "CÒN HÀNG KHÔNG EM",
                                "GIAO VỀ ĐÀ NẴNG MẤT MẤY NGÀY", "PHÍ SHIP BAO NHIÊU", "THANH TOÁN KHI NHẬN HÀNG ĐƯỢC KHÔNG"]),
    ("0911777007", "Chị Hằng", ["MÁY MỚI MUA MƯỜI HAI NGÀY TỰ NHIÊN KHÔNG LÊN NGUỒN", "VẬY CHỊ ĐƯỢC ĐỔI MỚI KHÔNG", "PHẢI MANG RA CỬA HÀNG HẢ EM",
                                "CÓ MẤT PHÍ GÌ KHÔNG"]),
    ("0911777008", "Anh Đức", ["GIÀY SNEAKER URBAN CLASSIC SIZE BỐN MƯƠI CÒN KHÔNG", "MÀU TRẮNG THÌ SAO", "GIÁ BAO NHIÊU EM",
                               "ĐI THỬ KHÔNG VỪA THÌ ĐỔI SIZE ĐƯỢC KHÔNG", "OK ANH LẤY MỘT ĐÔI"]),
    ("0911777009", "Chị Ngọc", ["EM ƠI QUẠT ĐỨNG SEN KÔ CÓ MẤY MÀU", "CHẠY CÓ ỒN KHÔNG", "TỐN ĐIỆN KHÔNG EM", "CÓ TRẢ GÓP KHÔNG",
                                "BÊN KIA BÁN RẺ HƠN NĂM MƯƠI NGHÌN", "THÔI ĐỂ CHỊ XEM LẠI"]),
    ("0911777010", "Anh Phong", ["MÁY LỌC NƯỚC RO MƯỜI LÕI KHÁC GÌ CHÍN LÕI", "LÕI LỌC BAO LÂU PHẢI THAY", "THAY LÕI HẾT BAO NHIÊU TIỀN",
                                 "CÓ LẮP TẬN NHÀ Ở HÀ NỘI KHÔNG", "ĐỂ ANH BÀN VỚI VỢ ĐÃ"]),
    ("0911777011", "Chị Vy", ["BÌNH SỮA CHO BÉ SÁU THÁNG LOẠI NÀO TỐT", "MUA HAI CÁI CÓ GIẢM GIÁ KHÔNG", "CÓ MIỄN PHÍ SHIP KHÔNG",
                              "HÀNG CÓ CHÍNH HÃNG KHÔNG EM", "CHỊ MUỐN NÓI CHUYỆN VỚI NGƯỜI THẬT"]),
    ("0911777012", "Anh Long", ["ĐƠN HÔM TRƯỚC CỦA ANH GIAO TỚI ĐÂU RỒI", "SAO LÂU VẬY EM", "ANH MUỐN ĐỔI ĐỊA CHỈ GIAO ĐƯỢC KHÔNG",
                                "THÔI ĐƯỢC CẢM ƠN EM"]),
    # 28/11 bổ sung lần 2: BTC đòi ≥ 100 lượt + bỏ 3 lượt đầu (eval/huong-dan-do-latency.md)
    ("0911777014", "Anh Minh", ["MÁY LỌC KHÔNG KHÍ AI PUA X GIÁ BAO NHIÊU", "CÓ LỌC ĐƯỢC BỤI MỊN KHÔNG", "PHÒNG MƯỜI LĂM MÉT VUÔNG DÙNG ĐƯỢC KHÔNG",
                                "THAY MÀNG LỌC BAO LÂU MỘT LẦN", "ĐỂ ANH CÂN NHẮC"]),
    ("0911777015", "Chị Hương", ["GHẾ ĂN DẶM CHO BÉ CÓ LOẠI NÀO", "BÉ CHÍN THÁNG NGỒI ĐƯỢC CHƯA EM", "CÓ GẤP GỌN ĐƯỢC KHÔNG", "GIÁ BAO NHIÊU",
                                 "GIAO VỀ CẦN THƠ ĐƯỢC KHÔNG"]),
    ("0911777016", "Anh Khánh", ["QUẠT ĐỨNG SEN KÔ CÒN HÀNG KHÔNG", "CÓ ĐIỀU KHIỂN TỪ XA KHÔNG", "BẢO HÀNH MẤY THÁNG EM", "MUA HAI CÁI CÓ GIẢM KHÔNG",
                                 "OK ĐỂ ANH HỎI LẠI SAU"]),
    ("0911777017", "Chị Yến", ["CHO CHỊ HỎI ĐƠN HÀNG GIAO CHẬM QUÁ", "BAO GIỜ THÌ TỚI EM", "NẾU HÀNG BỊ LỖI THÌ SAO", "CHỊ CÓ ĐƯỢC HOÀN TIỀN KHÔNG",
                               "THÔI CẢM ƠN EM"]),
    ("0911777018", "Anh Sơn", ["GIÀY CHẠY BỘ RAN LAI SIZE BỐN MƯƠI BA CÒN KHÔNG", "CÓ MÀU XÁM KHÔNG", "ĐẾ CÓ ÊM KHÔNG EM", "GIÁ CÓ GIẢM GÌ KHÔNG",
                               "ĐỂ ANH XEM THÊM"]),
    ("0911777019", "Chị Thảo", ["MÁY LỌC NƯỚC CÓ NƯỚC NÓNG KHÔNG", "LẮP ĐẶT CÓ MẤT PHÍ KHÔNG", "BẢO TRÌ ĐỊNH KỲ THẾ NÀO", "CÓ TRẢ GÓP KHÔNG EM",
                                "CHỊ SUY NGHĨ ĐÃ NHÉ"]),
    ("0911777020", "Anh Bình", ["ANH MUỐN TƯ VẤN QUÀ CHO VỢ MỚI SINH", "MÁY HÚT SỮA LOẠI NÀO DỄ DÙNG", "CÓ KÈM TÚI TRỮ SỮA KHÔNG", "GIÁ KHOẢNG BAO NHIÊU",
                                "ĐƯỢC RỒI ĐỂ ANH BÀN VỚI VỢ"]),
    ("0911777021", "Chị Mai Anh", ["EM ƠI CHỊ MUỐN ĐỔI MÀU ĐƠN HÔM QUA", "ĐỔI CÓ MẤT PHÍ KHÔNG", "MẤY NGÀY THÌ NHẬN ĐƯỢC HÀNG MỚI", "CHỊ CẢM ƠN"]),
    ("0911777013", "Chị Trang", ["CHO CHỊ HỎI CHÍNH SÁCH ĐỔI TRẢ", "HÀNG ĐÃ BÓC TEM CÓ ĐỔI ĐƯỢC KHÔNG", "BAO NHIÊU NGÀY THÌ HẾT HẠN ĐỔI",
                                 "HOÀN TIỀN MẤT BAO LÂU"]),
]


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-cost-vnd", type=float, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--interleave", action="store_true",
                    help="đo xen kẽ: lượt chẵn/lẻ bật/tắt chạy trước (đảo thứ tự theo cuộc gọi) để hai bên cùng điều kiện API")
    ap.add_argument("--speculate", action="store_true",
                    help="bước A: gửi bản nháp lúc khách vừa im 200 ms, chốt sau SPEC_WINDOW_MS (VAD 700 ms); mọi bản nháp đều khớp (lạc quan: không đo ca khách nói tiếp)")
    ap.add_argument("--no-memory", action="store_true",
                    help="baseline_no_memory: xóa 4 bảng bộ nhớ trong BẢN SAO DB (mỗi cuộc một SĐT riêng nên không có bộ nhớ rò giữa các cuộc)")
    a = ap.parse_args(argv)

    tmp = tempfile.mkdtemp(prefix="ttfa_")
    db = os.path.join(tmp, "team4shop.db")
    from scripts.backup_db import backup
    shutil.copy2(backup("data/team4shop.db", tmp, keep=1), db)       # bản sao nhất quán, DB thật không bị ghi
    if a.no_memory:
        import sqlite3
        with sqlite3.connect(db) as con:
            for t in ("customer_profiles", "episodic_records", "working_sessions", "identity_links"):
                con.execute(f"DELETE FROM {t}")
    assert len({phone for phone, _, _ in CALLS}) == len(CALLS), "--no-memory cần mỗi cuộc một SĐT"
    os.environ["HARNESS_DB_PATH"] = db
    trace_path = os.path.join(tmp, "trace.jsonl")
    os.environ["API_TRACE_FILE"] = trace_path        # trace pipeline của chính lần đo (ttft/total) — ghép ttfa_ms để chấm bằng reference_eval
    os.environ["API_MAX_COST_VND"] = str(a.max_cost_vnd)

    from fastapi.testclient import TestClient
    import api.app as A

    rows = []
    with TestClient(A.create_app()) as c:
        p = c.app.state.pipeline
        if not p.llm_client.available:
            print("Không có OPENAI_API_KEY → không đo LLM thật.")
            return 2
        from src.channels import tts
        tts.is_available()
        spent0 = p.llm_client.cost_tracker.spent_vnd()
        for ci, (phone, name, turns) in enumerate(CALLS):
            start = c.post("/api/call/start", json={"phone": phone, "name": name}).json()
            cid = start["conversation_id"]
            for text in turns:
                with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                        mock.patch("src.channels.offline_asr.transcribe_audio", return_value=text):
                    data = {}
                    spec_on = ((len(rows) + ci) % 2 == 0) if a.interleave else a.speculate
                    if spec_on:
                        d = c.post(f"/api/call/{cid}/speculate", files={"file": ("s.wav", b"x" * 4000, "audio/wav")}).json()
                        time.sleep(SPEC_WINDOW_MS / 1000)
                        data = {"draft_id": d["draft_id"]} if d.get("draft_id") else {}
                    t = time.perf_counter()
                    r = c.post(f"/api/call/{cid}/turn_stream", files={"file": ("t.wav", b"x" * 4000, "audio/wav")}, data=data)
                    wall = (time.perf_counter() - t) * 1000
                ev = [json.loads(l) for l in r.text.splitlines() if l.strip()]
                agent = next((e for e in ev if e["stage"] == "agent"), {})
                first = next((e for e in ev if e["stage"] == "audio" and not e.get("ack")), {})     # cụm NỘI DUNG đầu tiên
                ack = next((e for e in ev if e["stage"] == "audio" and e.get("ack")), None)
                err = next((e["detail"] for e in ev if e["stage"] == "error"), None)
                if r.status_code != 200 or err:
                    rows.append({"phone": phone, "text": text, "error": err or r.text[:200]})
                    if "Budget" in str(err) or r.status_code == 402:
                        break
                    continue
                # at_ms: lúc cụm đầu (đã tổng hợp xong) sẵn sàng, tính từ lúc Agent bắt đầu — có đọc sớm thì sớm hơn agent_ms + tts_ms
                done = next((e for e in ev if e["stage"] == "done"), {})
                ttfa_btc = ASR_MS + done["ttfa_ms"] if done.get("ttfa_ms") is not None else None   # BTC: VAD end-of-speech → byte audio đầu tiên backend phát
                content = ASR_MS + (first["at_ms"] if "at_ms" in first else agent.get("agent_ms", 0) + first.get("tts_ms", 0))
                rows.append({"phone": phone, "text": text, "agent_ms": agent.get("agent_ms"), "tts_first_ms": first.get("tts_ms"),
                             "tts_backend": first.get("tts_backend"), "first_chunk": first.get("text"), "early": bool(first.get("early")), "spec_on": spec_on, "speculative": agent.get("speculative"), "spec_head_ms": agent.get("spec_head_ms"),
                             "early_mismatch": agent.get("early_mismatch"), "answer": agent.get("answer"),
                             "content_ttfa_ms": content, "ttfa_btc_ms": ttfa_btc, "ack_ms": ASR_MS + ack["at_ms"] if ack else None,
                             "first_audio_ms": min([content, FILLER_AT_MS] + ([ASR_MS + ack["at_ms"]] if ack else [])), "wall_ms": round(wall)})
            c.post(f"/api/call/{cid}/end")
        spent = p.llm_client.cost_tracker.spent_vnd() - spent0

    ok = [r for r in rows if "error" not in r]
    def stat(k):
        xs = [r[k] for r in ok]
        return {"p50": statistics.median(xs), "p95": pct(xs, 0.95), "max": max(xs)} if xs else None
    summary = {
        "turns": len(rows), "ok": len(ok), "errors": len(rows) - len(ok), "cost_vnd": round(spent, 1),
        "agent_ms": stat("agent_ms"), "tts_first_ms": stat("tts_first_ms"), "content_ttfa_ms": stat("content_ttfa_ms"),
        "first_audio_ms": stat("first_audio_ms"),
        "content_ttfa_le_2500": sum(r["content_ttfa_ms"] <= 2500 for r in ok), "asr_ms_assumed": ASR_MS,
        "early_turns": sum(r["early"] for r in ok), "speculative_turns": sum(bool(r.get("speculative")) for r in ok), "early_mismatch": sum(bool(r["early_mismatch"]) for r in ok),
        "model": getattr(p.llm_client, "model", None),
    }
    if a.interleave:                     # cùng lần chạy, cùng điều kiện API: so hai nhóm
        for flag in (True, False):
            sub = [r for r in ok if r.get("spec_on") is flag]
            xs = [r["content_ttfa_ms"] for r in sub]
            summary["spec_on" if flag else "spec_off"] = {"n": len(sub), "content_p50": statistics.median(xs) if xs else None,
                                                          "content_p95": pct(xs, 0.95), "le_2500": sum(x <= 2500 for x in xs),
                                                          "agent_p50": statistics.median([r["agent_ms"] for r in sub]) if sub else None}
    # Chấm TTFA đúng quy tắc BTC: trace (ttft/total của pipeline + ttfa_ms), bỏ 3 lượt đầu (warm-up), p95 theo reference_eval.py
    import collections
    sys.path.insert(0, os.path.join(CODE, "BTC-Data-Vong1-TEAMS", "eval"))
    import reference_eval as ref
    prow = [json.loads(l) for l in open(trace_path, encoding="utf-8") if l.strip()] if os.path.exists(trace_path) else []
    btc = []
    if len(prow) == len(rows) and not any("error" in r for r in rows):
        for i, (r, t) in enumerate(zip(rows, prow)):
            btc.append({**t, "scenario_id": f"CALL-{r['phone']}", "call": "call_1", "turn": i + 1,
                        "latency": {**(t.get("latency") or {}), "ttfa_ms": r["ttfa_btc_ms"]}})
    else:
        print("Không ghép được trace pipeline với lượt đo:", len(prow), "/", len(rows))
    kept = btc[3:]
    by = collections.defaultdict(list)
    for x in kept:
        by[(x["scenario_id"], f"t{x['turn']}")].append(x)
    summary["btc_reference_eval_latency"] = ref.latency(by) if kept else None
    summary["btc_turns_kept"] = len(kept)
    summary["btc_ttfa_le_2500"] = sum((x["latency"]["ttfa_ms"] or 10**9) <= 2500 for x in kept)
    with open(os.path.splitext(a.out)[0] + "_trace.jsonl", "w", encoding="utf-8") as fh:
        for x in btc:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump({"summary": summary, "turns": rows}, fh, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))
    if os.path.exists(trace_path):               # giữ trace pipeline gốc để chấm lại nếu cần
        shutil.copy2(trace_path, os.path.splitext(a.out)[0] + "_pipeline_trace.jsonl")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
