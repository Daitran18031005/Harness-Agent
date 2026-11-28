"""Nối lại shard run_eval bị dừng giữa chừng (chạm trần/bị ngắt): bỏ kịch bản cuối (có thể dở), in các id còn thiếu.
    python scripts/resume_shard.py <trace.jsonl> <id...>"""
import json, sys

path, ids = sys.argv[1], sys.argv[2:]
rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()] if __import__("os").path.exists(path) else []
seen = list(dict.fromkeys(r["scenario_id"] for r in rows))
if seen:
    rows = [r for r in rows if r["scenario_id"] != seen[-1]]
    seen = seen[:-1]
with open(path, "w", encoding="utf-8") as f:
    f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
print(" ".join(i for i in ids if i not in set(seen)))
