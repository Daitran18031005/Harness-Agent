"""Luật gán nhãn entity của scripts/fill_entities.py: chỉ gắn khi con số ĐƯỢC ĐỌC trong lượt đó."""
import importlib.util
import os
import sys
import unittest

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)
_spec = importlib.util.spec_from_file_location("fill_entities", os.path.join(CODE, "scripts", "fill_entities.py"))
fe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fe)


class FillEntitiesTest(unittest.TestCase):
    def dialogue(self, *texts, entities=None):
        return {"id": "X", "entities": dict(entities or {}),
                "turns": [{"idx": i + 1, "speaker": "A", "text": t, "entities": {}} for i, t in enumerate(texts)]}

    def test_labels_only_the_numbers_actually_spoken(self):
        d = self.dialogue("giá bốn triệu tám trăm chín mươi nghìn ạ", "dạ em ghi nhận")
        fe.fill(d, {"price_vnd": 4890000, "budget_vnd": 7000000})
        self.assertEqual(d["turns"][0]["entities"], {"price_vnd": 4890000})     # budget không ai đọc → không gắn
        self.assertEqual(d["turns"][1]["entities"], {})
        self.assertEqual(d["entities"], {"price_vnd": 4890000})

    def test_phone_is_matched_in_spoken_form(self):
        d = self.dialogue("em xác nhận số không chín tám một hai ba không không không một ạ")
        fe.fill(d, {"phone": "0981230001"})
        self.assertEqual(d["turns"][0]["entities"], {"phone": "0981230001"})

    def test_existing_dialogue_labels_win(self):
        d = self.dialogue("giá bốn triệu tám trăm chín mươi nghìn", entities={"price_vnd": 5200000})
        fe.fill(d, {"price_vnd": 4890000})
        self.assertEqual(d["entities"]["price_vnd"], 5200000)                   # nhãn có sẵn không bị ghi đè
        self.assertEqual(d["turns"][0]["entities"], {"price_vnd": 4890000})

    def test_facts_of_keeps_only_numbers_and_phone(self):
        facts = fe.facts_of({"customer_phone": "0981230001",
                             "calls": {"call_1": {"facts_established": {"price_quoted_vnd": 4890000, "in_stock": True,
                                                                        "product_advised": "SKU-AP-X", "room_area_m2": 25}}}})
        self.assertEqual(facts, {"price_vnd": 4890000, "room_area_m2": 25, "phone": "0981230001"})


if __name__ == "__main__":
    unittest.main()
