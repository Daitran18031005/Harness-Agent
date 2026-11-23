"""Thông số sản phẩm nằm ở HAI nguồn (catalog `attributes` và tài liệu trong kho chính sách). LLM coi câu hỏi thông số là việc
của catalog nên không gọi search_policy và nói "chưa có thông tin" dù kho có — m1_final13: SC-TV-19 (độ ồn quạt),
SAMPLE-HOS-020 (size phễu). Code gắn đoạn tài liệu nhắc đúng tên model vào kết quả catalog.search.
(Tên `zz` để chạy cuối bộ, xem test_zz_action_policy.py.)"""
import types
import unittest

from src.harness.orchestrator import HarnessOrchestrator as H


def chunk(cid, content, doc="tai-lieu-moi.md", access="public"):
    return types.SimpleNamespace(chunk_id=cid, content=content, doc_name=doc, access=access)


class AttachSpecTest(unittest.TestCase):
    def ids(self, name):
        return [c["chunk_id"] for c in H._attach_spec({"items": [{"name": name}]}).get("spec", [])]

    def test_real_knowledge_base_answers_the_two_cases_that_failed(self):
        self.assertIn("[SP-MB-01]", self.ids("Máy hút sữa điện đôi Medela Swing Maxi"))   # phễu 21/24/27 mm
        self.assertIn("[SP-FAN-01]", self.ids("Quạt tháp Xiaomi Tower Fan"))              # 100 mức gió, 22 W

    def test_result_without_items_is_untouched(self):
        for res in ({"error": "unknown_sku"}, {"items": []}, {"items": [{"name": ""}]}):
            self.assertEqual(res, H._attach_spec(res))

    def test_any_new_document_counts_not_just_spec_files(self):
        """Không lọc theo tên file: tài liệu mới thêm sau này (kể cả kho bổ sung của Knowledge Gap) vẫn được gắn."""
        old = H._POLICY_CHUNKS
        H._POLICY_CHUNKS = [chunk("[MOI-01]", "Quạt tháp Xiaomi Tower Fan: bảo hành 12 tháng, lọc bụi mịn.")]
        try:
            self.assertEqual(["[MOI-01]"], self.ids("Quạt tháp Xiaomi Tower Fan"))
        finally:
            H._POLICY_CHUNKS = old

    def test_a_chunk_that_only_shares_a_generic_word_is_not_attached(self):
        old = H._POLICY_CHUNKS
        H._POLICY_CHUNKS = [chunk("[MOI-02]", "Chính sách giao hàng cho máy cồng kềnh.")]
        try:
            self.assertEqual([], self.ids("Quạt tháp Xiaomi Tower Fan"))
        finally:
            H._POLICY_CHUNKS = old

    def test_at_most_two_chunks_so_the_prompt_stays_small(self):
        self.assertLessEqual(len(self.ids("Quạt đứng DC inverter Panasonic F-409")), 2)


if __name__ == "__main__":
    unittest.main()
