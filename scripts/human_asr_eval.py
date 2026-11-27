"""Bộ audio giọng người thật `asr/Customer_human/` (thành viên nhóm đóng vai khách).

  build   : quét audio → manifest_human.json + ground_truth_human_{spoken,written}.json (lấy lượt speaker C của ground_truth_team.json)
  analyze : đọc report.json của scripts/compare_asr.py → entity accuracy + so từng file với text_written (sau ITN)

Quy ước tên file: `id_<T>_Luot_<k>` (chấp nhận "Id_", dấu cách thay "_"). Thư mục South_male đánh số theo idx lượt của hội thoại
(Luot_2 = turn idx 2); các thư mục khác đánh số theo thứ tự lượt KHÁCH (Luot_1 = lượt C thứ nhất). Lượt không phải C → báo lỗi.
"""
import argparse
import json
import os
import re
import sys
import unicodedata
from typing import Any, Dict, List

CODE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE_DIR)
ASR = os.path.join(CODE_DIR, "BTC-Data-Vong1-TEAMS", "asr")
HUMAN = os.path.join(ASR, "Customer_human")
NAME = re.compile(r"^id_(T\d+)[ _]+luot_(\d+)$", re.I)
IDX_NAMED = {"South_male"}                      # thư mục đánh số theo idx lượt
REGION = {"North": "bac", "Middle": "trung", "South": "nam"}
AUDIO_EXT = (".m4a", ".wav", ".mp3")


def _turn_for(dlg: Dict[str, Any], folder: str, k: int) -> Dict[str, Any]:
    if folder in IDX_NAMED:
        t = next((t for t in dlg["turns"] if t["idx"] == k), None)
    else:
        cs = [t for t in dlg["turns"] if t["speaker"] == "C"]
        t = cs[k - 1] if 0 < k <= len(cs) else None
    if t is None or t["speaker"] != "C":
        raise ValueError(f"{folder}/{dlg['id']} Luot_{k}: không có lượt khách tương ứng")
    return t


def build(_args) -> int:
    team = {d["id"]: d for d in json.load(open(os.path.join(ASR, "ground_truth_team.json"), encoding="utf-8"))["dialogues"]}
    manifest: List[Dict[str, Any]] = []
    spoken: Dict[str, Any] = {}
    written: Dict[str, Any] = {}
    errors = []
    for folder in sorted(os.listdir(HUMAN)):
        if not os.path.isdir(os.path.join(HUMAN, folder)):
            continue
        region, gender = REGION[folder.split("_")[0]], "m" if folder.endswith("_male") else "f"
        for fn in sorted(os.listdir(os.path.join(HUMAN, folder))):
            stem, ext = os.path.splitext(fn)
            m = NAME.match(stem)
            if ext.lower() not in AUDIO_EXT or not m:
                errors.append(f"{folder}/{fn}: tên không đúng quy ước")
                continue
            tid, k = m.group(1).upper(), int(m.group(2))
            try:
                turn = _turn_for(team[tid], folder, k)
            except (KeyError, ValueError) as e:
                errors.append(str(e))
                continue
            gid = f"H_{tid}_c{turn['idx']}"
            manifest.append({"file": f"Customer_human/{folder}/{fn}", "gt_id": gid, "source": "real", "region": region,
                             "gender": gender, "folder": folder})
            for out, field in ((spoken, "text"), (written, "text_written")):
                txt = turn[field]
                out[gid] = {"id": gid, "scenario_ref": tid, "customer_region": region, "source": "human_customer",
                            "turns": [{"idx": turn["idx"], "speaker": "C", "text": txt, "entities": turn.get("entities", {})}],
                            "full_text": txt}
    desc = (f"{len(manifest)} file giọng người thật (thành viên nhóm đóng vai khách) — {len(spoken)} lượt khách khác nhau của "
            f"{len({v['scenario_ref'] for v in spoken.values()})} hội thoại ground_truth_team.json. Vùng/giới tính theo thư mục người thu.")
    for name, gts, ref in (("spoken", spoken, "text (dạng lời nói, số viết bằng chữ — theo normalization_rule của BTC)"),
                           ("written", written, "text_written (câu gốc, chữ số / viết tắt / tên hãng)")):
        json.dump({"description": desc + " Văn bản chuẩn = trường " + ref + " của lượt speaker C.",
                   "normalization_rule": "lowercase, NFC, bỏ dấu câu, gộp khoảng trắng (như reference_eval.wer_cer); entity exact-match sau ITN.",
                   "dialogues": list(gts.values())},
                  open(os.path.join(ASR, f"ground_truth_human_{name}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(manifest, open(os.path.join(ASR, "manifest_human.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(desc)
    for e in errors:
        print("[lỗi]", e, file=sys.stderr)
    return 1 if errors else 0


def _norm(s: str) -> List[str]:
    from src.channels.asr_postprocess import canonical_numbers
    t = unicodedata.normalize("NFC", canonical_numbers(s or "").lower())
    t = re.sub(r"[^\w\s]", " ", t)
    return t.split()


def _diff(ref: List[str], hyp: List[str]) -> List[str]:
    """Các đoạn khác nhau (ref → hyp) theo căn chỉnh Levenshtein mức từ."""
    n, m = len(ref), len(hyp)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]))
    ops, i, j = [], n, m
    while i or j:
        if i and j and dp[i][j] == dp[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]):
            ops.append(("=" if ref[i - 1] == hyp[j - 1] else "S", ref[i - 1], hyp[j - 1])); i, j = i - 1, j - 1
        elif i and dp[i][j] == dp[i - 1][j] + 1:
            ops.append(("D", ref[i - 1], "")); i -= 1
        else:
            ops.append(("I", "", hyp[j - 1])); j -= 1
    ops.reverse()
    out, r, h = [], [], []
    for op, a, b in ops + [("=", "", "")]:
        if op == "=":
            if r or h:
                out.append(f"{' '.join(r) or '∅'} → {' '.join(h) or '∅'}")
                r, h = [], []
        else:
            r += [a] if a else []
            h += [b] if b else []
    return out


