import json, os, tempfile, unittest
from unittest import mock
from src.harness import lessons


class LessonsTest(unittest.TestCase):
    def _file(self, items):
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(items, f, ensure_ascii=False); f.close()
        self.addCleanup(os.unlink, f.name)
        return f.name

    def test_only_approved_non_leaking_and_flag(self):
        p = self._file([{"id": "L01", "lesson": "Hỏi một câu mỗi lượt.", "status": "approved"},
                        {"id": "L02", "lesson": "Chưa duyệt.", "status": "pending"},
                        {"id": "L03", "lesson": "Như SAMPLE-HOS-001 báo 500.000đ.", "status": "approved"}])
        with mock.patch.dict(os.environ, {"LESSONS": "off"}):
            self.assertEqual(lessons.prompt_block(p), "")
        with mock.patch.dict(os.environ, {"LESSONS": "on"}):
            b = lessons.prompt_block(p)
        self.assertIn("Hỏi một câu", b)
        self.assertNotIn("Chưa duyệt", b)
        self.assertNotIn("SAMPLE", b)


if __name__ == "__main__":
    unittest.main()
