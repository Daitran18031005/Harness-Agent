"""m1_final12 SC-ULTRA-05 call_4: khách hỏi mã giảm 300.000 của AirPure Pro còn tới hôm nào; get_quote của mock không có ngày kết thúc nên agent
nói "chưa có thông tin". Kết quả get_quote phải mang `end` của từng KM đang áp (catalog/promotions.json: AIR-OCT end 2026-10-30)."""
import unittest
from tests import _helpers  # noqa: F401
from src.harness.orchestrator import HarnessOrchestrator


class PromoEndTest(unittest.TestCase):
    def test_applied_promo_gets_end_date(self):
        r = {"sku": "SKU-AP-PRO", "applied_promos": [{"promo_code": "AIR-OCT", "discount_vnd": 300000}, {"promo_code": "KHONG-CO"}]}
        out = HarnessOrchestrator._attach_promo_end(r)
        self.assertEqual(out["applied_promos"][0]["end"], "2026-10-30")
        self.assertNotIn("end", out["applied_promos"][1])
        self.assertEqual(HarnessOrchestrator._attach_promo_end({"error": "x"}), {"error": "x"})


if __name__ == "__main__":
    unittest.main()


class CombosTest(unittest.TestCase):
    """m1_final12 TEST-44: khách hỏi combo của AirPure Y, agent nói "không có gói combo" dù catalog có SKU-BDL-AIR."""
    def test_catalog_result_lists_combos_containing_product(self):
        from tests._helpers import build_components
        orch = build_components()["orchestrator"]
        out = orch._attach_combos({"items": [{"sku": "SKU-AP-Y"}, {"sku": "SKU-BDL-AIR"}]})
        self.assertIn("SKU-BDL-AIR", [c["sku"] for c in out["items"][0]["combos_containing"]])
        self.assertNotIn("combos_containing", out["items"][1])
