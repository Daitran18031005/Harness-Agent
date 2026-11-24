import time
"""Bước 2 — LLMClient stream + số đo thật (B1, N3). Dùng client OpenAI GIẢ, không gọi mạng."""
import unittest
from types import SimpleNamespace as NS
from tests import _helpers  # noqa: F401
from src.llm.client import LLMClient


def _tc_delta(index, id=None, name=None, arguments=None):
    return NS(index=index, id=id, function=NS(name=name, arguments=arguments))


def _chunk(content=None, tool_calls=None, usage=None, with_choice=True):
    choices = [NS(delta=NS(content=content, tool_calls=tool_calls))] if with_choice else []
    return NS(choices=choices, usage=usage)


class FakeCompletions:
    def __init__(self, rounds):
        self.rounds = list(rounds)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        r = self.rounds.pop(0)
        return r if hasattr(r, "choices") else iter(r)


def make_client(rounds, **kw):
    c = LLMClient(**kw)
    fake = FakeCompletions(rounds)
    c._client = NS(chat=NS(completions=fake))
    c.available = True
    return c, fake


class LLMClientStreamTest(unittest.TestCase):
    def test_tool_call_assembled_from_stream_and_executed_args_logged(self):
        rounds = [
            [  # vòng 1: tool call bị cắt thành nhiều delta
                _chunk(tool_calls=[_tc_delta(0, id="call_1", name="inventory__check", arguments="")]),
                _chunk(tool_calls=[_tc_delta(0, arguments='{"sku": "SKU-')]),
                _chunk(tool_calls=[_tc_delta(0, arguments='AP-Y"}')]),
                _chunk(with_choice=False, usage=NS(prompt_tokens=100, completion_tokens=10)),
            ],
            [  # vòng 2: câu trả lời cuối
                _chunk(content="Dạ "), _chunk(content="còn hàng ạ."),
                _chunk(with_choice=False, usage=NS(prompt_tokens=150, completion_tokens=8)),
            ],
        ]
        client, fake = make_client(rounds, temperature=0, seed=7)
        seen = {}

        def executor(name, args):
            seen["args"] = args
            return {"in_stock": True}, {**args, "on": "2026-10-17"}  # tham số THỰC SỰ đã chạy

        timing = {}
        text, log, cost = client.chat_with_tools([{"role": "user", "content": "còn hàng không"}], executor, timing=timing)

        self.assertEqual(text, "Dạ còn hàng ạ.")
        self.assertEqual(seen["args"], {"sku": "SKU-AP-Y"})
        self.assertEqual(log[0]["name"], "inventory.check")            # '__' -> '.'
        self.assertEqual(log[0]["args"], {"sku": "SKU-AP-Y", "on": "2026-10-17"})  # N3
        self.assertEqual(cost["prompt_tokens"], 250)
        self.assertEqual(cost["completion_tokens"], 18)
        self.assertEqual(cost["llm_calls"], 2)
        self.assertEqual(timing["llm_calls"], 2)
        self.assertLessEqual(timing["ttft_ms"], timing["total_ms"])
        self.assertTrue(all(k["stream"] is True and k["temperature"] == 0 and k["seed"] == 7 for k in fake.calls))
        self.assertTrue(all(k["stream_options"] == {"include_usage": True} for k in fake.calls))

    def test_no_tool_first_round_gets_nudged_once(self):
        rounds = [
            [_chunk(content="Để em kiểm tra."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))],
            [_chunk(content="Dạ xong ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=20, completion_tokens=3))],
        ]
        client, fake = make_client(rounds)
        text, log, cost = client.chat_with_tools([{"role": "user", "content": "alo"}], lambda n, a: ({}, a))
        self.assertEqual(text, "Dạ xong ạ.")
        self.assertEqual(cost["llm_calls"], 2)
        self.assertEqual(len(fake.calls), 2)

    def test_unavailable_raises(self):
        from src.llm.client import LLMUnavailable
        c = LLMClient()
        c.available = False
        with self.assertRaises(LLMUnavailable):
            c.chat_with_tools([], lambda n, a: ({}, a))


class MeasureLatencyTest(unittest.TestCase):
    def test_no_llm_ttft_equals_total(self):
        from src.tracing.tracer import measure_latency
        lat = measure_latency(10.0, 10.25, None)
        self.assertEqual(lat, {"ttft_ms": 250, "total_ms": 250})

    def test_llm_ttft_includes_pre_llm_time_and_is_capped(self):
        from src.tracing.tracer import measure_latency
        lat = measure_latency(10.0, 12.0, {"started_at": 10.1, "ttft_ms": 600, "total_ms": 1800})
        self.assertEqual(lat, {"ttft_ms": 700, "total_ms": 2000})


class RaisingThenOk:
    """Client giả: lần gọi đầu ném lỗi 'unsupported parameter', các lần sau trả stream."""
    def __init__(self, error, rounds):
        self.error, self.rounds, self.calls = error, list(rounds), []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if len(self.calls) == 1 and self.error:
            raise self.error
        r = self.rounds.pop(0)
        return r if hasattr(r, "choices") else iter(r)


class ApiError(Exception):
    def __init__(self, message, param=None):
        super().__init__(message)
        self.param = param


def _final_text_round(text="Dạ ok ạ.", usage=None):
    return [_chunk(content=text), _chunk(with_choice=False, usage=usage or NS(prompt_tokens=5, completion_tokens=2))]


class MultiProviderTest(unittest.TestCase):  # bước 2b
    def test_profiles(self):
        from src.llm.model_profiles import profile_for
        self.assertTrue(profile_for("gpt-4o-mini").supports_temperature)
        self.assertEqual(profile_for("gpt-4o-mini").token_param, "max_tokens")
        luna = profile_for("gpt-6-luna")
        self.assertFalse(luna.supports_temperature)
        self.assertEqual(luna.token_param, "max_completion_tokens")
        self.assertTrue(luna.is_reasoning)
        self.assertFalse(profile_for("o3-mini").supports_temperature)

    def test_temperature_dropped_up_front_for_reasoning_model(self):
        client, fake = make_client([_final_text_round(), _final_text_round()], model="gpt-6-luna", temperature=0, seed=3, max_output_tokens=900)
        client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a))
        sent = fake.calls[0]
        self.assertNotIn("temperature", sent)
        self.assertNotIn("max_tokens", sent)
        self.assertEqual(sent["max_completion_tokens"], 900)
        self.assertEqual(sent["seed"], 3)

    def test_chat_model_keeps_temperature_and_max_tokens(self):
        client, fake = make_client([_final_text_round(), _final_text_round()], model="gpt-4o-mini", temperature=0, max_output_tokens=500)
        client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a))
        self.assertEqual(fake.calls[0]["temperature"], 0)
        self.assertEqual(fake.calls[0]["max_tokens"], 500)

    def test_unknown_model_learns_unsupported_param_and_retries(self):
        client = LLMClient(model="vendor-x-1", temperature=0.2, seed=5)
        fake = RaisingThenOk(ApiError("Unsupported parameter: 'temperature' is not supported with this model.", param="temperature"),
                             [_final_text_round(), _final_text_round()])
        client._client = NS(chat=NS(completions=fake))
        client.available = True
        text, _, _ = client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a))
        self.assertEqual(text, "Dạ ok ạ.")
        self.assertEqual(len(fake.calls), 3)  # lỗi + thử lại + 1 lần nhắc gọi tool
        self.assertIn("temperature", fake.calls[0])
        self.assertNotIn("temperature", fake.calls[1])
        self.assertIn("temperature", client.dropped_params)

    def test_error_message_without_param_attr_is_parsed(self):
        client = LLMClient(model="vendor-x-1", seed=5)
        fake = RaisingThenOk(Exception("Unsupported value: 'seed' does not support 5 with this model."), [_final_text_round(), _final_text_round()])
        client._client = NS(chat=NS(completions=fake))
        client.available = True
        client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a))
        self.assertNotIn("seed", fake.calls[1])

    def test_max_tokens_rejected_switches_to_max_completion_tokens(self):
        client = LLMClient(model="vendor-x-1", max_output_tokens=300)
        fake = RaisingThenOk(ApiError("Unsupported parameter: 'max_tokens' is not supported with this model. Use 'max_completion_tokens'.", param="max_tokens"),
                             [_final_text_round(), _final_text_round()])
        client._client = NS(chat=NS(completions=fake))
        client.available = True
        client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a))
        self.assertNotIn("max_tokens", fake.calls[1])
        self.assertEqual(fake.calls[1]["max_completion_tokens"], 300)

    def test_other_errors_are_raised(self):
        client = LLMClient(model="gpt-4o-mini")
        fake = RaisingThenOk(Exception("Rate limit reached"), [_final_text_round(), _final_text_round()])
        client._client = NS(chat=NS(completions=fake))
        client.available = True
        with self.assertRaises(Exception):
            client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a))

    def test_reasoning_tokens_recorded(self):
        usage = NS(prompt_tokens=100, completion_tokens=400, completion_tokens_details=NS(reasoning_tokens=350))
        client, _ = make_client([_final_text_round(usage=usage), _final_text_round()], model="gpt-6-luna")
        _, _, cost = client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a))
        self.assertEqual(cost["reasoning_tokens"], 350)
        self.assertEqual(cost["completion_tokens"], 402)  # 2 vòng (có 1 lần nhắc gọi tool)

    def test_judge_must_differ_from_agent(self):
        from src.llm.model_profiles import assert_distinct_judge, JudgeModelConflict
        with self.assertRaises(JudgeModelConflict):
            assert_distinct_judge("gpt-4o-mini", "GPT-4o-mini")
        with self.assertRaises(JudgeModelConflict):
            assert_distinct_judge("gpt-4o", "gpt-4o-2024-08-06")
        assert_distinct_judge("gpt-4o-mini", "gpt-6-luna")  # không ném lỗi


