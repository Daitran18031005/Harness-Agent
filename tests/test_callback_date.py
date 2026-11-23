"""m1_final12 TEST-188: khách "nhờ tổng đài set lịch 9h sáng ngày thứ Hai 26/10 gọi lại", LLM chính gọi schedule.callback(callback_at=2026-10-19T09:00:00)."""
import unittest
from tests import _helpers  # noqa: F401
from src.harness.orchestrator import HarnessOrchestrator as H
from src.harness.reply_reader import callback_date

SAID = "Giờ Duy phải vào phòng họp gấp rồi, nhờ tổng đài set lịch 9h sáng ngày thứ Hai 26/10 gọi lại chốt đơn Combo AirPure Y + 2 màng lọc."


class _LLM:
    def __init__(self, out):
        self.out = out

    def complete_json(self, msgs):
        return self.out, {}


class CallbackDateTest(unittest.TestCase):
    def test_customer_date_replaces_llm_date_keeps_time(self):
        llm = _LLM({"date": "2026-10-26", "quote": "9h sáng ngày thứ Hai 26/10"})
        out = H._callback_on_customer_date({"callback_at": "2026-10-19T09:00:00"}, [SAID], "2026-10-15", llm)
        self.assertEqual(out["callback_at"], "2026-10-26T09:00:00")

    def test_unverified_quote_or_no_llm_keeps_args(self):
        bad = _LLM({"date": "2026-10-27", "quote": "9h sáng ngày thứ Hai 26/10"})           # số ngày 27 không có trong trích dẫn
        self.assertIsNone(callback_date(bad, SAID, "2026-10-15"))
        self.assertEqual(H._callback_on_customer_date({"callback_at": "2026-10-19T09:00:00"}, [SAID], "2026-10-15", None)["callback_at"], "2026-10-19T09:00:00")
        fake = _LLM({"date": "2026-10-26", "quote": "không có trong lời khách"})
        self.assertIsNone(callback_date(fake, SAID, "2026-10-15"))


if __name__ == "__main__":
    unittest.main()
