"""Copilot nhân viên: màu/size/giá lấy từ catalog thật (lần thử 02/12 Copilot bịa 'xanh dương, đỏ' cho RunLite 2 Pro)."""
import unittest

from tests import _helpers  # noqa: F401
from tests.test_pipeline_lifecycle import make_pipeline

from api.staff_routes import _catalog_facts


class CopilotCatalogFactsTest(unittest.TestCase):
    def test_runlite_pro_2_real_colors_and_price(self):
        p = make_pipeline(self)
        facts = _catalog_facts(p, ["Các màu sản phẩm của Runlite pro 2", "cho anh khuyến mãi của giày"], "2026-10-15")
        self.assertEqual([f["sku"] for f in facts], ["SKU-SN-RUN2"])
        f = facts[0]
        self.assertEqual(set(f["colors"]), {"đen", "trắng", "xám"})
        self.assertEqual((f["list_price_vnd"], f["final_price_vnd"]), (1690000, 1521000))
        self.assertIn("RUN-10", f["promos"])

    def test_other_categories_brand_and_kind(self):
        p = make_pipeline(self)
        get = lambda t: [(f["sku"], f["matched_by"]) for f in _catalog_facts(p, [t], "2026-10-15")]
        self.assertEqual(get("máy lọc nước Karofi giá sao"), [("SKU-WF-RO9", "name")])
        self.assertEqual(get("quạt tháp Xiaomi bao nhiêu"), [("SKU-FAN-TWR", "name")])
        self.assertTrue(all(how == "category" for _, how in get("xe đẩy Dacco")))        # hãng shop không bán: chỉ là mẫu cùng loại
        self.assertEqual(get("máy lọc không khí cho phòng 25m2"), [])                     # quá nhiều mẫu: mơ hồ
        ap = _catalog_facts(p, ["AirPure Y bảo hành bao lâu"], "2026-10-15")[0]
        self.assertIn("bao_hanh_thang", ap["attributes"])

    def test_no_product_mentioned_gives_nothing(self):
        self.assertEqual(_catalog_facts(make_pipeline(self), ["cho anh gặp nhân viên"], "2026-10-15"), [])


if __name__ == "__main__":
    unittest.main()
