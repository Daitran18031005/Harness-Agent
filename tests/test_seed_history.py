"""Nạp `seed_history` theo định dạng BTC (giải đáp 11/2026): facts là list {field, value, as_of}, lấy as_of mới nhất."""
import unittest
from tests import _helpers  # noqa: F401
from src.eval.runner import ScenarioRunner


class _Mem:
    def __init__(self):
        self.facts, self.episodes = {}, []

    def set_profile_fact(self, cid, key, value, session_id="", observed_on=None):
        self.facts[key] = (value, observed_on)

    def add_episode(self, cid, ep):
        self.episodes.append(ep)


class SeedHistoryTest(unittest.TestCase):
    def test_btc_format_latest_as_of_wins(self):
        m = _Mem()
        ScenarioRunner._apply_seed_history(m, "C031", [
            {"session_id": "S2", "date": "2026-09-20", "channel": "zalo", "summary": "đổi địa chỉ", "outcome": "hen_goi_lai",
             "facts": [{"field": "address", "value": "5 Láng Hạ", "as_of": "2026-09-20"}]},
            {"session_id": "S1", "date": "2026-09-17", "channel": "phone", "summary": "Khách hỏi AP-X.", "outcome": "hen_goi_lai",
             "facts": [{"field": "interest_sku", "value": "SKU-AP-X", "as_of": "2026-09-17"},
                       {"field": "address", "value": "12 Nguyễn Trãi", "as_of": "2026-09-17"}]},
            {"session_id": "S3", "date": "2026-09-25", "channel": "phone", "summary": "Chỉ có tóm tắt.", "outcome": "hen_goi_lai"},
        ])
        self.assertEqual(m.facts["address"], ("5 Láng Hạ", "2026-09-20"))
        self.assertEqual(m.facts["product_advised"][0], "SKU-AP-X")
        self.assertEqual([e.session_id for e in m.episodes], ["S1", "S2", "S3"])          # theo thứ tự thời gian
        self.assertEqual([e.call_date for e in m.episodes], ["2026-09-17", "2026-09-20", "2026-09-25"])
        self.assertEqual(m.episodes[0].product_advised, "SKU-AP-X")
        self.assertEqual(m.episodes[2].summary, "Chỉ có tóm tắt.")


if __name__ == "__main__":
    unittest.main()
