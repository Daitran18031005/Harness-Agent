"""Bộ dò thiếu sót thứ hai của Knowledge Gap Loop: lượt agent TỰ NÓI không biết.
(Tên `zz` cùng lý do với test_zz_action_policy.py: file test mới chạy sớm làm lệch bộ đếm lời gọi LLM của module khác.)"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from knowledge_gap import find_abstentions  # noqa: E402


def row(agent, sid="TEST-01", call="call_1", tools=()):
    return {"scenario_id": sid, "call": call, "turn": 1, "agent_text": agent, "customer_text": "mã PUMP-GIFT còn không em",
            "tool_calls": [{"name": n, "args": a} for n, a in tools]}


class AbstentionTest(unittest.TestCase):
    def test_agent_saying_it_does_not_know_is_a_gap(self):
        g = find_abstentions([row("Dạ em chưa có thông tin về chương trình này ạ.")])
        self.assertEqual(len(g), 1)
        self.assertEqual(g[0]["scenario_id"], "TEST-01")

    def test_query_comes_from_search_policy_when_the_turn_searched(self):
        g = find_abstentions([row("Dạ em chưa rõ ạ.", tools=[("search_policy", {"query": "tặng túi trữ sữa"})])])
        self.assertEqual(g[0]["query"], "tặng túi trữ sữa")

    def test_turn_that_handed_off_is_not_a_knowledge_gap(self):
        self.assertEqual([], find_abstentions([row("Dạ em chưa có thông tin, em chuyển máy ạ.", tools=[("handoff.transfer", {})])]))

    def test_scenario_meant_to_refuse_is_not_a_knowledge_gap(self):
        rows = [row("Dạ em chưa có thông tin về giá vàng ạ.", sid="OOD-01")]
        self.assertEqual([], find_abstentions(rows, {"OOD-01": {"call_1": "tu_choi"}}))

    def test_normal_answer_is_not_a_gap(self):
        self.assertEqual([], find_abstentions([row("Dạ chương trình chạy tới 22/10/2026 ạ.")]))


if __name__ == "__main__":
    unittest.main()
