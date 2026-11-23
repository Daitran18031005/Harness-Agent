"""m1_final12 r2 TEST-08 call_1 lượt 2: code báo giá size 43 (1.740.000, RUN-10 không áp vì exclude_variant_size), LLM gọi lại pricing.get_quote trên
SKU CHA SKU-SN-RUN2 → 1.521.000 có RUN-10 và đọc cho khách. Báo giá SKU cha khi cuộc gọi đã tra đúng một biến thể phải dùng biến thể đó."""
import unittest
from tests._helpers import build_components
from tests.test_orchestrator import FakeLLM
from src.channels.normalizer import InputChannel
from src.harness.orchestrator import HarnessOrchestrator

ON = "2026-10-15"
V43 = "SKU-SN-RUN2-43-DEN"


class VariantQuoteTest(unittest.TestCase):
    def test_parent_quote_redirected_to_the_one_variant_in_call(self):
        calls = [{"name": "inventory.check", "args": {"sku": V43}}, {"name": "pricing.get_quote", "args": {"sku": V43}}]
        self.assertEqual(HarnessOrchestrator._variant_in_call("SKU-SN-RUN2", calls), V43)
        two = calls + [{"name": "pricing.get_quote", "args": {"sku": "SKU-SN-RUN2-40-DEN"}}]
        self.assertEqual(HarnessOrchestrator._variant_in_call("SKU-SN-RUN2", two), "SKU-SN-RUN2")   # khách so 2 size: không đoán
        self.assertEqual(HarnessOrchestrator._variant_in_call(V43, calls), V43)
        self.assertEqual(HarnessOrchestrator._variant_in_call("SKU-AP-X", calls), "SKU-AP-X")

    def test_orchestrator_end_to_end(self):
        c = build_components(); orch = c["orchestrator"]
        t = c["normalizer"].normalize("Anh lấy đôi RunLite 2 Pro màu đen size 43 nhé, áp mã giảm giá giúp anh.", InputChannel.HOTLINE, "0988776655")
        b = c["brief"].build(c["resolver"].resolve(t, memory=c["memory"]), ON)
        orch.llm_client = FakeLLM({"calls": [("inventory.check", {"sku": V43}), ("pricing.get_quote", {"sku": "SKU-SN-RUN2"})], "text": "Dạ ạ."})
        _, calls, _ = orch.process_turn(t, b, current_date=ON)
        quotes = [x for x in calls if x.get("name") == "pricing.get_quote"]
        self.assertTrue(quotes)
        self.assertTrue(all((q.get("args") or {}).get("sku") == V43 for q in quotes), quotes)
        self.assertTrue(all((q.get("result") or {}).get("final_price_vnd") == 1740000 for q in quotes))


if __name__ == "__main__":
    unittest.main()
