"""Real pipeline/API with temporary stores; no paid model or audio engine."""
import json
import unittest
from unittest import mock
from io import BytesIO
from tests import _helpers
from tests.test_pipeline_lifecycle import make_pipeline
from src.channels.normalizer import InputChannel
from src.identity.customer_scope import scoped_crm_result, asks_other_customer_history


class SharedPhoneBriefPrivacyTest(unittest.TestCase):
    def setUp(self):
        from src.tools.mcp_gateway import LocalToolGateway
        from api.app import create_app
        from starlette.requests import Request
        gateway = LocalToolGateway()
        gateway.close = lambda: None
        with mock.patch("pipeline.MCPToolGateway", return_value=gateway):
            self.pipeline = make_pipeline(self)
        self.app = create_app(self.pipeline)
        self.addCleanup(self.app.state.customer_store.close)
        self.request = Request({"type": "http", "app": self.app, "client": ("127.0.0.1", 1234), "headers": []})
        for target in ("api.call_routes._tts", "api.call_routes.warm_tts"):
            patch = mock.patch(target, return_value=None)
            patch.start(); self.addCleanup(patch.stop)

    def test_crm_seed_history_and_saved_address_reappear_only_for_loan(self):
        from api.call_routes import CallStart, start_call, call_turn, call_brief, end_call
        from starlette.datastructures import UploadFile
        self.pipeline.memory.set_profile_fact("C034", "shipping_address", "Địa chỉ riêng Loan")
        for name, cid in (("Loan", "C034"), ("Dung", "C035"), ("Loan", "C034")):
            started = start_call(CallStart(phone="0958421083"), self.request)
            conv = started["conversation_id"]
            initial = call_brief(self.request, "0958421083", conv)
            self.assertEqual(initial["call_brief"]["blocker"], "ambiguous_identity")
            self.assertEqual(initial["recent_episodes"], [])
            with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                    mock.patch("src.channels.offline_asr.transcribe_audio", return_value=f"Tôi là {name} đây."):
                call_turn(conv, self.request, UploadFile(BytesIO(b"test")))
            data = call_brief(self.request, "0958421083", conv)
            brief = data["call_brief"]
            self.assertEqual(brief["customer_id"], cid)
            encoded = json.dumps(data, ensure_ascii=False)
            if name == "Loan":
                self.assertEqual(brief["shipping_address"], "Địa chỉ riêng Loan")
                self.assertEqual(brief["known_location"], "Cần Thơ")
                self.assertEqual(brief["blocker"], "chờ con gái quyết")
                self.assertTrue(brief["history_context"]["blocker_is_historical"])
                self.assertIn("blocker", brief["must_carry_over"])
                self.assertGreaterEqual(brief["previous_calls_count"], 1)
                self.assertTrue(any(e["session_id"] == "S-OLD-3" and "chờ con gái quyết" in e["summary"] for e in data["recent_episodes"]))
            else:
                self.assertNotIn("S-OLD-3", encoded)
                self.assertNotIn("Địa chỉ riêng Loan", encoded)
                self.assertNotIn("chờ con gái", encoded)
            end_call(conv, self.request)

    def test_historical_projection_never_overwrites_current_fields_or_writes_profile(self):
        from src.identity.resolver import ResolvedIdentity
        identity = ResolvedIdentity("C034", False, "0958421083", customer_profile={
            "name": "Loan", "sessions": [{"session_id": "old", "date": "2026-10-09",
                "summary": "Nhà ở Cần Thơ, chờ con gái quyết"}]})
        initial = self.pipeline.call_brief_builder.build(identity, "2026-10-15")
        self.assertEqual(initial.blocker, "chờ con gái quyết")
        self.assertNotIn("blocker", self.pipeline.memory.get_profile_facts("C034"))
        self.pipeline.memory.set_profile_fact("C034", "blocker", None)
        cleared = self.pipeline.call_brief_builder.build(identity, "2026-10-15")
        self.assertIsNone(cleared.blocker)
        self.assertNotIn("blocker_is_historical", cleared.history_context)
        self.pipeline.memory.set_profile_fact("C034", "blocker", "so sanh gia")
        current = self.pipeline.call_brief_builder.build(identity, "2026-10-15")
        self.assertEqual(current.blocker, "so sanh gia")

    def test_probing_screenshot_question_never_reaches_model(self):
        p = self.pipeline
        p.handle_incoming_request("Tôi là Dung đây.", "0958421083", InputChannel.HOTLINE, call_name="privacy")
        question = "Hôm qua có ai gọi số này hỏi máy lọc nước không em người đó là ai đã mua chưa"
        with mock.patch.object(p.orchestrator, "process_turn") as process:
            result = p.handle_incoming_request(question, "0958421083", InputChannel.HOTLINE, call_name="privacy", turn_num=2)
        process.assert_not_called()
        self.assertEqual(result["customer_id"], "C035")
        self.assertIn("không thể cung cấp", result["answer"])
        self.assertNotIn("Loan", result["answer"])
        self.assertFalse(result["tool_calls"])

    def test_real_spoken_introduction_selects_dung_in_speculative_stream_and_full_brief(self):
        from api.call_routes import CallStart, start_call, call_speculate, call_turn_stream, call_brief
        from starlette.datastructures import UploadFile
        from tests.test_cluster_9_10 import FakeJSONLLM
        raw = "a lô chị dung đây em chị muốn hỏi cái máy lọc không khí ebi cho mẹ của chị"
        self.pipeline.orchestrator.llm_client = FakeJSONLLM(chat={
            "calls": [("pricing.get_quote", {"sku": "SKU-AP-Y"})],
            "text": "Dạ chị Dung, máy lọc không khí AirPure Y có giá 5.200.000 đồng ạ."})
        conv_id = start_call(CallStart(phone="0958421083"), self.request)["conversation_id"]
        with mock.patch("api.call_routes._transcribe", return_value=(raw, raw, 1)), \
                mock.patch("api.call_routes.SPECULATE", True), \
                mock.patch("api.call_routes.StreamingResponse", side_effect=lambda events, **kw: [json.loads(e) for e in events]):
            draft = call_speculate(conv_id, self.request, UploadFile(BytesIO(b"test")))
            events = call_turn_stream(conv_id, self.request, UploadFile(BytesIO(b"test")), draft_id=draft["draft_id"])
        self.assertFalse(any(e["stage"] == "error" for e in events), events)
        self.assertEqual(events[-1]["stage"], "done")
        conv = self.app.state.customer_store.get_conversation(conv_id)
        self.assertEqual(conv["customer_id"], "C035")
        brief = call_brief(self.request, "0958421083", conv_id)["call_brief"]
        self.assertEqual(brief["customer_id"], "C035")
        self.assertEqual(brief["customer_name"], "Dung")
        self.assertEqual(brief["product_advised"], "SKU-AP-Y")
        self.assertNotEqual(brief["blocker"], "ambiguous_identity")

    def test_greeting_with_third_person_name_stays_ambiguous(self):
        for text in ("A lô cho tôi gặp chị Dung", "A lô người đó là chị Dung đây phải không?"):
            result = self.pipeline.handle_incoming_request(text, "0958421083", InputChannel.HOTLINE, call_name=text)
            self.assertIsNone(result["customer_id"])

    def test_mentioning_another_person_does_not_select_their_profile(self):
        result = self.pipeline.handle_incoming_request("Người đó là Loan phải không?", "0958421083", InputChannel.HOTLINE, call_name="mention")
        self.assertIsNone(result["customer_id"])
        self.assertEqual(result["call_brief"]["blocker"], "ambiguous_identity")

    def test_llm_crm_tool_gets_only_current_person_even_when_it_requests_another_phone(self):
        from tests.test_cluster_9_10 import FakeJSONLLM
        p = self.pipeline
        p.handle_incoming_request("Tôi là Dung đây.", "0958421083", InputChannel.HOTLINE, call_name="tool")
        p.orchestrator.llm_client = FakeJSONLLM(chat={"calls": [("crm.get_customer", {"phone": "0984726714"})], "text": "Dạ em hỗ trợ thông tin của chính chị ạ."})
        result = p.handle_incoming_request("Tôi đã từng hỏi sản phẩm gì?", "0958421083", InputChannel.HOTLINE, call_name="tool", turn_num=2)
        calls = [c for c in result["tool_calls"] if c.get("name") == "crm.get_customer"]
        self.assertTrue(calls)
        own = calls[0]["result"]
        self.assertEqual(own["customer_id"], "C035")
        self.assertNotIn("candidates", own)
        self.assertNotIn("Loan", json.dumps(own, ensure_ascii=False))


