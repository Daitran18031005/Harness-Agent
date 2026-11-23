"""m1_final12 TEST-50 call_1 lượt 1 (cả 3 lượt chạy): catalog.search ghi SKU-XM-4P warranty_months = 24, agent nói "bảo hành trong 12 tháng"."""
import unittest
from tests import _helpers  # noqa: F401
from src.harness.guardrail import correct_warranty_claims

CAT = {"name": "catalog.search", "result": {"items": [{"sku": "SKU-XM-4P", "attributes": {"warranty_months": 24}}]}}


class WarrantyClaimTest(unittest.TestCase):
    def test_trace_sentence_fixed_to_catalog_value(self):
        out = correct_warranty_claims("Bảo hành: Máy lọc không khí Xiaomi được bảo hành trong 12 tháng.", [CAT])
        self.assertIn("bảo hành trong 24 tháng", out)

    def test_same_value_in_years_and_ambiguous_products_untouched(self):
        self.assertEqual(correct_warranty_claims("bảo hành 2 năm ạ", [CAT]), "bảo hành 2 năm ạ")
        other = {"name": "catalog.search", "result": {"items": [{"sku": "SKU-AP-X", "attributes": {"warranty_months": 12}}]}}
        self.assertEqual(correct_warranty_claims("bảo hành 12 tháng", [CAT, other]), "bảo hành 12 tháng")
        self.assertEqual(correct_warranty_claims("bảo hành 12 tháng", []), "bảo hành 12 tháng")


if __name__ == "__main__":
    unittest.main()
