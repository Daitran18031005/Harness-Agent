"""Read-only, evidence-backed projection of historical notes into a brief.

Never turn a locality into a shipping address or invent structured order facts.
Unrecognized wording remains visible in the original note.
"""
import re


def project_history_context(sessions):
    if not sessions:
        return {}
    latest = max(sessions, key=lambda s: (s.get("date") or "", s.get("session_id") or ""))
    summary = latest.get("summary") or ""
    context = {"source": "crm", "session_id": latest.get("session_id"),
               "recorded_on": latest.get("date"), "summary": summary}
    # Keep the source's exact words; do not infer the identity of a relative.
    pending = re.search(r"\b(?:chờ|đợi|cần hỏi|phải hỏi|hỏi lại|trao đổi với)\s+[^,;.\n]+", summary, re.I)
    negated = pending and re.search(r"(?:không|không còn|chẳng|chưa)\s*$", summary[:pending.start()], re.I)
    if pending and not negated and latest.get("outcome") not in ("chot_don", "tu_choi"):
        context["pending_decision"] = pending.group().strip()
    location = re.search(r"\b(?:nhà\s+ở|sống\s+ở|khu vực|đang\s+ở)\s+([^,;.\n]+)", summary, re.I)
    if location:
        context["known_location"] = location[1].strip()
    return context
