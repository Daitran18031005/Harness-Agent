"""scripts/m1_final_report.py — thư mục không có shard thì phải thoát mã 2 và KHÔNG ghi gì (trước đây nó truncate full.jsonl của lần đo đã gộp)."""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.abspath(os.path.join(HERE, ".."))
SCRIPT = os.path.join(CODE, "scripts", "m1_final_report.py")


class NoShardGuardTest(unittest.TestCase):
    def run_script(self, root):
        return subprocess.run([sys.executable, SCRIPT, "--root", root], cwd=CODE, text=True,
                              capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})

    def test_empty_root_exits_2_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as root:
            p = self.run_script(root)
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
            self.assertEqual(os.listdir(root), [])

    def test_merged_run_dir_keeps_its_trace(self):
        """Thư mục kiểu runs/<run>/cmp/rN: chỉ có full.jsonl đã gộp, không có sample/ hay sN/."""
        with tempfile.TemporaryDirectory() as root:
            trace = os.path.join(root, "full.jsonl")
            with open(trace, "w", encoding="utf-8") as f:
                f.write('{"scenario_id": "SAMPLE-01", "call": "call_1", "turn": 1}\n')
            before = open(trace, encoding="utf-8").read()
            p = self.run_script(root)
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
            self.assertEqual(open(trace, encoding="utf-8").read(), before)
            self.assertEqual(sorted(os.listdir(root)), ["full.jsonl"])
            self.assertIn("reference_eval.py", p.stderr)      # chỉ sang lệnh chấm đúng


if __name__ == "__main__":
    unittest.main()
