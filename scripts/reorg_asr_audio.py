"""Dọn và đổi tên bộ audio ASR về 3 thư mục + 1 manifest. Chạy lại nhiều lần không hỏng (idempotent).

    python scripts/reorg_asr_audio.py            # chỉ in dự định, KHÔNG sửa gì
    python scripts/reorg_asr_audio.py --apply    # thực sự di chuyển

Trước:  asr/{D0x.wav, audio/*.wav (trùng), audio_khong_nhieu/*.wav, audio_co_nhieu/*.wav} — tên dài, lẫn nhiễu/sạch, 49 file trùng byte.
Sau:    asr/clean/<id>.wav            1 bản sạch cho mỗi hội thoại (tên = đúng mã hội thoại, để compare_asr tự tìm)
        asr/noisy/<id>__<nhãn>.wav    bản có nhiễu: street | dual | weak_signal
        asr/extra/<id>__<nhãn>.wav    bản xử lý khác: boost (tăng âm), combined (nối 2 hội thoại)
        asr/segments/<id>.segments.json
        asr/manifest.json             giọng agent/khách, miền, giới, nhiễu, thời lượng, sha256, có đáp án hay không

Thông tin giọng/miền KHÔNG mất: nó rời khỏi tên file và vào manifest.
Hai nhóm file trùng byte mang 3 nhãn khác nhau (T01_boost = T01_noisy = T01_street_noisy; T02 tương tự) bị XÓA:
không thể biết nhãn nào đúng, và T01/T02 đã có đủ bản street/dual/weak_signal đặt tên đúng.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ASR = os.path.join(os.path.dirname(HERE), "BTC-Data-Vong1-TEAMS", "asr")
TEAM_GT = os.path.join(ASR, "ground_truth_team.json")      # đáp án 45 hội thoại T của nhóm (trước nằm lẫn trong asr/audio/)
VOICES = re.compile(r"_A-(?P<a>[A-Za-z]+)-(?P<ar>Bac|Trung|Nam)(?P<ag>Nu|Nam)((?:_C\d?-[A-Za-z]+-(?:Bac|Trung|Nam)(?:Nu|Nam))+)")
ONE_C = re.compile(r"_C(\d?)-([A-Za-z]+)-(Bac|Trung|Nam)(Nu|Nam)")
NOISE = ("street", "dual", "weak_signal")
EXTRA = ("clean_boost", "boost", "combined")
REGION = {"Bac": "bac", "Trung": "trung", "Nam": "nam"}
GENDER = {"Nu": "f", "Nam": "m"}


def sha(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def duration(p: str) -> float:
    with wave.open(p) as w:
        return round(w.getnframes() / w.getframerate(), 2)


def parse(name: str) -> dict:
    """Tách tên file cũ thành {id, nhãn xử lý, giọng}. Nhãn None = bản sạch nguyên bản."""
    stem = name[:-4]
    voices = {}
    m = VOICES.search(stem)
    if m:
        voices["agent"] = {"voice": m.group("a"), "region": REGION[m.group("ar")], "gender": GENDER[m.group("ag")]}
        voices["customer"] = [{"call": int(c or 1), "voice": v, "region": REGION[r], "gender": GENDER[g]}
                              for c, v, r, g in ONE_C.findall(m.group(4))]
        stem = stem[:m.start()] + stem[m.end():]
    if "__" in stem:                               # tên đã theo cấu trúc mới
        sid, _, lab = stem.rpartition("__")
        return {"id": sid, "label": lab, "voices": voices}
    label = None
    for tag in EXTRA + NOISE:                      # clean_boost trước boost: khớp dài trước
        for suffix in (f"_{tag}_noisy", f"_{tag}"):
            if stem.endswith(suffix):
                label = "boost" if tag in ("boost", "clean_boost") else tag
                stem = stem[: -len(suffix)]
                break
        if label:
            break
    if stem.endswith("_noisy"):                    # chỉ có "_noisy", không rõ loại
        label, stem = "unknown", stem[: -len("_noisy")]
    return {"id": stem, "label": label, "voices": voices}


def plan() -> tuple[list, list, dict]:
    """(danh sách (nguồn, đích), danh sách file xóa, manifest theo đích)."""
    by_sha, moves, drop, man = {}, [], [], {}
    prev = {}                                      # manifest lần trước: tên mới không còn mang tên giọng, phải giữ lại từ đây
    mpath = os.path.join(ASR, "manifest.json")
    if os.path.isfile(mpath):
        prev = {r["file"]: r for r in json.load(open(mpath, encoding="utf-8")).get("files", [])}
    sources = [("", ASR), ("clean", os.path.join(ASR, "clean")), ("noisy", os.path.join(ASR, "noisy")), ("extra", os.path.join(ASR, "extra")),
               ("audio_khong_nhieu", os.path.join(ASR, "audio_khong_nhieu")),
               ("audio_co_nhieu", os.path.join(ASR, "audio_co_nhieu")), ("audio", os.path.join(ASR, "audio"))]
    files = [(tag, d, n) for tag, d in sources for n in sorted(os.listdir(d) if os.path.isdir(d) else []) if n.endswith(".wav")]
    digests = {(d, n): sha(os.path.join(d, n)) for _, d, n in files}
    labels = {}
    for _, d, n in files:                          # cùng nội dung mà nhiều nhãn xử lý khác nhau => không tin được nhãn nào
        labels.setdefault(digests[(d, n)], set()).add(parse(n)["label"])
    for tag, d, name in files:                     # thứ tự thư mục quyết định bản nào được giữ khi trùng byte
            src = os.path.join(d, name)
            p = parse(name)
            digest = digests[(d, name)]
            if len(labels[digest]) > 1:
                drop.append((src, f"cùng nội dung nhưng {len(labels[digest])} nhãn khác nhau: {sorted(str(x) for x in labels[digest])}"))
                continue
            if digest in by_sha:                   # trùng byte với file đã giữ
                drop.append((src, f"trùng {by_sha[digest]}"))
                continue
            by_sha[digest] = name
            sub = "clean" if p["label"] is None else ("extra" if p["label"] in ("boost", "combined") else "noisy")
            if p["label"] == "unknown":             # nhãn nhiễu không tin được (xem docstring)
                drop.append((src, "nhãn nhiễu không xác định"))
                continue
            dest = os.path.join(ASR, sub, p["id"] + (f"__{p['label']}.wav" if p["label"] else ".wav"))
            if dest in man:
                drop.append((src, f"đã có {os.path.basename(dest)}"))
                continue
            moves.append((src, dest))
            man[dest] = {"id": p["id"], "file": f"{sub}/{os.path.basename(dest)}", "group": re.sub(r"[-_]?\d+$", "", p["id"]) or p["id"],
                         "voices_from_prev": False,
                         "noise": p["label"] if sub == "noisy" else None, "processing": p["label"], "noisy": sub == "noisy",
                         "duration_s": duration(src), "sha256_16": digest, "voices": p["voices"], "source_dir": tag or "asr/"}
            old = prev.get(man[dest]["file"])
            if old and not p["voices"] and old.get("voices"):
                man[dest]["voices"] = old["voices"]
                man[dest]["voices_from_prev"] = True
    return moves, drop, man


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="thực sự di chuyển/xóa (mặc định chỉ in dự định)")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    moves, drop, man = plan()

    gts = {}
    for path, who in ((os.path.join(ASR, "ground_truth.json"), "btc"), (TEAM_GT, "team"), (os.path.join(ASR, "audio", "ground_truth.json"), "team"),
                      (os.path.join(ASR, "khong_nhieu", "all_117_transcripts.json"), "team"),
                      (os.path.join(ASR, "khong_nhieu", "all_30_ood_transcripts.json"), "team")):
        if os.path.isfile(path):
            for d in json.load(open(path, encoding="utf-8"))["dialogues"]:
                voices = {}
                if d.get("agent_voice") or d.get("customer_voice"):
                    voices = {"agent": {"voice": d.get("agent_voice"), "region": d.get("agent_region"), "gender": d.get("agent_gender")},
                              "customer": [{"call": 1, "voice": d.get("customer_voice"), "region": d.get("customer_region"), "gender": d.get("customer_gender")}]}
                gts[d["id"]] = {"gt_source": who, "gt_region": d.get("customer_region"), "n_turns": d.get("n_turns"), "gt_voices": voices}
    for m in man.values():
        m.update(gts.get(m["id"], {"gt_source": None}))
        m.pop("voices_from_prev", None)
        m["region"] = (m["voices"].get("customer") or [{}])[0].get("region") or m.get("gt_region")
        if not m["voices"] and m.get("gt_voices"):
            m["voices"] = m.pop("gt_voices")
        m.pop("gt_voices", None)

    n_gt = sum(1 for m in man.values() if m["gt_source"] and m["processing"] is None)
    print(f"giữ {len(moves)} file ({sum(1 for m in man.values() if not m['noisy'] and m['processing'] is None)} sạch, "
          f"{sum(1 for m in man.values() if m['noisy'])} nhiễu, {sum(1 for m in man.values() if m['processing'] in ('boost', 'combined'))} khác) · "
          f"xóa {len(drop)} file trùng/không rõ nhãn · {n_gt} hội thoại sạch có đáp án WER")
    for src, why in drop[:6]:
        print("  xóa:", os.path.relpath(src, ASR), "—", why)
    if len(drop) > 6:
        print(f"  ... và {len(drop) - 6} file nữa")
    if not args.apply:
        print("\n(chạy lại với --apply để thực hiện)")
        return 0

    for sub in ("clean", "noisy", "extra", "segments"):
        os.makedirs(os.path.join(ASR, sub), exist_ok=True)
    for src, dest in moves:
        if os.path.abspath(src) != os.path.abspath(dest):
            shutil.move(src, dest)
    for src, _ in drop:
        os.remove(src)
    old_team_gt = os.path.join(ASR, "audio", "ground_truth.json")      # đáp án của nhóm đang nằm lẫn trong thư mục audio
    if os.path.isfile(old_team_gt) and not os.path.exists(TEAM_GT):
        shutil.move(old_team_gt, TEAM_GT)
        print(f"-> {TEAM_GT}")
    seg_src = os.path.join(ASR, "audio", "segments")
    if os.path.isdir(seg_src):
        for name in os.listdir(seg_src):
            shutil.move(os.path.join(seg_src, name), os.path.join(ASR, "segments", name))
        os.rmdir(seg_src)
    for old in ("audio", "audio_khong_nhieu", "audio_co_nhieu"):
        d = os.path.join(ASR, old)
        if os.path.isdir(d):
            rest = os.listdir(d)
            if rest == ["README.md"]:
                shutil.move(os.path.join(d, "README.md"), os.path.join(ASR, "README_TTS.md"))
                rest = []
            if not rest:
                os.rmdir(d)
            else:
                print(f"[giữ lại] {old}/ còn {len(rest)} file khác wav: {rest[:5]}")
    rows = sorted(man.values(), key=lambda r: r["file"])
    json.dump({"description": "Bộ audio hội thoại tiếng Việt sinh bằng VieNeu-TTS-v3-Turbo; nhiễu/băng thông mô phỏng. "
                              "Tên file = mã hội thoại; giọng/miền/nhiễu ở đây, không ở tên file.",
               "layout": {"clean/": "1 bản sạch mỗi hội thoại", "noisy/": "street | dual | weak_signal", "extra/": "boost | combined",
                          "segments/": "nhãn người nói cho diarization"},
               "n_files": len(rows), "n_dialogues": len({r["id"] for r in rows}),
               "total_duration_s": round(sum(r["duration_s"] for r in rows), 1), "files": rows},
              open(os.path.join(ASR, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"-> {os.path.join(ASR, 'manifest.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
