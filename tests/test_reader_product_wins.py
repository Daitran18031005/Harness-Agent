"""m1_final12/15 TEST-122: khách đặt "Màng lọc thay thế AirPure X/Y" (bộ đọc LLM kiểm SKU-AP-FLT-X ở lượt 1); code tra suy đoán máy AirPure X
(tên màng lọc chứa "AirPure X") nên gate hỏi "Màng lọc hay Máy lọc AirPure X". Sản phẩm bộ đọc đã kiểm phải thắng lần tra suy đoán."""
import unittest
from tests._helpers import build_components
from src.channels.normalizer import InputChannel

ON = "2026-10-15"


class ReaderProductWinsTest(unittest.TestCase):
    def test_reader_verified_product_beats_speculative_lookup(self):
        c = build_components(); orch = c["orchestrator"]
        t = c["normalizer"].normalize("Lên đơn giao về Bắc Ninh cho anh Khải", InputChannel.HOTLINE, "0911000122")
        b = c["brief"].build(c["resolver"].resolve(t, memory=c["memory"]), ON)
        sid = "SESS-X"
        orch.order_gate.state(sid).texts = ["Khải tham khảo Màng lọc thay thế AirPure X/Y", "Lên đơn giao về Bắc Ninh cho anh Khải"]
        orch._reader_skus = {sid: {0: ("SKU-AP-FLT-X", False)}}
        orch._call_log[sid] = [{"name": "pricing.get_quote", "args": {"sku": "SKU-AP-FLT-X"}}, {"name": "pricing.get_quote", "args": {"sku": "SKU-AP-X"}, "speculative": True}]
        self.assertEqual(orch._simple_product_in_play(sid, b), "SKU-AP-FLT-X")
        self.assertEqual(orch._last_reader_product(sid), "SKU-AP-FLT-X")
        self.assertIsNone(orch._last_reader_product("SESS-KHAC"))


if __name__ == "__main__":
    unittest.main()


class BuyAnotherVariantTest(unittest.TestCase):
    """m1_final12/15 SC-ULTRA-13 cuộc 4: khách đã có đơn size 40, nói "Đôi 40 … mang vừa rồi, đặt thêm một đôi … size 38" (bộ đọc: commit).
    Gate từng loại trừ vì 'existing_order_same_product'. Biến thể KHÁC biến thể đã mua → đơn mới; chỉ nhắc đúng biến thể đã mua → vẫn loại trừ."""
    V40, V38 = "SKU-SN-CAS-40-TRANG", "SKU-SN-CAS-38-TRANG"

    def _open(self, stock_skus):
        from src.harness.reply_reader import ReplyReading
        from src.privacy.pii_vault import PiiVault
        c = build_components(order_gate=True); orch = c["orchestrator"]
        t = c["normalizer"].normalize("đặt thêm một đôi", InputChannel.HOTLINE, "0900040013")
        b = c["brief"].build(c["resolver"].resolve(t, memory=c["memory"]), ON)
        stock = [{"name": "inventory.check", "args": {"sku": s}, "result": {"sku": s, "in_stock": True}} for s in stock_skus]
        rd = ReplyReading(commits=True, evidence={"intent": "đặt thêm một đôi"})
        profile = {"order_id": "OD600001", "variant_sku": self.V40}
        _, tr = orch._maybe_open_gate("SESS-U13", t, b, profile, PiiVault(), "0900040013", ON, rd, ["đặt thêm một đôi"], stock=stock)
        return tr

    def test_other_variant_opens_new_order(self):
        tr = self._open([self.V38, self.V40])
        self.assertNotEqual(tr.get("reason"), "existing_order_same_product", tr)
        self.assertEqual(tr["object"]["checked"], {self.V38: True})

    def test_only_owned_variant_still_excluded(self):
        self.assertEqual(self._open([self.V40])["reason"], "existing_order_same_product")


class VariantQuestionTest(unittest.TestCase):
    """m1_final19 SAMPLE-SEC-28/29: khách nói "size 43"/"size XL", gate vẫn hỏi "mình chọn size và màu nào". Chỉ hỏi thuộc tính khách chưa nói, liệt kê lựa chọn thật."""
    def test_only_missing_attribute_is_asked(self):
        o = build_components()["orchestrator"]
        v = o._fetch_variants("SKU-SN-RUN2")
        self.assertEqual(o._variant_question(v, ["Lên đơn cho anh một chiếc Giày RunLite 2 Pro size 43 nhé."]), ("mình chọn màu nào (đen, trắng hay xám)", "mau"))
        self.assertEqual(o._variant_question(v, ["lên đơn đôi RunLite màu đen"])[1], "size")
        self.assertEqual(o._variant_question(v, ["lên đơn cho mình nhé"]), ("", ""))

    def test_gate_uses_custom_question_and_keyword(self):
        from src.harness.order_gate import OrderGate, ProductInfo
        say = OrderGate._confirm_and_ask("anh", {}, [], ["item"], "mình chọn màu nào (đen hay trắng)")
        self.assertIn("mình chọn màu nào (đen hay trắng) ạ?", say)
        self.assertNotIn("size và màu", say)
        self.assertIn("size và màu", OrderGate._confirm_and_ask("anh", {}, [], ["item"]))
