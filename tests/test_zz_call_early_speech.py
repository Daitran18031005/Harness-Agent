"""Đọc sớm cụm đầu ở cuộc gọi thoại: chỉ cụm an toàn, chỉ một lần, câu cuối khác cụm đã đọc thì đọc lại cả câu."""
import queue
import unittest

from api.call_routes import _EarlyChunk, early_safe, remaining_after


def feed(text, step=3):
    q = queue.Queue()
    sink = _EarlyChunk(q)
    for i in range(0, len(text), step):
        sink(text[i:i + step])
    return [v for _, v in list(q.queue)]


class EarlySpeechTest(unittest.TestCase):
    def test_safe_opening_is_spoken_once(self):
        self.assertEqual(feed("Dạ, em hiểu rồi ạ chị Hoa. Máy AirPure Y giá 5.200.000đ ạ."), ["Dạ, em hiểu rồi ạ chị Hoa."])

    def test_risky_opening_waits_for_full_answer(self):
        for text in ("Dạ máy vẫn còn hàng ạ chị. Chị lấy không?", "Dạ giá 5.200.000đ ạ. Chị lấy không?",
                     "Dạ em đã lên đơn cho chị rồi ạ. Cảm ơn chị.", "Dạ em là nhân viên thật ạ. Chị cần gì?"):
            self.assertEqual(feed(text), [], text)

    def test_unfinished_chunk_is_not_spoken(self):
        self.assertEqual(feed("Dạ, em hiểu rồi ạ"), [])

    def test_retry_resets_buffer(self):
        q = queue.Queue()
        sink = _EarlyChunk(q)
        sink("Dạ, em hiểu")
        sink(None)
        sink("Dạ, em hiểu rồi ạ. Tiếp")
        self.assertEqual([v for _, v in list(q.queue)], ["Dạ, em hiểu rồi ạ."])

    def test_remaining_after(self):
        self.assertEqual(remaining_after("Dạ, em hiểu rồi ạ. Chị lấy không?", "Dạ, em hiểu rồi ạ."), ["Chị lấy không?"])
        # guardrail/lớp code thay câu: báo nói lại rồi đọc cả câu cuối
        self.assertEqual(remaining_after("Dạ em xin phép kiểm tra lại ạ.", "Dạ, em hiểu rồi ạ."),
                         ["Dạ em xin nói lại cho rõ ạ.", "Dạ em xin phép kiểm tra lại ạ."])
        self.assertEqual(remaining_after("Dạ có ạ. Chị lấy không?", None), ["Dạ có ạ.", "Chị lấy không?"])

    def test_early_safe(self):
        self.assertTrue(early_safe("Dạ, em hiểu rồi ạ."))
        self.assertFalse(early_safe("Dạ, SKU-AP-Y ạ."))
        self.assertFalse(early_safe("Dạ <PHONE_1> ạ."))


class SinkOnlyAfterToolsTest(unittest.TestCase):
    """Client: vòng đầu (chưa chạy tool) không đẩy text ra sink; vòng sau tool thì có."""

    def test_sink_gets_only_final_round_text(self):
        from types import SimpleNamespace as NS
        from src.llm import client as C

        def chunk(content=None, tool=None):
            return NS(usage=None, service_tier=None, choices=[NS(delta=NS(content=content, tool_calls=tool))])

        tool = [NS(index=0, id="c1", function=NS(name="inventory_check", arguments="{}"))]
        rounds = iter([[chunk("Để em xem"), chunk(tool=tool)], [chunk("Dạ, em hiểu ạ. "), chunk("Còn hàng ạ.")]])
        cl = C.LLMClient.__new__(C.LLMClient)
        cl.available, cl._tools, cl.cost_tracker = True, [], C.CostTracker()
        cl.stream_retries, cl.dropped_params, cl._last_prompt_tokens, cl.model, cl.max_tool_chars = 0, set(), 0, "gpt-4o-mini", 10**6
        cl._open_stream = lambda m, t: (next(rounds), False)
        got = []
        tok = C.TEXT_SINK.set(got.append)
        try:
            text, calls, _ = cl.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({"ok": True}, a), expect_tools=False)
        finally:
            C.TEXT_SINK.reset(tok)
        self.assertEqual("".join(got), "Dạ, em hiểu ạ. Còn hàng ạ.")
        self.assertEqual(text, "Dạ, em hiểu ạ. Còn hàng ạ.")

    def test_no_sink_when_code_will_replace_answer(self):
        """shortlist no_basis → orchestrator thay cả câu (_no_basis_reply): không đọc sớm câu của LLM (ca đo 28/11)."""
        from types import SimpleNamespace as NS
        from src.llm import client as C

        def chunk(content=None, tool=None):
            return NS(usage=None, service_tier=None, choices=[NS(delta=NS(content=content, tool_calls=tool))])

        tool = [NS(index=0, id="c1", function=NS(name="product__shortlist", arguments="{}"))]
        rounds = iter([[chunk(tool=tool)], [chunk("Dạ, em có một sản phẩm bình. "), chunk("Rất hợp ạ.")]])
        cl = C.LLMClient.__new__(C.LLMClient)
        cl.available, cl._tools, cl.cost_tracker = True, [], C.CostTracker()
        cl.stream_retries, cl.dropped_params, cl._last_prompt_tokens, cl.model, cl.max_tool_chars = 0, set(), 0, "gpt-4o-mini", 10**6
        cl._open_stream = lambda m, t: (next(rounds), False)
        got = []
        tok = C.TEXT_SINK.set(got.append)
        try:
            cl.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({"no_basis": True, "items": []}, a), expect_tools=False)
        finally:
            C.TEXT_SINK.reset(tok)
        self.assertEqual(got, [])


class AckTest(unittest.TestCase):
    def test_ack_only_for_read_only_tools(self):
        from api.call_routes import ack_for
        self.assertEqual(ack_for(["memory__search_policy"]), "Dạ để em xem quy định bên em cho mình ạ.")
        self.assertEqual(ack_for(["pricing__get_quote", "inventory__check"]), "Dạ để em kiểm tra giá cho mình ạ.")
        for names in (["order__create"], ["handoff__transfer"], ["pricing__get_quote", "order__update"], ["schedule__callback"], []):
            self.assertIsNone(ack_for(names), names)


if __name__ == "__main__":
    unittest.main()
