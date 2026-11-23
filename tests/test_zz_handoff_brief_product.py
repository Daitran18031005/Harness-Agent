"""Phiếu chuyển máy thiếu `product_advised` ở những cuộc chuyển ngay lượt đầu vì lý do y tế/ngoài phạm vi: chưa tra sản phẩm nào,
bộ đọc cũng chưa chốt SKU. 5 cuộc trượt ổn định của bộ nộp m1_final12 (TEST-53, 110, 116, 174, 183) đều chỉ thiếu đúng trường này.
Lớp bù cuối: lấy SKU khách TỰ NÊU TÊN trong lời. (Tên `zz` để chạy cuối bộ, xem test_zz_action_policy.py.)"""
import unittest

from src.harness.orchestrator import HarnessOrchestrator as H


class MentionedSkuTest(unittest.TestCase):
    def test_product_named_by_the_customer_is_resolved(self):
        cases = {
            "Con Duy sinh non ở tuần 34, dùng Máy tiệt trùng sấy khô Moaz Bebe có đủ diệt khuẩn không em?": "SKU-MB-STER",
            "phòng kín chạy Máy lọc nước UF Sunhouse liên tục có cần xin tư vấn y khoa không?": "SKU-WF-UF",
            "bật Máy lọc nước RO Karofi 9 lõi cả đêm có sao không?": "SKU-WF-RO9",
        }
        for text, sku in cases.items():
            self.assertEqual(sku, H._mentioned_sku(text), text[:40])

    def test_no_product_named_means_no_guess(self):
        for text in ("cho chị hỏi chính sách đổi trả thế nào?", "", None, "bên em có hỗ trợ trả góp không?"):
            self.assertIsNone(H._mentioned_sku(text))

    def test_brief_gets_the_product_so_the_ticket_is_complete(self):
        """Phiếu do LLM điền thiếu product_advised → lớp bù phải lấp bằng SKU vừa nhận ra."""
        class Brief:
            customer_name, product_advised, price_quoted_vnd = "Khách", None, None

        class Vault:
            def unmask_text(self, t, p):
                return t

        out = H._complete_handoff_brief({"product_advised": None}, Brief(), "dùng Máy tiệt trùng sấy khô Moaz Bebe",
                                        "0910419714", Vault(), "2026-10-15",
                                        focus_sku=H._mentioned_sku("dùng Máy tiệt trùng sấy khô Moaz Bebe có sao không"))
        self.assertEqual("SKU-MB-STER", out["product_advised"])
        self.assertEqual("0910419714", out["customer_phone"])


if __name__ == "__main__":
    unittest.main()
