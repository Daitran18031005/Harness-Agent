"""m1_final16 SC-ULTRA-10 cuộc 3 (đặt 07/10, hỏi ngày 08/10 "chưa thấy bưu tá") và SC-ULTRA-08 cuộc 3 (đặt 03/10, hỏi 06/10): chốt gán su_co_don → code chuyển máy,
đáp án không chuyển. Đơn chưa giao và chưa quá hạn VC-01 → không chuyển; quá hạn hoặc khách tự xin gặp người → giữ quyết định."""
import unittest
from tests._helpers import build_components
from src.privacy.pii_vault import PiiVault

OK = {"authorized": True, "basis": "scope_safety", "category": "su_co_don"}


def status(created, st="created", addr="Phú Hội, Huế"):
    return [{"name": "order.status", "result": {"orders": [{"order_id": "OD600001", "created_on": created, "status": st, "address": addr}]}}]


class DeliveryNotDueTest(unittest.TestCase):
    def setUp(self):
        self.o = build_components()["orchestrator"]

    def test_not_due_blocks(self):
        v = self.o._delivery_not_due(OK, status("2026-10-07"), "2026-10-08", PiiVault())
        self.assertFalse(v["authorized"]); self.assertEqual(v["rule"], "delivery_not_due"); self.assertIn("VC-01", v["say"])

    def test_overdue_delivered_or_customer_asked_keeps_decision(self):
        self.assertTrue(self.o._delivery_not_due(OK, status("2026-10-03"), "2026-10-09", PiiVault())["authorized"])       # SC-ULTRA-08 cuộc 4: quá hạn
        self.assertTrue(self.o._delivery_not_due(OK, status("2026-10-07", "delivered"), "2026-10-08", PiiVault())["authorized"])
        asked = {**OK, "basis": "asked"}
        self.assertTrue(self.o._delivery_not_due(asked, status("2026-10-07"), "2026-10-08", PiiVault())["authorized"])
        self.assertTrue(self.o._delivery_not_due(OK, [], "2026-10-08", PiiVault())["authorized"])

    def test_deadline_skips_sunday(self):
        self.assertEqual(self.o._delivery_deadline("2026-10-03", "Huế"), "2026-10-08")       # T7 → +4 ngày làm việc, bỏ CN 04/10
        self.assertEqual(self.o._delivery_deadline("2026-10-03", "Quận 1, Hồ Chí Minh"), "2026-10-06")


if __name__ == "__main__":
    unittest.main()
