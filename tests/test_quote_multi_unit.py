import unittest
from src.tools.tool_impl import CatalogPricingTool


class MultiUnitQuoteTest(unittest.TestCase):
    def test_second_item_promo_total_attached(self):
        # TEST-14: 2 × AirPure Pro = 7.690.000 + 3.995.000 (KM món 2), không phải 2 × 7.690.000
        r = CatalogPricingTool().get_quote("SKU-AP-PRO", on="2026-10-15")
        self.assertEqual(r.get("total_if_buy_2_vnd"), 11685000)


if __name__ == "__main__":
    unittest.main()
