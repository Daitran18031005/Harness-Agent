"""Cổng chính sách HÀNH ĐỘNG theo kiểu AgentSpec: trigger (tool) → predicate (`when` trên nhãn + bằng chứng) → effect (allow/deny).

Chính sách nằm trong `config/action_policy.json` (DỮ LIỆU, không hard-code). Tầng chốt LLM chỉ gán NHÃN và TRÍCH DẪN
nguyên văn; hàm `decide()` ở đây là nơi DUY NHẤT quyết định cho gọi tool hay không, hoàn toàn tất định — LLM khẳng định
"được phép" cũng không vượt qua được bảng luật. Nhãn lạ / thiếu trường / thiếu file → `default_effect` (mặc định deny).

Dùng lại cho tool khác: thêm luật cho `tool` đó trong file config, không sửa mã ở đây.
"""
import json
import logging
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

CODE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_POLICY_PATH = os.path.join(CODE_DIR, "config", "action_policy.json")


@dataclass(frozen=True)
class Decision:
    allowed: bool
    rule_id: str                # luật đã khớp, hoặc "default" — ghi vào trace để kiểm chứng sau
    say: str = ""               # chỉ dẫn nói lại với khách khi bị chặn

    def as_trace(self) -> Dict[str, Any]:
        return {"allowed": self.allowed, "rule": self.rule_id}


class ActionPolicy:
    def __init__(self, path: Optional[str] = None):
        self.path = path or DEFAULT_POLICY_PATH
        self.version = ""
        self.rules: List[Dict[str, Any]] = []
        self.default_effect = "deny"
        self.default_say = ""
        self.categories: Dict[str, List[str]] = {}
        try:
            with open(self.path, encoding="utf-8") as fh:
                raw = json.load(fh)
        except Exception as e:                      # thiếu/hỏng file → chặn hết, không im lặng cho qua
            logger.error("[action_policy] không đọc được %s (%s) — mọi hành động bị chặn", self.path, e)
            return
        self.version = raw.get("version", "")
        self.default_effect = raw.get("default_effect", "deny")
        self.default_say = raw.get("default_say", "")
        self.rules = [r for r in raw.get("rules", []) if isinstance(r, dict) and r.get("tool")]
        self.categories = {k: v for k, v in (raw.get("categories") or {}).items() if isinstance(v, list)}

    def allowed_categories(self, tool: str) -> List[str]:
        """Nhãn mà tầng chốt của `tool` được phép trả về (nhãn ngoài danh sách coi như không có nhãn)."""
        return list(self.categories.get(tool, []))

    def _matches(self, when: Dict[str, Any], facts: Dict[str, Any]) -> bool:
        for field, allowed in (when or {}).items():
            value = facts.get(field)
            if value is None or value not in (allowed if isinstance(allowed, list) else [allowed]):
                return False
        return True

    def decide(self, tool: str, facts: Dict[str, Any]) -> Decision:
        """Luật khớp ĐẦU TIÊN cho `tool` thắng; không luật nào khớp → default_effect."""
        for r in self.rules:
            if r["tool"] == tool and self._matches(r.get("when") or {}, facts or {}):
                allow = r.get("effect") == "allow"
                return Decision(allow, str(r.get("id") or "?"), "" if allow else str(r.get("say") or self.default_say))
        return Decision(self.default_effect == "allow", "default", "" if self.default_effect == "allow" else self.default_say)


_SHARED: Optional[ActionPolicy] = None


def shared_policy() -> ActionPolicy:
    """Bảng luật dùng chung (đọc file một lần/tiến trình)."""
    global _SHARED
    if _SHARED is None:
        _SHARED = ActionPolicy()
    return _SHARED
