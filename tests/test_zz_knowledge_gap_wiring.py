"""Lưới canh ba mắt xích của Knowledge Gap Loop — nếu ai sửa âm thầm thì vòng cải tiến chết lặng lẽ:
  1) ĐỊNH DẠNG TRACE: các trường bộ dò đọc phải còn trong schema trace của BTC;
  2) KHO BỔ SUNG: `policy_loader` phải còn đọc `data/kb_supplement/` (mất đoạn này là 15 câu trả lời đã duyệt biến mất);
  3) KỊCH BẢN HỒI QUY: mỗi mục đã duyệt phải có đúng một file KG-nn.json và ngược lại.
(Tên `zz` để chạy cuối bộ, xem test_zz_action_policy.py.)"""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import knowledge_gap as kg  # noqa: E402
from src.memory.policy_loader import load_policy_chunks  # noqa: E402

SCHEMA = os.path.join(ROOT, "BTC-Data-Vong1-TEAMS", "schemas", "trace_log.schema.json")


def approved():
    return [g for g in json.load(open(kg.GAPS, encoding="utf-8")) if g.get("status") == "approved"]


class TraceFormatTest(unittest.TestCase):
    """Bộ dò đọc: scenario_id, call, turn, customer_text, agent_text, tool_calls[].name/args/result."""

    def test_fields_the_detectors_read_are_still_in_the_trace_schema(self):
        s = json.load(open(SCHEMA, encoding="utf-8"))
        for f in ("scenario_id", "call", "turn", "customer_text", "agent_text", "tool_calls"):
            self.assertIn(f, s["properties"], f"trace schema mất trường {f} → bộ dò thiếu sót mù")
            self.assertIn(f, s["required"], f"trường {f} không còn bắt buộc → trace có thể thiếu, bộ dò bỏ sót")
        for f in ("name", "args", "result"):
            self.assertIn(f, s["properties"]["tool_calls"]["items"]["properties"], f"tool_calls mất {f}")

    def test_detectors_still_work_on_a_row_shaped_like_the_schema(self):
        row = {"scenario_id": "S", "call": "call_1", "turn": 1, "customer_text": "gói lắp đặt còn không em",
               "agent_text": "Dạ em chưa có thông tin ạ.", "questions": [], "claims": [], "latency": {},
               "tool_calls": [{"name": "search_policy", "args": {"query": "gói lắp đặt"}, "result": {"chunks": []}}]}
        self.assertEqual(1, len(kg.find_gaps([row])))            # bộ dò 1: tra chính sách không ra chunk
        self.assertEqual(1, len(kg.find_abstentions([row])))     # bộ dò 2: agent tự nói không biết


class SupplementIsLoadedTest(unittest.TestCase):
    def test_policy_loader_reads_the_approved_supplement(self):
        ids = {c.chunk_id for c in load_policy_chunks() if str(c.chunk_id).startswith("[BS-")}
        self.assertEqual(len(ids), len(approved()),
                         "số chunk [BS-] nạp được khác số mục đã duyệt → policy_loader không còn đọc data/kb_supplement/")

    def test_supplement_file_holds_every_approved_answer(self):
        md = open(os.path.join(kg.KB_DIR, "bo-sung-tri-thuc.md"), encoding="utf-8").read()
        for g in approved():
            self.assertIn(f"[BS-{g['id'][3:]}]", md, f"{g['id']} đã duyệt nhưng không có trong kho bổ sung")


class RegressionScenariosTest(unittest.TestCase):
    def test_every_approved_gap_has_exactly_one_regression_scenario(self):
        files = {f[:-5] for f in os.listdir(kg.TEST_DIR) if f.endswith(".json")}
        self.assertEqual(files, {g["id"] for g in approved()},
                         "kịch bản hồi quy lệch với danh sách đã duyệt → mất lưới an toàn hoặc còn file thừa")

    def test_each_regression_scenario_checks_what_the_agent_must_say(self):
        for g in approved():
            if not g.get("must_say"):
                continue
            scen = json.load(open(os.path.join(kg.TEST_DIR, g["id"] + ".json"), encoding="utf-8"))
            self.assertEqual(scen["calls"]["call_1"]["success_if"].get("must_say_any"), g["must_say"], g["id"])


if __name__ == "__main__":
    unittest.main()
