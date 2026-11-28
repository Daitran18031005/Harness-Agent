"""Log JSON xoay vòng: mỗi dòng là JSON hợp lệ, che SĐT/CCCD, không gắn handler hai lần, tắt được."""
import json
import logging
import os
import tempfile
import unittest

from src.common.json_log import setup_json_log


class JsonLogTest(unittest.TestCase):
    def test_writes_masked_json_lines_once(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "h.jsonl")
        root = logging.getLogger("harness")
        before = list(root.handlers)
        try:
            self.assertEqual(setup_json_log(path), os.path.abspath(path))
            setup_json_log(path)                                   # gọi lại: không thêm handler
            added = [h for h in root.handlers if h not in before]
            self.assertEqual(len(added), 1)
            logging.getLogger("harness.test").warning("khách 0911000444 gửi CCCD 012345678901")
            for h in added:
                h.flush()
            rows = [json.loads(l) for l in open(path, encoding="utf-8")]
            self.assertEqual(rows[-1]["level"], "WARNING")
            self.assertEqual(rows[-1]["logger"], "harness.test")
            self.assertNotIn("0911000444", rows[-1]["msg"])
            self.assertNotIn("012345678901", rows[-1]["msg"])
        finally:
            for h in [h for h in root.handlers if h not in before]:
                root.removeHandler(h)
                h.close()

    def test_disabled_with_empty_path(self):
        self.assertEqual(setup_json_log(""), "")


if __name__ == "__main__":
    unittest.main()
