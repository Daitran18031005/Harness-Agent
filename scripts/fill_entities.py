"""Bù nhãn `entities` cho các transcript thiếu, lấy từ chính kịch bản test_set/team_eval.

    python scripts/fill_entities.py            # chỉ in dự định
    python scripts/fill_entities.py --apply    # ghi vào các file transcript

Vì sao cần: 147 hội thoại SAMPLE-* (`asr/khong_nhieu/all_117_transcripts.json`, `all_30_ood_transcripts.json`) có
`entities` rỗng → Entity Accuracy (Phụ lục A.5) không đo được trên 3/4 bộ audio sạch, dù kịch bản sinh ra chúng đã
khai sẵn `facts_established` / `ground_truth_facts`.

LUẬT GÁN NHÃN (quan trọng khi bảo vệ số): một giá trị chỉ thành nhãn khi **dạng đọc thành lời của nó có thật trong
lời thoại** của lượt đó. Kịch bản khai 4.890.000đ mà hội thoại không ai đọc số đó thì KHÔNG gắn nhãn — gắn vào thì
ASR không bao giờ bắt được và chỉ số bị phạt oan. Chỉ gán khóa mà `extract_hypothesis_entities` có thể sinh ra (cùng
lý do), và không gán khóa boolean (không kiểm được là "có đọc" hay không).

Nhãn cấp lượt dùng cho entity số tiền / SĐT; nhãn cấp hội thoại (gộp từ các lượt, lấy giá trị cuối) dùng cho entity BTC.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
ASR = os.path.join(CODE, "BTC-Data-Vong1-TEAMS", "asr")
SCEN_DIRS = [os.path.join(CODE, "BTC-Data-Vong1-TEAMS", "test_set", "team_eval"),
             os.path.join(CODE, "BTC-Data-Vong1-TEAMS", "test_set", "public_sample")]
TARGETS = [os.path.join(ASR, "khong_nhieu", "all_117_transcripts.json"),
           os.path.join(ASR, "khong_nhieu", "all_30_ood_transcripts.json"),
           os.path.join(ASR, "ground_truth_team.json"),                 # T01–T45: thiếu nhãn SĐT khi SĐT do agent đọc lại
           os.path.join(ASR, "ground_truth_team_transcripts.json")]     # D001–D200: 18 hội thoại thiếu
# khóa số mà extract_hypothesis_entities có thể sinh ra; tên trong kịch bản -> tên trong ground truth
RENAME = {"price_quoted_vnd": "price_vnd", "price_vnd": "price_vnd", "budget_vnd": "budget_vnd",
          "room_area_m2": "room_area_m2", "warranty_months": "warranty_months", "delivery_days": "delivery_days",
          "exchange_fee_vnd": "exchange_fee_vnd", "bulky_fee_vnd": "bulky_fee_vnd",
          "min_free_ship_vnd": "min_free_ship_vnd", "competitor_price_vnd": "competitor_price_vnd",
          "return_days": "return_days", "total_vnd": "total_vnd"}


def spoken_variants(value: int):
    """Các dạng đọc thành lời có thể gặp của một con số."""
    from src.dataset.spoken import spoken_form
    out = {spoken_form(f"{value:,}".replace(",", ".")), spoken_form(str(value))}
    if value >= 1000:
        out.add(spoken_form(f"{value // 1000}k"))              # "hai trăm bốn chín k"
    return {v.strip() for v in out if v and v.strip()}


def facts_of(scenario: dict):
    """{khóa ground truth: giá trị số} gộp từ mọi cuộc gọi của kịch bản, + SĐT khách."""
    out = {}
    for call in (scenario.get("calls") or {}).values():
        for src in ("facts_established", "ground_truth_facts"):
            for k, v in (call.get(src) or {}).items():
                if k in RENAME and isinstance(v, (int, float)) and not isinstance(v, bool):
                    out[RENAME[k]] = int(v)
    phone = scenario.get("customer_phone")
    if isinstance(phone, str) and re.fullmatch(r"0\d{9}", phone):
        out["phone"] = phone
    return out


def fill(dialogue: dict, facts: dict) -> int:
    """Gắn nhãn vào từng lượt + gộp lên cấp hội thoại. Trả về số nhãn cấp lượt đã thêm."""
    added = 0
    for turn in dialogue.get("turns", []):
        text = turn.get("text") or ""
        ent = dict(turn.get("entities") or {})
        for k, v in facts.items():
            if k in ent:
                continue
            spoken = {str(v)} if k == "phone" else spoken_variants(int(v))
            if k == "phone":
                from src.dataset.spoken import spoken_form
                spoken = {spoken_form(str(v)).strip()}
            if any(s and s in text for s in spoken):
                ent[k] = v
                added += 1
        turn["entities"] = ent
    merged = {}
    for turn in dialogue.get("turns", []):
        for k, v in turn["entities"].items():
            merged[k] = v                                      # nhắc nhiều lần → lấy lần cuối, như ground truth của BTC
    if merged:
        dialogue["entities"] = {**merged, **(dialogue.get("entities") or {})}      # nhãn có sẵn thắng: chỉ BỔ SUNG khóa còn thiếu
    return added


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    scen = {}
    for d in SCEN_DIRS:
        for p in sorted(os.listdir(d) if os.path.isdir(d) else []):
            if p.endswith(".json") and not p.startswith("_"):
                s = json.load(open(os.path.join(d, p), encoding="utf-8"))
                if s.get("scenario_id"):
                    scen[s["scenario_id"]] = s
    total_turn = total_dlg = no_scen = 0
    for path in TARGETS:
        doc = json.load(open(path, encoding="utf-8"))
        for d in doc["dialogues"]:
            s = scen.get(d["id"]) or scen.get((d.get("scenario_ref") or "").split()[0] if d.get("scenario_ref") else "")
            if not s:
                no_scen += 1
                continue
            n = fill(d, facts_of(s))
            total_turn += n
            total_dlg += bool(d.get("entities"))
        if args.apply:
            json.dump(doc, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"-> {path}")
    print(f"nhãn cấp lượt thêm: {total_turn} · hội thoại có entities sau khi bù: {total_dlg} · không tìm thấy kịch bản: {no_scen}")
    if not args.apply:
        print("(chạy lại với --apply để ghi)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