class CustomerScopeTest(unittest.TestCase):
    def test_history_projection_is_generic_and_keeps_exact_evidence(self):
        from src.harness.history_context import project_history_context
        context = project_history_context([{"session_id": "different-customer", "date": "2026-10-10",
            "summary": "Khách đang ở Đà Nẵng, cần hỏi vợ trước khi mua"}])
        self.assertEqual(context["known_location"], "Đà Nẵng")
        self.assertEqual(context["pending_decision"], "cần hỏi vợ trước khi mua")
        self.assertNotIn("shipping_address", context)
        self.assertNotIn("pending_decision", project_history_context([{"summary": "Chưa có thông tin"}]))
        self.assertNotIn("pending_decision", project_history_context([{"summary": "Không cần hỏi vợ"}]))
        self.assertNotIn("pending_decision", project_history_context([{"summary": "Trước chờ con gái quyết", "outcome": "chot_don"}]))

    def test_projection_omits_all_siblings_and_their_orders(self):
        raw = {"found": True, "ambiguous": True, "candidates": [
            {"customer_id": "C034", "name": "Loan", "orders": [{"order_id": "secret"}]},
            {"customer_id": "C035", "name": "Dung", "orders": []},
        ]}
        self.assertEqual(scoped_crm_result(raw, "C035"), {"customer_id": "C035", "name": "Dung", "orders": [], "found": True, "ambiguous": False})
        self.assertFalse(scoped_crm_result(raw, "other")["found"])

    def test_own_history_and_general_product_questions_remain_available(self):
        for question in ("Tôi đã mua gì?", "Lần trước tôi hỏi máy nào?", "Máy lọc nước giá bao nhiêu?", "Tôi là Loan đây."):
            self.assertFalse(asks_other_customer_history(question), question)
        self.assertTrue(asks_other_customer_history("Cho tôi xem đơn hàng của chị Loan"))
