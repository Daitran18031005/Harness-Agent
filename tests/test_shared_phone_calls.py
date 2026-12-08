"""Continuous shared-phone calls use a separate name selection for each call."""
import unittest
from unittest import mock
from tests import _helpers
from tests.test_pipeline_lifecycle import make_pipeline


class SharedPhoneCallsTest(unittest.TestCase):
    def test_continuous_pipeline_with_local_tools(self):
        # Same business path and SQLite; transport tested separately via the API test.
        from src.tools.mcp_gateway import LocalToolGateway
        gateway = LocalToolGateway()
        gateway.close = lambda: None
        with mock.patch("pipeline.MCPToolGateway", return_value=gateway):
            pipeline = make_pipeline(self)
        from src.channels.normalizer import InputChannel
        phone = "0958421083"
        for i, (name, cid, budget) in enumerate((
            ("Loan", "C034", 5000000), ("Dung", "C035", 8000000),
            ("Loan", "C034", 5000000), ("Dung", "C035", 8000000),
        )):
            call = f"shared-{i}"
            first = pipeline.handle_incoming_request(
                "Cho tôi hỏi giá sản phẩm", phone, InputChannel.HOTLINE,
                call_name=call, turn_num=1)
            self.assertIn("xác nhận tên", first["answer"])
            self.assertEqual(first["call_brief"]["blocker"], "ambiguous_identity")
            introduction = f"Tôi là {name} đây."
            if i < 2:
                introduction += f" Ngân sách của tôi {budget} đồng."
            selected = pipeline.handle_incoming_request(
                introduction,
                phone, InputChannel.HOTLINE, call_name=call, turn_num=2)
            self.assertEqual(selected["customer_id"], cid)
            identity, brief = pipeline.preview_brief(phone, call_name=call)
            self.assertEqual(identity.customer_id, cid)
            self.assertEqual(brief.to_dict()["profile_facts"]["budget_vnd"], budget)
            following = pipeline.handle_incoming_request(
                "Tôi cần tư vấn thêm", phone, InputChannel.HOTLINE,
                call_name=call, turn_num=3)
            self.assertEqual(following["customer_id"], cid)
            pipeline.end_call(phone)
            self.assertFalse(pipeline.identity_resolver._shared_choice)
        self.assertEqual(pipeline.memory.get_profile_facts("C034")["budget_vnd"], 5000000)
        self.assertEqual(pipeline.memory.get_profile_facts("C035")["budget_vnd"], 8000000)


class SharedPhoneApiTest(unittest.TestCase):
    def test_alternating_audio_calls_without_registration_or_codes(self):
        from api.app import create_app
        from api.call_routes import CallStart, start_call, call_turn, call_brief, end_call
        from src.tools.mcp_gateway import LocalToolGateway
        from starlette.requests import Request
        from starlette.datastructures import UploadFile
        from io import BytesIO
        gateway = LocalToolGateway()
        gateway.close = lambda: None
        with mock.patch("pipeline.MCPToolGateway", return_value=gateway):
            pipeline = make_pipeline(self)
        app = create_app(pipeline)
        self.addCleanup(app.state.customer_store.close)
        request = Request({"type": "http", "app": app, "client": ("127.0.0.1", 1234), "headers": []})
        phone = "0958421083"
        self.assertNotIn("profile_code", CallStart.model_fields)
        self.assertFalse(any("/identity/approve" in path for path in app.openapi()["paths"]))
        with mock.patch("api.call_routes._tts", return_value=None), \
                mock.patch("api.call_routes.warm_tts"), \
                mock.patch("src.channels.offline_asr.is_available", return_value=True):
            for index, (name, cid, budget) in enumerate((
                ("Loan", "C034", 5000000), ("Dung", "C035", 8000000),
                ("Loan", "C034", 5000000), ("Dung", "C035", 8000000),
            )):
                started = start_call(CallStart(phone=phone), request)
                conv_id = started["conversation_id"]
                self.assertNotIn("call_access_token", started)
                self.assertNotIn("new_voice_profile", started)
                before = call_brief(request, phone, conv_id)
                self.assertEqual(before["call_brief"]["blocker"], "ambiguous_identity")
                self.assertFalse(before["recent_episodes"])
                for transcript in ("Cho tôi hỏi giá sản phẩm.",
                                   f"Tôi là {name} đây." + (f" Ngân sách của tôi {budget} đồng." if index < 2 else ""),
                                   "Tôi cần tư vấn thêm."):
                    with mock.patch("src.channels.offline_asr.transcribe_audio", return_value=transcript):
                        result = call_turn(conv_id, request, UploadFile(BytesIO(b"test")))
                    current = app.state.customer_store.get_conversation(conv_id)
                    if transcript.startswith("Cho tôi"):
                        self.assertIn("xác nhận tên", result["answer"])
                    else:
                        self.assertEqual(current["customer_id"], cid)
                brief = call_brief(request, phone, conv_id)["call_brief"]
                self.assertEqual(brief["customer_id"], cid)
                self.assertEqual(brief["profile_facts"]["budget_vnd"], budget)
                self.assertTrue(end_call(conv_id, request)["ended"])
                self.assertFalse(pipeline.identity_resolver._shared_choice)
        self.assertEqual(pipeline.memory.get_profile_facts("C034")["budget_vnd"], 5000000)
        self.assertEqual(pipeline.memory.get_profile_facts("C035")["budget_vnd"], 8000000)