class PricingAndEffortTest(unittest.TestCase):  # giá judge + reasoning_effort (bước 14b nền)
    def test_pricing_file_has_luna_flagged_for_verification(self):
        from src.llm.cost_tracker import load_pricing
        t = load_pricing()
        inp, out, needs, source = t["models"]["gpt-6-luna"]
        self.assertEqual((inp, out), (0.10, 0.50))
        self.assertTrue(needs)                                   # cần đối chiếu giá OpenAI chính thức
        self.assertIn("OpenRouter", source)
        self.assertIn("2026-10-20", source)

    def test_cost_uses_per_million_prices_and_marks_unverified(self):
        from src.llm.cost_tracker import CostTracker
        c = CostTracker().record_turn("gpt-6-luna", 1_000_000, 1_000_000)
        self.assertAlmostEqual(c["usd_cost"], 0.60, places=6)     # 0.10 + 0.50
        self.assertFalse(c["pricing_verified"])
        c2 = CostTracker().record_turn("gpt-4o-mini", 1_000_000, 1_000_000)
        self.assertAlmostEqual(c2["usd_cost"], 0.75, places=6)    # 0.15 + 0.60
        self.assertTrue(c2["pricing_verified"])

    def test_dated_model_name_and_unknown_model(self):
        from src.llm.cost_tracker import CostTracker
        self.assertAlmostEqual(CostTracker().record_turn("gpt-4o-mini-2024-07-18", 1_000_000, 0)["usd_cost"], 0.15, places=6)
        unknown = CostTracker().record_turn("vendor-zzz", 1_000_000, 0)
        self.assertFalse(unknown["pricing_verified"])

    def test_missing_pricing_file_falls_back(self):
        from src.llm.cost_tracker import load_pricing
        t = load_pricing("khong_ton_tai.yaml")
        self.assertIn("gpt-6-luna", t["models"])

    def test_reasoning_effort_only_for_reasoning_models_and_dropped_on_reject(self):
        client, fake = make_client([_final_text_round(), _final_text_round()], model="gpt-6-luna", reasoning_effort="low", seed=1)
        client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a))
        self.assertEqual(fake.calls[0]["reasoning_effort"], "low")
        self.assertEqual(fake.calls[0]["seed"], 1)
        self.assertNotIn("temperature", fake.calls[0])
        client2, fake2 = make_client([_final_text_round(), _final_text_round()], model="gpt-4o-mini", reasoning_effort="low")
        client2.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a))
        self.assertNotIn("reasoning_effort", fake2.calls[0])
        c3 = LLMClient(model="gpt-6-luna", reasoning_effort="high")
        f3 = RaisingThenOk(ApiError("Unsupported parameter: 'reasoning_effort'", param="reasoning_effort"), [_final_text_round(), _final_text_round()])
        c3._client = NS(chat=NS(completions=f3))
        c3.available = True
        c3.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a))
        self.assertNotIn("reasoning_effort", f3.calls[1])


