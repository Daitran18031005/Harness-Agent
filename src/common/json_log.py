"""Log tập trung: ghi log nhánh `harness.*` ra file JSON Lines xoay vòng (một dòng = một bản ghi), để công cụ gom log (Loki/Promtail, ELK…) đọc.
SĐT/CCCD/STK (dãy 9–14 chữ số) bị che bằng `api.scrub` trước khi ghi. Bật mặc định khi chạy máy chủ API; tắt: HARNESS_LOG_FILE="".
"""
import json
import logging
import logging.handlers
import os
from datetime import datetime, timezone

DEFAULT_PATH = os.path.join("runs", "logs", "harness.jsonl")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        from api.scrub import scrub
        out = {"ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
               "level": record.levelname, "logger": record.name, "msg": scrub(record.getMessage())}
        if record.exc_info:
            out["exc"] = scrub(self.formatException(record.exc_info))
        return json.dumps(out, ensure_ascii=False)


def setup_json_log(path: str = None, max_bytes: int = 10 * 1024 * 1024, backups: int = 5) -> str:
    """Gắn (một lần) handler JSON xoay vòng vào logger `harness`. Trả đường dẫn file, "" nếu tắt."""
    path = os.environ.get("HARNESS_LOG_FILE", DEFAULT_PATH) if path is None else path
    if not path:
        return ""
    root = logging.getLogger("harness")
    full = os.path.abspath(path)
    if any(getattr(h, "baseFilename", None) == full for h in root.handlers):
        return full
    os.makedirs(os.path.dirname(full), exist_ok=True)
    h = logging.handlers.RotatingFileHandler(full, maxBytes=max_bytes, backupCount=backups, encoding="utf-8")
    h.setFormatter(JsonFormatter())
    h.setLevel(logging.INFO)
    root.addHandler(h)
    if root.level == logging.NOTSET or root.level > logging.INFO:
        root.setLevel(logging.INFO)
    return full
