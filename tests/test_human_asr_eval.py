import unittest

from scripts.human_asr_eval import _diff, _turn_for

DLG = {"id": "T99", "turns": [{"idx": 1, "speaker": "A"}, {"idx": 2, "speaker": "C"}, {"idx": 3, "speaker": "A"}, {"idx": 4, "speaker": "C"}]}


class TurnMappingTest(unittest.TestCase):
    def test_idx_named_folder(self):
        self.assertEqual(_turn_for(DLG, "South_male", 4)["idx"], 4)
        with self.assertRaises(ValueError):
            _turn_for(DLG, "South_male", 3)          # idx 3 là lượt agent

    def test_kth_customer_turn_folder(self):
        self.assertEqual(_turn_for(DLG, "North_female", 2)["idx"], 4)
        with self.assertRaises(ValueError):
            _turn_for(DLG, "North_female", 3)


class DiffTest(unittest.TestCase):
    def test_groups_contiguous_edits(self):
        self.assertEqual(_diff("a b c d".split(), "a x y d".split()), ["b c → x y"])
        self.assertEqual(_diff("a b".split(), "a b c".split()), ["∅ → c"])
        self.assertEqual(_diff("a b".split(), "a b".split()), [])


if __name__ == "__main__":
    unittest.main()
