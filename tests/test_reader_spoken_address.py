"""Hotline 02/12: ASR "số mười hai đường nguyễn trãi", LLM chép "12 Nguyễn Trãi, ..." → verify từng bỏ địa chỉ, cổng đơn hỏi lại mãi."""
import unittest

from tests import _helpers  # noqa: F401
from src.harness.reply_reader import verify


class SpokenAddressTest(unittest.TestCase):
    def read(self, addr, text):
        return verify({"address": addr, "address_quote": text}, text).address

    def test_spoken_number_and_dropped_words_accepted(self):
        t = "do về số mười hai đường nguyễn trãi quận thanh xuân hà nội nha"
        self.assertEqual(self.read("12 Nguyễn Trãi, Quận Thanh Xuân, Hà Nội", t), "12 Nguyễn Trãi, Quận Thanh Xuân, Hà Nội")

    def test_wrong_number_or_invented_street_rejected(self):
        t = "mười hai nguyễn trãi quận thanh xuân"
        self.assertIsNone(self.read("15 Nguyễn Trãi", t))
        self.assertIsNone(self.read("12 Láng Hạ", t))


    def test_gate_counts_spoken_address_as_stated(self):
        from src.harness.order_gate import OrderGate, OrderDraft, OrderKnown, ProductInfo, GateState
        g, st = OrderGate(), GateState()
        st.texts = ["do về số mười hai đường nguyễn trãi quận thanh xuân hà nội nha"]
        f = g._fields(st, OrderDraft(sku="SKU-AP-Y", qty=1, address="12 Nguyễn Trãi, Quận Thanh Xuân, Hà Nội"),
                      OrderKnown(caller_phone="0977345678"), ProductInfo(name="AirPure Y"), lambda _t: False)
        self.assertEqual(f["address"].status, "stated")


if __name__ == "__main__":
    unittest.main()