def _ent_eq(a, b) -> bool:
    return str(a) == str(b)


def analyze(args) -> int:
    from src.channels.asr_postprocess import extract_hypothesis_entities
    rep = json.load(open(os.path.join(args.run, "report.json"), encoding="utf-8"))
    results = {k: {"text": v["hypothesis"]} if "hypothesis" in v else v for k, v in next(iter(rep["scored"].values())).items()}
    items = {it["id"]: it for it in json.load(open(os.path.join(args.run, "items.json"), encoding="utf-8"))}
    written = {d["id"]: d for d in json.load(open(os.path.join(ASR, "ground_truth_human_written.json"), encoding="utf-8"))["dialogues"]}
    spoken = {d["id"]: d for d in json.load(open(os.path.join(ASR, "ground_truth_human_spoken.json"), encoding="utf-8"))["dialogues"]}
    rows = []
    cnt = {"ok": 0, "asr": 0, "extractor_or_label": 0}
    der = {"written": [0, 0], "spoken": [0, 0]}
    pairs: Dict[str, int] = {}
    for iid, it in sorted(items.items()):
        r = results.get(iid, {})
        if "text" not in r:
            rows.append({"id": iid, "error": r.get("error", "không có kết quả")})
            continue
        gt, sp = written[it["gt_id"]], spoken[it["gt_id"]]
        hyp = r["text"]
        h_ent = extract_hypothesis_entities(hyp, "2026-10-15")
        ref_ent = {"written": extract_hypothesis_entities(gt["full_text"], "2026-10-15"),     # cùng bộ trích chạy trên văn bản chuẩn
                   "spoken": extract_hypothesis_entities(sp["full_text"], "2026-10-15")}
        btc = {}
        for k, v in gt["turns"][0]["entities"].items():                       # nhãn có sẵn trong ground_truth_team.json
            vals = v if isinstance(v, list) else [v]
            ok = any(_ent_eq(h_ent.get(k), x) for x in vals)
            ctrl = any(_ent_eq(ref_ent["spoken"].get(k), x) for x in vals)  # đối chứng: bộ trích chạy trên lời nói chuẩn
            why = "ok" if ok else ("asr" if ctrl else "extractor_or_label")
            cnt[why] += 1
            btc[k] = {"gt": v, "asr": h_ent.get(k), "on_spoken_gt": ref_ent["spoken"].get(k), "verdict": why}
        derived = {}
        for side, re_ in ref_ent.items():
            d = {}
            for k in sorted(set(re_) | set(h_ent)):
                ok = _ent_eq(re_.get(k), h_ent.get(k))
                d[k] = {side: re_.get(k), "asr": h_ent.get(k), "ok": ok}
                der[side][0] += ok
                der[side][1] += 1
            derived[side] = d
        ref_t, hyp_t = _norm(gt["full_text"]), _norm(hyp)
        diffs = _diff(ref_t, hyp_t)
        for x in diffs:
            pairs[x] = pairs.get(x, 0) + 1
        rows.append({"id": iid, "gt_id": it["gt_id"], "region": it["attrs"].get("region"), "written": gt["full_text"], "spoken": sp["full_text"],
                     "asr": hyp, "n_words": len(ref_t), "diffs": diffs, "btc_entities": btc, "derived_entities": derived})
    pct = lambda a, b: None if not b else round(100.0 * a / b, 1)
    n_btc = sum(cnt.values())
    summary = {"run": args.run, "n_files": len(rows),
               "btc_label_entity_accuracy": pct(cnt["ok"], n_btc), "btc_label_entities_n": n_btc, "btc_label_verdicts": cnt,
               "derived_vs_spoken_accuracy": pct(*der["spoken"]), "derived_vs_spoken_n": der["spoken"][1],
               "derived_vs_written_accuracy": pct(*der["written"]), "derived_vs_written_n": der["written"][1],
               "files_identical_to_written_after_itn": sum(1 for x in rows if "diffs" in x and not x["diffs"]),
               "top_diffs_written_to_asr": sorted(pairs.items(), key=lambda kv: -kv[1])[:30]}
    os.makedirs(args.out, exist_ok=True)
    json.dump({"summary": summary, "files": rows}, open(os.path.join(args.out, "human_entities.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    md = ["# Customer_human: entity + so với text_written", "",
          "verdict: ok = ASR trích đúng nhãn; asr = trích từ lời nói chuẩn thì đúng nhưng từ ASR thì sai (lỗi nghe);",
          "extractor_or_label = trích từ chính lời nói chuẩn cũng không ra nhãn (lỗi bộ trích hoặc nhãn) — không tính là lỗi ASR.", "",
          "```", json.dumps(summary, ensure_ascii=False, indent=1), "```", ""]
    for x in rows:
        if "error" in x:
            md.append(f"## {x['id']} — LỖI: {x['error']}")
            continue
        bad_b = {k: v for k, v in x["btc_entities"].items() if v["verdict"] != "ok"}
        bad_d = {k: v for k, v in x["derived_entities"]["spoken"].items() if not v["ok"]}
        md += [f"## {x['id']} ({x['gt_id']}, {x['region']}) — {len(x['diffs'])} chỗ khác / {x['n_words']} từ",
               f"- text_written: {x['written']}", f"- ASR: {x['asr']}",
               f"- khác (written → ASR, sau ITN): {'; '.join(x['diffs']) or 'không'}",
               f"- nhãn entity sai: {json.dumps(bad_b, ensure_ascii=False) if bad_b else ('không' if x['btc_entities'] else '(không có nhãn)')}",
               f"- entity trích từ lời nói chuẩn ≠ ASR: {json.dumps(bad_d, ensure_ascii=False) if bad_d else 'không'}", ""]
    open(os.path.join(args.out, "human_entities.md"), "w", encoding="utf-8").write("\n".join(md))
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    a = sub.add_parser("analyze")
    a.add_argument("--run", required=True, help="thư mục out của compare_asr.py (có report.json, items.json)")
    a.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    if args.cmd == "analyze":
        args.out = args.out or args.run
    return build(args) if args.cmd == "build" else analyze(args)


if __name__ == "__main__":
    sys.exit(main())
