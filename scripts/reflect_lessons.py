"""Cơ chế cải tiến 2 — phản tỉnh ca trượt HELD-OUT thành bài học (src/harness/lessons.py).

    python scripts/reflect_lessons.py propose --fails runs/m1_final19/stable_fails.json --trace runs/m1_final19/full/r1/full.jsonl --max-cost-vnd 10000
    python scripts/reflect_lessons.py approve L01 L03 ...      # người duyệt; chỉ bài approved được nạp khi LESSONS=on

Chỉ lấy ca của kịch bản KHÔNG thuộc 277 kịch bản đánh giá (7 mẫu BTC + runs/m1_final3/shard*.ids) → đo trên 277 là đo trên dữ liệu chưa thấy."""
import argparse, json, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "scripts"))
from src.harness.lessons import LESSONS_PATH, leaks  # noqa: E402


def eval_ids():
    ids = set()
    for i in (1, 2, 3):
        ids |= set(open(os.path.join(HERE, "runs", "m1_final3", f"shard{i}.ids"), encoding="utf-8").read().split())
    ids |= {f[:-5] for f in os.listdir(os.path.join(HERE, "BTC-Data-Vong1-TEAMS", "test_set", "public_sample")) if f.endswith(".json")}
    return ids


def propose(a):
    from dotenv import load_dotenv
    load_dotenv(os.path.join(HERE, ".env"))
    from src.llm.client import LLMClient
    from llm_judge import transcript_of
    fails = json.load(open(a.fails, encoding="utf-8"))
    held = eval_ids()
    fails = {k: v for k, v in fails.items() if k.split("/")[0] not in held}
    rows = defaultdict(list)
    for line in open(a.trace, encoding="utf-8"):
        r = json.loads(line)
        key = f"{r['scenario_id']}/{r['call']}"
        if key in fails:
            rows[key].append(r)
    cases = [f"### Ca {k}\nLỗi bộ chấm: {'; '.join(v)}\n{transcript_of(sorted(rows[k], key=lambda r: r['turn']), '')[:2500]}" for k, v in sorted(fails.items()) if rows[k]]
    llm = LLMClient(model=a.model, temperature=0.0)
    out, batch = [], 12
    for i in range(0, len(cases), batch):
        if llm.cost_tracker.spent_vnd() >= a.max_cost_vnd:
            print(f"[DỪNG] chạm trần {a.max_cost_vnd} VND"); break
        prompt = ("Bạn là người huấn luyện agent telesale AI. Dưới đây là các cuộc gọi agent làm SAI theo bộ chấm. "
                  "Rút ra tối đa 4 BÀI HỌC TỔNG QUÁT (áp dụng cho nhiều khách/sản phẩm), mỗi bài 1 câu mệnh lệnh ≤ 40 từ, nêu tình huống + việc phải làm. "
                  "KHÔNG nhắc mã kịch bản, tên sản phẩm, con số giá cụ thể. Không đề xuất bịa giá/chính sách.\n\n" + "\n\n".join(cases[i:i + batch]) +
                  '\n\nTrả về DUY NHẤT JSON: {"lessons": [{"lesson": "...", "situation": "...", "from_cases": ["mã ca", ...]}]}')
        raw, _ = llm.complete_json([{"role": "user", "content": prompt}])
        out += [x for x in raw.get("lessons") or [] if isinstance(x, dict) and x.get("lesson")]
    items = [{"id": f"L{n + 1:02d}", **x, "status": "rejected_leak" if leaks(x["lesson"]) else "pending", "model": a.model} for n, x in enumerate(out)]
    os.makedirs(os.path.dirname(LESSONS_PATH), exist_ok=True)
    json.dump(items, open(LESSONS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(cases)} ca held-out → {len(items)} bài đề xuất, chi phí {llm.cost_tracker.spent_vnd():,.0f} VND → {LESSONS_PATH}")


def approve(a):
    items = json.load(open(LESSONS_PATH, encoding="utf-8"))
    for x in items:
        if x["id"] in a.ids and x["status"] == "pending":
            x["status"] = "approved"
    json.dump(items, open(LESSONS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("approved:", [x["id"] for x in items if x["status"] == "approved"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("propose"); p.add_argument("--fails", required=True); p.add_argument("--trace", required=True)
    p.add_argument("--model", default="gpt-6.1-terra"); p.add_argument("--max-cost-vnd", type=float, default=10000)
    q = sub.add_parser("approve"); q.add_argument("ids", nargs="+")
    a = ap.parse_args()
    propose(a) if a.cmd == "propose" else approve(a)
