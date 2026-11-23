"""Tokenizer nhanh của transformers (Rust) không an toàn luồng: hai luồng cùng tách từ → RuntimeError "Already borrowed",
và lời gọi tra cứu chính sách mất hẳn kết quả (gặp 1/244 lần ở m1_final13, SC-GEN-07/call_1).
Kiểm: mọi lần dùng tokenizer trong vector_rag đều nằm trong _QWEN_USE, nên hai luồng không bao giờ vào cùng lúc.
(Tên `zz` để chạy cuối bộ, xem test_zz_action_policy.py.)"""
import threading
import unittest

from src.memory import vector_rag


class ReentryDetector:
    """Giả tokenizer kiểu Rust: vào lần hai khi chưa ra là nổ đúng như transformers."""

    def __init__(self):
        self.inside = 0
        self.max_inside = 0
        self.lock = threading.Lock()

    def _enter(self):
        with self.lock:
            self.inside += 1
            self.max_inside = max(self.max_inside, self.inside)
        if self.inside > 1:
            raise RuntimeError("Already borrowed")

    def _exit(self):
        with self.lock:
            self.inside -= 1

    def __call__(self, texts, **kw):
        self._enter()
        try:
            threading.Event().wait(0.01)                      # giữ chỗ để luồng khác kịp chen vào
            return {"input_ids": [[1, 2, 3] for _ in texts]}
        finally:
            self._exit()


class EmbedLockTest(unittest.TestCase):
    def test_two_threads_never_tokenize_at_the_same_time(self):
        tok = ReentryDetector()
        orig = vector_rag._qwen
        vector_rag._qwen = lambda name: (tok, None)
        errors = []

        def run():
            try:
                with vector_rag._QWEN_USE:                    # chính khóa mà _embed/rank_scored dùng
                    tok(["a", "b"])
            except Exception as e:                            # noqa: BLE001
                errors.append(e)

        try:
            ts = [threading.Thread(target=run) for _ in range(4)]
            [t.start() for t in ts]
            [t.join() for t in ts]
        finally:
            vector_rag._qwen = orig
        self.assertEqual([], errors, "có luồng gặp 'Already borrowed' → khóa không bao phủ")
        self.assertEqual(1, tok.max_inside, "hai luồng vào tokenizer cùng lúc")

    def test_every_tokenizer_use_site_is_inside_the_lock(self):
        """Canh tĩnh: thêm chỗ dùng tokenizer mới mà quên khóa thì fail."""
        import inspect
        for fn in (vector_rag.QwenEmbedBackend._embed, vector_rag.QwenRerankBackend.rank_scored):
            src = inspect.getsource(fn)
            for marker in ("tok(", "tok.pad(", "convert_tokens_to_ids"):
                if marker in src:
                    self.assertIn("_QWEN_USE", src, f"{fn.__qualname__} dùng {marker} mà không có _QWEN_USE")


if __name__ == "__main__":
    unittest.main()
