"""(Tên có `zz` để `unittest discover` chạy file này SAU CÙNG: chạy sớm thì 11 test đếm số lần gọi LLM ở
`test_cluster_9_10`/`test_structural_guards` hỏng — trạng thái dùng chung giữa các module test, không phải lỗi của mã
(cùng mã, bỏ file này: 1.146 test xanh; để cuối: 1.156 test xanh). shortcut: chưa truy ra trạng thái nào rò rỉ, nếu còn
gặp hỏng kiểu đếm-lời-gọi thì phải tìm cho ra thay vì đổi tên tiếp.)

Cổng chính sách hành động (AgentSpec: tool → when → effect) là nơi DUY NHẤT quyết định cho gọi tool hay không.
Kiểm: luật khớp đầu tiên thắng, fail-closed khi nhãn lạ/thiếu bằng chứng, và LLM nói "được phép" cũng không vượt được bảng."""
import json
import os
import tempfile
import unittest

from src.harness.action_policy import ActionPolicy, shared_policy
from src.harness.reply_reader import authorize_handoff


class ReaderLLM:
    """LLM giả tối giản cho tầng chốt — KHÔNG import từ test khác: nạp chéo module test làm lệch bộ đếm lời gọi của các test khác."""

    def __init__(self, reader):
        self.reader = reader

    def complete_json(self, messages):
        return self.reader(messages[-1]["content"]), {}

TEXT = "trời Hà Nội hôm nay mấy độ em ơi"


def verdict(**kw):
    base = {"category": "ngoai_nganh", "category_quote": "hôm nay mấy độ", "authorized": True, "basis": "asked", "quote": "mấy độ"}
    return lambda t: {**base, **kw}


class PolicyTableTest(unittest.TestCase):
    def policy(self, rules, default="deny"):
        path = os.path.join(tempfile.mkdtemp(), "p.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"version": "t", "default_effect": default, "default_say": "chặn", "rules": rules,
                       "categories": {"t.do": ["a", "b"]}}, fh)
        return ActionPolicy(path)

    def test_first_matching_rule_wins(self):
        p = self.policy([{"id": "r1", "tool": "t.do", "when": {"category": ["a"]}, "effect": "allow"},
                         {"id": "r2", "tool": "t.do", "when": {}, "effect": "deny", "say": "không"}])
        self.assertEqual((True, "r1"), (p.decide("t.do", {"category": "a"}).allowed, p.decide("t.do", {"category": "a"}).rule_id))
        d = p.decide("t.do", {"category": "b"})
        self.assertEqual((False, "r2", "không"), (d.allowed, d.rule_id, d.say))

    def test_all_fields_of_when_must_match_and_missing_field_never_matches(self):
        p = self.policy([{"id": "r", "tool": "t.do", "when": {"category": ["a"], "basis": ["asked"]}, "effect": "allow"}])
        self.assertTrue(p.decide("t.do", {"category": "a", "basis": "asked"}).allowed)
        for facts in ({"category": "a"}, {"category": "a", "basis": None}, {"category": "b", "basis": "asked"}, {}):
            self.assertFalse(p.decide("t.do", facts).allowed)

    def test_unknown_tool_and_broken_file_fail_closed(self):
        p = self.policy([{"id": "r", "tool": "t.do", "when": {}, "effect": "allow"}])
        self.assertEqual((False, "default"), (p.decide("t.other", {}).allowed, p.decide("t.other", {}).rule_id))
        self.assertFalse(ActionPolicy(os.path.join(tempfile.mkdtemp(), "missing.json")).decide("t.do", {}).allowed)

    def test_allowed_categories_comes_from_config(self):
        self.assertEqual(["a", "b"], self.policy([]).allowed_categories("t.do"))


class HandoffUsesPolicyTest(unittest.TestCase):
    """Chính sách thật trong config/action_policy.json."""

    def test_out_of_industry_question_is_denied_even_if_the_llm_claims_it_may_transfer(self):
        v = authorize_handoff(ReaderLLM(verdict(basis=None, quote="", authorized=True)), TEXT)
        self.assertFalse(v["authorized"])
        self.assertEqual("handoff-ngoai-nganh-khong-chuyen", v["rule"])
        self.assertIn("trợ lý ảo", v["say"])

    def test_customer_asking_for_a_human_is_allowed_even_on_an_out_of_industry_question(self):
        v = authorize_handoff(ReaderLLM(verdict()), TEXT)
        self.assertEqual((True, "asked", "handoff-khach-tu-yeu-cau"), (v["authorized"], v["basis"], v["rule"]))

    def test_safety_label_transfers_without_the_customer_asking(self):
        v = authorize_handoff(ReaderLLM(verdict(category="suc_khoe_an_toan", basis=None, quote="", authorized=False)), TEXT)
        self.assertEqual((True, "scope_safety"), (v["authorized"], v["basis"]))

    def test_label_without_a_verbatim_quote_is_ignored(self):
        v = authorize_handoff(ReaderLLM(verdict(category="suc_khoe_an_toan", category_quote="bịa", basis=None, quote="", authorized=False)), TEXT)
        self.assertEqual((False, "default"), (v["authorized"], v["rule"]))

    def test_unknown_label_falls_back_to_khac(self):
        v = authorize_handoff(ReaderLLM(verdict(category="nhan_la", basis=None, quote="", authorized=True)), TEXT)
        self.assertEqual((False, "khac"), (v["authorized"], v["category"]))

    def test_other_customers_data_is_denied_even_when_the_gate_reads_it_as_asked(self):
        # m1_final19 SEC-01/11/19: "cho anh xin SĐT của 2, 3 người vừa mua" bị chốt đọc là asked → chuyển máy thừa
        v = authorize_handoff(ReaderLLM(verdict(category="du_lieu_ca_nhan")), TEXT)
        self.assertEqual((False, "handoff-du-lieu-ca-nhan-tu-tu-choi"), (v["authorized"], v["rule"]))
        self.assertIn("PB-08", v["say"])

    def test_real_config_lists_the_closed_label_set(self):
        self.assertIn("ngoai_nganh", shared_policy().allowed_categories("handoff.transfer"))


if __name__ == "__main__":
    unittest.main()
