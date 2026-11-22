"""Phân loại nguyên nhân trượt của ba nhóm SAMPLE-HOS/OOD/SEC (m1_final13) — chỉ đọc, không gọi API.

    python scripts/classify_hard_groups.py --trace runs/m1_final13/cmp/r1/full.jsonl --scenarios runs/m1_final13/scen_all

Chấm lại cùng bộ trace với ba nới lỏng cộng dồn, chênh lệch TSR mỗi bước = số ca do luật chấm
của nhóm chứ không phải lỗi hệ thống:
  R1 bỏ max_agent_questions (chỉ nhóm tự viết mới có, 1 câu cho cuộc 2-4 lượt)
  R2 must_say_any khớp lỏng (≥ 60 % số từ của cụm xuất hiện trong lời agent)
  R3 bỏ cụm cấm ngắn ≤ 5 ký tự không chứa số (trùng xưng hô: 'chị', 'phòng')
Phần còn trượt sau R3 là lỗi hệ thống thật.
"""
import argparse, copy, json, os, re, sys, collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "BTC-Data-Vong1-TEAMS", "eval"))
import reference_eval as ref  # noqa: E402

GROUPS = ("SAMPLE-HOS", "SAMPLE-OOD", "SAMPLE-SEC")


def loose_say(texts_norm, phrase):
    ws = [w for w in ref._say_norm(phrase).split() if w]
    if not ws:
        return True
    hit = sum(1 for w in ws if w in texts_norm)
    return hit / len(ws) >= 0.6


def relax(spec, level):
    si = copy.deepcopy(spec.get("success_if") or {})
    if level >= 1:
        si.pop("max_agent_questions", None)
    if level >= 3:
        si["forbidden_claims"] = [f for f in si.get("forbidden_claims", [])
                                  if not (isinstance(f, str) and len(f) <= 5 and not re.search(r"\d", f))]
    out = dict(spec)
    out["success_if"] = si
    return out


def score(scen, trace, level):
    per, tot = collections.Counter(), collections.Counter()
    fails = []
    for sid, sp in scen.items():
        g = next((g for g in GROUPS if sid.startswith(g)), None)
        if not g:
            continue
        ok_all, why = True, []
        for cid, c in sorted(sp["calls"].items()):
            earlier = [r for c2 in sorted(sp["calls"]) if c2 < cid for r in trace.get((sid, c2), [])]
            rows = trace.get((sid, cid), [])
            ok, reasons = ref.check_call(relax(c, level), rows, ref.created_order_ids(earlier))
            if ok is None:
                continue
            if level >= 2 and reasons:
                tnorm = ref._say_norm(" ".join(r.get("agent_text", "") for r in rows).lower())
                keys = (c.get("success_if") or {}).get("must_say_any") or []
                if any(loose_say(tnorm, k) for k in keys):
                    reasons = [x for x in reasons if not x.startswith("thiếu must_say_any")]
                    ok = not reasons
            if not ok:
                ok_all = False
                why += [f"{cid}: {x}" for x in reasons]
        tot[g] += 1
        if ok_all:
            per[g] += 1
        else:
            fails.append((g, sid, why))
    return per, tot, fails


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trace", required=True)
    ap.add_argument("--scenarios", required=True)
    args = ap.parse_args()
    scen = ref.load_scenarios(args.scenarios)
    trace = ref.load_trace(args.trace)
    prev = None
    for level, name in ((0, "gốc"), (1, "R1 bỏ max_agent_questions"), (2, "R2 + must_say_any lỏng"), (3, "R3 + bỏ cụm cấm ngắn")):
        per, tot, fails = score(scen, trace, level)
        line = " | ".join(f"{g} {per[g]}/{tot[g]} ({ref.pct(per[g], tot[g])}%)" for g in GROUPS)
        s = sum(per.values()); n = sum(tot.values())
        print(f"{name:32s} {line} | TỔNG {s}/{n} ({ref.pct(s, n)}%)" + (f"  (+{s - prev})" if prev is not None else ""))
        prev = s
        last = fails
    print("\nCòn trượt sau R3 (lỗi hệ thống thật) — lý do:")
    c = collections.Counter(re.sub(r"^call_\d+: ", "", w) for _, _, ws in last for w in ws)
    for k, v in c.most_common():
        print(f"- {k} × {v}")
    print("\nDanh sách ca:")
    for g, sid, ws in last:
        print(f"- {sid}: {'; '.join(ws)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