class LatencyBreakdownAndCacheTest(unittest.TestCase):
    """3(b): đo số vòng LLM trước token đầu tiên, thời gian tool, và token prompt được cache."""

    def test_timing_breakdown_with_one_tool_round(self):
        rounds = [
            [_chunk(tool_calls=[_tc_delta(0, id="c1", name="inventory__check", arguments='{"sku": "SKU-AP-Y"}')]),
             _chunk(with_choice=False, usage=NS(prompt_tokens=2000, completion_tokens=10,
                                                 prompt_tokens_details=NS(cached_tokens=0)))],
            [_chunk(content="Dạ còn hàng ạ."),
             _chunk(with_choice=False, usage=NS(prompt_tokens=2100, completion_tokens=8,
                                                 prompt_tokens_details=NS(cached_tokens=1536)))],
        ]
        client, _ = make_client(rounds)
        timing = {}
        client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({"in_stock": True}, a), timing=timing)
        self.assertEqual(timing["rounds_before_first_token"], 1)
        self.assertEqual(len(timing["round_ms"]), 2)
        self.assertIn("tool_ms", timing)
        self.assertLessEqual(timing["final_round_ttft_ms"], timing["ttft_ms"])
        self.assertEqual((timing["prompt_tokens"], timing["cached_tokens"]), (4100, 1536))

    def test_no_tool_round_means_zero_rounds_before_first_token(self):
        client, _ = make_client([[_chunk(content="Dạ chào ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))],
                                 [_chunk(content="Dạ chào ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))]])
        timing = {}
        client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a), timing=timing)
        self.assertEqual(timing["rounds_before_first_token"], 1)           # mặc định: 1 lần nhắc gọi tool (nudge) trước câu trả lời cuối
        client, _ = make_client([[_chunk(content="Dạ chào ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))]])
        timing = {}
        client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a), timing=timing, expect_tools=False)
        self.assertEqual(timing["rounds_before_first_token"], 0)           # dữ liệu đã tra sẵn (expect_tools=False): trả lời thẳng, không tốn vòng nhắc

    def test_read_only_tools_in_one_round_run_concurrently_in_order(self):
        """PARALLEL_TOOLS: hai tool chỉ đọc cùng vòng chạy đồng thời (tổng ≈ 1 lần chờ), log giữ thứ tự model gọi; có tool ghi thì tuần tự."""
        import threading
        def rounds(second):
            return [[_chunk(tool_calls=[_tc_delta(0, id="a", name="inventory__check", arguments='{"sku": "SKU-A"}'),
                                        _tc_delta(1, id="b", name=second, arguments='{"sku": "SKU-B"}')]),
                     _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))],
                    [_chunk(content="Dạ còn hàng ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))]]
        ro = frozenset({"inventory.check", "pricing.get_quote"})
        for second, expect_overlap in (("pricing__get_quote", True), ("order__create", False)):
            live, peak, lock = [0], [0], threading.Lock()
            def slow(name, args):
                with lock:
                    live[0] += 1; peak[0] = max(peak[0], live[0])
                time.sleep(0.05)
                with lock:
                    live[0] -= 1
                return {"ok": name}, args
            client, _ = make_client(rounds(second))
            _, log, _ = client.chat_with_tools([{"role": "user", "content": "x"}], slow, parallel_tools=ro, expect_tools=False)
            self.assertEqual([c["name"] for c in log], ["inventory.check", second.replace("__", ".")])
            self.assertEqual(peak[0] == 2, expect_overlap)

    def test_promise_to_look_up_without_a_tool_call_is_nudged_once(self):
        """Agent nói "để em kiểm tra" mà không gọi tool → kể cả khi dữ liệu đã tra sẵn (expect_tools=False) vẫn nhắc đúng MỘT lần."""
        promise = [_chunk(content="Dạ để em kiểm tra giúp chị ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))]
        final = [_chunk(content="Dạ còn hàng ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))]
        client, _ = make_client([promise, final])
        timing = {}
        text, _, _ = client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a), timing=timing, expect_tools=False)
        self.assertEqual((text, timing["rounds_before_first_token"]), ("Dạ còn hàng ạ.", 1))

    def test_cached_tokens_are_priced_at_cached_rate(self):
        from src.llm.cost_tracker import CostTracker
        plain = CostTracker().record_turn("gpt-4o-mini", 2_000_000, 0)
        cached = CostTracker().record_turn("gpt-4o-mini", 2_000_000, 0, cached_tokens=1_000_000)
        self.assertAlmostEqual(plain["usd_cost"], 0.30, places=6)
        self.assertAlmostEqual(cached["usd_cost"], 0.15 + 0.075, places=6)   # 1M giá thường + 1M giá cache
        self.assertEqual(cached["cached_tokens"], 1_000_000)

    def test_cached_tokens_never_exceed_prompt(self):
        from src.llm.cost_tracker import CostTracker
        c = CostTracker().record_turn("gpt-4o-mini", 100, 0, cached_tokens=999)
        self.assertEqual(c["cached_tokens"], 100)


class CompleteJsonTest(unittest.TestCase):  # bộ trích slot khó (bước 9) gọi LLM qua complete_json
    @staticmethod
    def _response(content, prompt=40, completion=12, reasoning=0):
        usage = NS(prompt_tokens=prompt, completion_tokens=completion, completion_tokens_details=NS(reasoning_tokens=reasoning))
        return NS(choices=[NS(message=NS(content=content))], usage=usage)

    class _Completions:
        def __init__(self, responses):
            self.responses, self.calls = list(responses), []

        def create(self, **kwargs):
            self.calls.append(kwargs)
            r = self.responses.pop(0)
            if isinstance(r, Exception):
                raise r
            return r

    def _client(self, responses, **kw):
        c = LLMClient(**kw)
        fake = self._Completions(responses)
        c._client = NS(chat=NS(completions=fake))
        c.available = True
        return c, fake

    def test_prompt_cache_key_and_cached_json_tokens_behind_flag(self):
        """PROMPT_CACHE_ORDER: cùng system prompt → cùng prompt_cache_key; token cache của lời gọi JSON được ghi và tính giá cache. Tắt cờ: không gửi khóa."""
        from unittest import mock
        import src.llm.client as client_mod
        resp = lambda: NS(choices=[NS(message=NS(content="{}"))],
                          usage=NS(prompt_tokens=2000, completion_tokens=10, completion_tokens_details=None, prompt_tokens_details=NS(cached_tokens=1536)))
        msgs = lambda sysp, user: [{"role": "system", "content": sysp}, {"role": "user", "content": user}]
        with mock.patch.object(client_mod, "PROMPT_CACHE_ORDER", True):
            c, fake = self._client([resp(), resp(), resp()], model="gpt-4o-mini")
            _, cost = c.complete_json(msgs("QUY TẮC A", "lời 1"))
            c.complete_json(msgs("QUY TẮC A", "lời 2"))
            c.complete_json(msgs("QUY TẮC B", "lời 1"))
            keys = [k.get("prompt_cache_key") for k in fake.calls]
            self.assertTrue(keys[0] and keys[0] == keys[1] != keys[2])
            self.assertEqual((cost["prompt_tokens"], cost["cached_tokens"]), (2000, 1536))
            full = client_mod.CostTracker().record_turn("gpt-4o-mini", 2000, 10)["usd_cost"]
            self.assertLess(cost["usd_cost"], full)
        with mock.patch.object(client_mod, "PROMPT_CACHE_ORDER", False):
            c, fake = self._client([resp()], model="gpt-4o-mini")
            _, cost = c.complete_json(msgs("QUY TẮC A", "lời 1"))
        self.assertNotIn("prompt_cache_key", fake.calls[0])
        self.assertEqual(cost["cached_tokens"], 1536)                       # trace vẫn thấy token cache khi tắt cờ (chỉ không đổi cách tính giá)

    def test_returns_parsed_dict_and_cost_non_stream_json_mode(self):
        c, fake = self._client([self._response('{"blocker": "can hoi chong"}', reasoning=5)], model="gpt-6-luna", seed=1)
        data, cost = c.complete_json([{"role": "user", "content": "x"}])
        self.assertEqual(data, {"blocker": "can hoi chong"})
        self.assertEqual((cost["prompt_tokens"], cost["completion_tokens"], cost["reasoning_tokens"], cost["llm_calls"]), (40, 12, 5, 1))
        sent = fake.calls[0]
        self.assertNotIn("stream", sent)
        self.assertNotIn("temperature", sent)
        self.assertEqual(sent["response_format"], {"type": "json_object"})
        self.assertNotIn("tools", sent)

    def test_unsupported_response_format_is_dropped_and_retried(self):
        c, fake = self._client([ApiError("Unsupported parameter: 'response_format'", param="response_format"), self._response("{}")], model="vendor-x-1")
        data, _ = c.complete_json([{"role": "user", "content": "x"}])
        self.assertEqual(data, {})
        self.assertIn("response_format", fake.calls[0])
        self.assertNotIn("response_format", fake.calls[1])

    def test_bad_json_or_non_object_raises_llm_unavailable(self):
        from src.llm.client import LLMUnavailable
        for bad in ("not json", "[1, 2]"):
            c, _ = self._client([self._response(bad)])
            with self.assertRaises(LLMUnavailable):
                c.complete_json([{"role": "user", "content": "x"}])

    def test_network_error_raises_llm_unavailable(self):
        from src.llm.client import LLMUnavailable
        c, _ = self._client([RuntimeError("down")])
        with self.assertRaises(LLMUnavailable):
            c.complete_json([{"role": "user", "content": "x"}])

    def test_unavailable_client(self):
        from src.llm.client import LLMUnavailable
        c = LLMClient()
        c.available = False
        with self.assertRaises(LLMUnavailable):
            c.complete_json([])


class StripInternalTest(unittest.TestCase):  # N15
    def test_recursive_strip_returns_copy(self):
        from src.tools.mcp_gateway import strip_internal
        src = {"final_price_vnd": 1, "_internal_price_floor_vnd": 2, "items": [{"sku": "A", "_note": "x"}], "n": {"_a": 1, "b": 2}}
        out = strip_internal(src)
        self.assertEqual(out, {"final_price_vnd": 1, "items": [{"sku": "A"}], "n": {"b": 2}})
        self.assertIn("_internal_price_floor_vnd", src)  # bản gốc không bị sửa

    def test_gateway_results_and_audit_have_no_internal_fields(self):
        from src.tools.mcp_gateway import MCPToolGateway, CRMTool, CatalogPricingTool, OrderCallbackTool
        gw = MCPToolGateway(CRMTool(), CatalogPricingTool(), OrderCallbackTool())
        res = gw.execute_tool("pricing.get_quote", {"sku": "SKU-AP-Y", "on": "2026-10-15"}, caller="HarnessOrchestrator")
        self.assertFalse([k for k in res if k.startswith("_")])
        self.assertNotIn("_internal", str(gw.audit_log))

    def test_llm_branch_trace_has_no_internal_fields(self):
        from tests._helpers import build_components
        from tests.test_orchestrator import FakeLLM
        from src.channels.normalizer import InputChannel
        c = build_components()
        orch = c["orchestrator"]
        orch.llm_client = FakeLLM({"calls": [("pricing.get_quote", {"sku": "SKU-AP-Y"})], "text": "Dạ giá 5.200.000đ ạ."})
        t = c["normalizer"].normalize("alo", InputChannel.HOTLINE, "0984726714")
        b = c["brief"].build(c["resolver"].resolve(t), "2026-10-15")
        _, tool_calls, _ = orch.process_turn(t, b, current_date="2026-10-15")
        self.assertNotIn("_internal", str(tool_calls))


if __name__ == "__main__":
    unittest.main()


class HedgeAndLazyNudgeTest(unittest.TestCase):
    """Sửa độ trễ 2026-11-13: hedged request (gửi bản sao khi chưa có gói đầu) và quyết định vòng nhắc lúc vòng đầu xong."""

    def _slow_then_fast(self, delays):
        import time as _t

        class Stream:
            def __init__(self, delay, text):
                self.delay, self.text, self.closed = delay, text, False

            def __iter__(self):
                _t.sleep(self.delay)
                yield _chunk(content=self.text)
                yield _chunk(with_choice=False, usage=NS(prompt_tokens=100, completion_tokens=5))

            def close(self):
                self.closed = True
        made = []

        def create(**kw):
            s = Stream(*delays[len(made)])
            made.append(s)
            return s
        c = LLMClient()
        c._client = NS(chat=NS(completions=NS(create=create)))
        c.available = True
        return c, made

    def test_hedge_uses_whichever_first_chunk_arrives_first_and_bills_the_copy(self):
        c, made = self._slow_then_fast([(0.6, "chậm"), (0.0, "nhanh")])
        c.hedge_ms = 50
        timing = {}
        text, _, cost = c.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a), timing=timing, expect_tools=False)
        self.assertEqual(text, "nhanh")
        self.assertEqual(len(made), 2)
        self.assertEqual(timing["hedged_rounds"], 1)
        self.assertEqual(cost["prompt_tokens"], 200)            # bản sao bị đóng vẫn tính tiền prompt

    def test_no_hedge_when_first_chunk_is_fast_or_hedging_off(self):
        for hedge in (500, 0):
            c, made = self._slow_then_fast([(0.0, "một")])
            c.hedge_ms = hedge
            timing = {}
            text, _, _ = c.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a), timing=timing, expect_tools=False)
            self.assertEqual((text, len(made), timing["hedged_rounds"]), ("một", 1, 0))

    def test_expect_tools_callable_is_asked_only_when_first_round_has_no_tool(self):
        rounds = [[_chunk(content="Dạ vâng ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))]]
        client, fake = make_client(rounds)
        asked = []
        timing = {}
        text, _, _ = client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a), timing=timing,
                                            expect_tools=lambda: asked.append(1) or False)
        self.assertEqual((text, len(fake.calls), len(asked), timing["nudged"]), ("Dạ vâng ạ.", 1, 1, False))


class ReadingNeedsNothingTest(unittest.TestCase):
    def test_only_a_reading_with_no_request_skips_the_nudge(self):
        from src.harness.orchestrator import reading_needs_nothing
        from src.harness.reply_reader import ReplyReading
        self.assertFalse(reading_needs_nothing(None))
        self.assertTrue(reading_needs_nothing(ReplyReading()))
        for kw in ({"asks_question": True}, {"price_topic": True}, {"commits": True}, {"asks_transfer": True}, {"stance": "agree"},
                   {"product_sku": "SKU-AP-X"}, {"qty": 2}, {"address": "12 Lê Lợi"}, {"affirmed": ["recipient_phone"]}):
            self.assertFalse(reading_needs_nothing(ReplyReading(**kw)), kw)


class JsonHedgeTest(unittest.TestCase):
    def test_slow_json_call_is_hedged_and_loser_is_billed(self):
        import time as _t
        delays = [0.5, 0.0]
        made = []

        def create(**kw):
            d = delays[len(made)]
            made.append(d)
            _t.sleep(d)
            return NS(usage=NS(prompt_tokens=1000, completion_tokens=100, completion_tokens_details=None),
                      choices=[NS(message=NS(content='{"who": %d}' % (len(made) - 1)))])
        c = LLMClient()
        c._client = NS(chat=NS(completions=NS(create=create)))
        c.available = True
        c.json_hedge_ms = 50
        before = c.cost_tracker.cumulative_usd_cost
        data, cost = c.complete_json([{"role": "user", "content": "x"}])
        self.assertEqual((data, len(made), c.json_hedged_calls), ({"who": 1}, 2, 1))     # bản sao (nhanh) thắng
        _t.sleep(0.7)                                                                      # bản thua chạy xong → tiền được cộng
        self.assertGreater(c.cost_tracker.cumulative_usd_cost - before, cost["usd_cost"] * 1.5)


class JsonTruncationTest(unittest.TestCase):
    def test_truncated_json_is_unreadable_and_reader_gets_the_cap(self):
        from src.llm.client import LLMUnavailable
        from src.harness import reply_reader as RR
        sent = []

        def create(**kw):
            sent.append(kw)
            return NS(usage=NS(prompt_tokens=10, completion_tokens=5, completion_tokens_details=None),
                      choices=[NS(finish_reason="length", message=NS(content='{"stance":"agr'))])
        c = LLMClient()
        c._client = NS(chat=NS(completions=NS(create=create)))
        c.available = True
        with self.assertRaises(LLMUnavailable):
            c.complete_json([{"role": "user", "content": "x"}], max_tokens=5)
        self.assertIsNone(RR.read_reply(c, "ok lấy luôn", "Anh lấy không ạ?"))          # bị cắt → không đọc được, không đoán
        self.assertEqual(sent[-1][c._token_param], RR.READER_MAX_TOKENS)


class ParallelRequiredToolsTest(unittest.TestCase):
    def test_forced_tool_call_replaces_nudge_round(self):
        """PARALLEL_REQUIRED_TOOLS (17/11): vòng đầu không gọi tool (lẽ ra bị nhắc) → dùng lời gọi tool của yêu cầu song song, không tốn vòng nhắc."""
        from concurrent.futures import Future
        from unittest import mock
        import src.llm.client as C
        answer = [_chunk(content="Dạ chính sách là 14 ngày ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))]
        final = [_chunk(content="Dạ đổi trả trong 7 ngày ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))]
        client, _ = make_client([answer, final])
        forced = Future()
        forced.set_result(NS(choices=[NS(message=NS(tool_calls=[NS(id="r1", function=NS(name="search_policy", arguments='{"query": "đổi trả"}'))]))]))
        seen = []
        with mock.patch.object(C, "PARALLEL_REQUIRED_TOOLS", True), mock.patch.object(type(client), "_submit_required", lambda self, m, t: forced):
            timing = {}
            text, log, _ = client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: (seen.append(n) or {"chunks": []}, a),
                                                  timing=timing, tools_override=[{"type": "function", "function": {"name": "search_policy"}}])
        self.assertEqual(seen, ["search_policy"])
        self.assertEqual(text, "Dạ đổi trả trong 7 ngày ạ.")
        self.assertEqual(timing["rounds_before_first_token"], 1)          # 1 vòng (đã có lời gọi tool) thay vì vòng đầu + vòng nhắc + vòng tool

    def test_flag_off_never_submits(self):
        from unittest import mock
        import src.llm.client as C
        client, _ = make_client([[_chunk(content="Dạ chào ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))]])
        with mock.patch.object(C, "PARALLEL_REQUIRED_TOOLS", False), mock.patch.object(type(client), "_submit_required", side_effect=AssertionError):
            client.chat_with_tools([{"role": "user", "content": "x"}], lambda n, a: ({}, a), expect_tools=False)


class FastPricingTest(unittest.TestCase):
    def test_fast_tier_uses_fast_prices(self):
        """LLM_SERVICE_TIER=fast → sổ chi phí tính giá bảng 'fast' (gpt-4o-mini 0,25 / 1,00), không phải giá thường."""
        import os
        from unittest import mock
        from src.llm import cost_tracker as ct
        with mock.patch.dict(os.environ, {"LLM_SERVICE_TIER": "fast"}):
            self.assertEqual(ct.load_pricing()["models"]["gpt-4o-mini"][:2], (0.25, 1.00))
        with mock.patch.dict(os.environ, {"LLM_SERVICE_TIER": ""}):
            self.assertEqual(ct.load_pricing()["models"]["gpt-4o-mini"][:2], (0.15, 0.60))


class WebSocketRoundTest(unittest.TestCase):
    """LLM_WS (18/11): vòng LLM qua Responses WebSocket trả về cùng dạng vòng stream Chat Completions."""

    def test_messages_converted_to_responses_items(self):
        from src.llm.client import LLMClient
        items = LLMClient._to_responses_input([
            {"role": "system", "content": "S"}, {"role": "user", "content": "U"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "inventory__check", "arguments": '{"sku":"A"}'}}]},
            {"role": "tool", "tool_call_id": "c1", "content": "{}"}])
        self.assertEqual(items, [{"role": "system", "content": "S"}, {"role": "user", "content": "U"},
                                 {"type": "function_call", "call_id": "c1", "name": "inventory__check", "arguments": '{"sku":"A"}'},
                                 {"type": "function_call_output", "call_id": "c1", "output": "{}"}])

    def test_round_returns_text_calls_and_usage(self):
        from unittest import mock
        import src.llm.client as C
        done = NS(service_tier="priority", output=[NS(type="function_call", call_id="c9", name="pricing__get_quote", arguments='{"sku":"B"}')],
                  usage=NS(input_tokens=100, output_tokens=7, input_tokens_details=NS(cached_tokens=64), output_tokens_details=NS(reasoning_tokens=0)))
        events = [NS(type="response.output_text.delta", delta="Dạ "), NS(type="response.output_text.delta", delta="em xem"),
                  NS(type="response.completed", response=done)]
        sent = {}
        conn = NS(response=NS(create=lambda **kw: sent.update(kw)), __iter__=None)

        class Conn:
            response = NS(create=lambda **kw: sent.update(kw))
            def __iter__(self):
                return iter(events)
        client, _ = make_client([])
        with mock.patch.object(C, "LLM_WS", True), mock.patch.object(type(client), "_ws_conn", lambda self: Conn()):
            text, calls, usage, first = client._stream_round_once([{"role": "user", "content": "x"}],
                                                                  [{"type": "function", "function": {"name": "pricing__get_quote", "parameters": {}}}])
        self.assertEqual(text, "Dạ em xem")
        self.assertEqual(calls, [{"id": "c9", "name": "pricing__get_quote", "arguments": '{"sku":"B"}'}])
        self.assertEqual((usage.prompt_tokens, usage.completion_tokens, usage.prompt_tokens_details.cached_tokens), (100, 7, 64))
        self.assertIsNotNone(first)
        self.assertEqual(sent["tools"][0]["name"], "pricing__get_quote")
        self.assertFalse(sent["store"])

    def test_cancel_drops_connection_without_draining(self):
        """Lượt bị code nhận (EARLY_GATE_TAKEOVER): không đọc hết câu bị hủy dưới khóa; bỏ kết nối, mở lại ở nền."""
        from unittest import mock
        import threading as th
        import src.llm.client as C
        read = []
        def events():
            for i in range(1000):
                read.append(i)
                yield NS(type="response.output_text.delta", delta="x")
        class Conn:
            response = NS(create=lambda **kw: None)
            def __iter__(self):
                return events()
        client, _ = make_client([])
        cancel = th.Event(); cancel.set()
        opened, dropped = [], []
        with mock.patch.object(C, "LLM_WS", True), mock.patch.object(type(client), "_ws_conn", lambda self: opened.append(1) or Conn()), \
                mock.patch.object(type(client), "_ws_drop", lambda self: dropped.append(1)):
            with self.assertRaises(C.LLMCancelled):
                client._stream_round_once([{"role": "user", "content": "x"}], [], cancel)
            for t in th.enumerate():
                if t is not th.current_thread() and t.daemon:
                    t.join(timeout=2)
        self.assertLessEqual(len(read), 1)
        self.assertEqual(dropped, [1])
        self.assertEqual(len(opened), 2)          # kết nối của vòng + kết nối mở sẵn ở nền


class PredictionKwargsTest(unittest.TestCase):
    """READER_PREDICT: lời gọi JSON có bản nháp gửi `prediction` và KHÔNG gửi trần token (API không nhận cùng lúc)."""

    def test_prediction_replaces_token_cap(self):
        client, _ = make_client([])
        kw = client._build_kwargs([{"role": "user", "content": "x"}], [], stream=False, json_mode=True, max_tokens=300, prediction="lời khách")
        self.assertEqual(kw["prediction"], {"type": "content", "content": "lời khách"})
        self.assertNotIn("max_tokens", kw); self.assertNotIn("max_completion_tokens", kw)
        kw = client._build_kwargs([{"role": "user", "content": "x"}], [], stream=False, json_mode=True, max_tokens=300)
        self.assertNotIn("prediction", kw)


class RequiredNoToolTest(unittest.TestCase):
    """SAMPLE-04 (m1_final8 → 17): vòng 1 trả lời đúng không gọi tool; yêu cầu song song tool_choice=required bị ép chọn handoff.transfer.
    Có lựa chọn NO_TOOL: chọn nó → giữ câu vòng 1, không nhắc, không chạy tool; chọn tool thật → chạy như cũ."""
    TOOLS = [{"type": "function", "function": {"name": "handoff_transfer", "description": "x", "parameters": {"type": "object", "properties": {}}}}]

    def _run(self, forced_name):
        import src.llm.client as m
        old = m.PARALLEL_REQUIRED_TOOLS
        m.PARALLEL_REQUIRED_TOOLS = True
        try:
            rounds = [[_chunk(content="Dạ em đã ghi nhận số điện thoại của chị ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=10, completion_tokens=3))],
                      [_chunk(content="Dạ em đã chuyển máy ạ."), _chunk(with_choice=False, usage=NS(prompt_tokens=20, completion_tokens=3))]]
            client, fake = make_client(rounds)
            sent = {}
            client._submit_required = lambda msgs, tools: sent.setdefault("tools", tools) and "F"
            client._required_calls = lambda fut: [{"id": "c1", "name": forced_name, "arguments": "{}"}]
            ran = []
            timing = {}
            text, log, _ = client.chat_with_tools([{"role": "user", "content": "sdt minh CURRENT_CUSTOMER de minh goi hotline sau nhe"}],
                                                  lambda n, a: (ran.append(n) or {}, a), tools_override=self.TOOLS, timing=timing, expect_tools=True)
            return text, ran, timing, len(fake.calls)
        finally:
            m.PARALLEL_REQUIRED_TOOLS = old

    def test_no_tool_choice_keeps_round_one_answer(self):
        from src.llm.client import NO_TOOL
        text, ran, timing, n = self._run(NO_TOOL)
        self.assertEqual(text, "Dạ em đã ghi nhận số điện thoại của chị ạ.")
        self.assertEqual(ran, [])
        self.assertEqual(n, 1)                                   # không có vòng nhắc
        self.assertTrue(timing.get("required_no_tool"))
        self.assertFalse(timing.get("nudged"))

    def test_real_tool_choice_still_runs(self):
        text, ran, timing, n = self._run("handoff_transfer")
        self.assertEqual(len(ran), 1)
        self.assertEqual(text, "Dạ em đã chuyển máy ạ.")
        self.assertFalse(timing.get("required_no_tool"))

    def test_required_request_offers_no_tool_and_round_tools_unchanged(self):
        from src.llm.client import NO_TOOL
        client, fake = make_client([NS(choices=[NS(message=NS(tool_calls=None))], usage=None)])
        client._submit_required([{"role": "user", "content": "x"}], self.TOOLS).result(timeout=5)
        sent = fake.calls[-1]
        self.assertEqual(sent["tool_choice"], "required")
        self.assertEqual([t["function"]["name"] for t in sent["tools"]], ["handoff_transfer", NO_TOOL])
        self.assertEqual(len(self.TOOLS), 1)                     # danh sách tool của vòng thường không bị sửa
