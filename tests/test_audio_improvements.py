"""Live audio regressions, including the second normalization before agent use."""
import unittest
from tests import _helpers
from src.channels.live_asr import clean_live_transcript
from src.channels.normalizer import RequestNormalizer, InputChannel
from src.memory.memory_extractor import extract_easy_slots
from src.channels.speech_text import speech_text
from api.call_routes import split_for_speech, _audio
from unittest import mock


class AudioNormalizationTest(unittest.TestCase):
    def turn(self, text):
        clean = clean_live_transcript(text, "0900000000", "2026-12-05")
        turn = RequestNormalizer().normalize(clean, InputChannel.HOTLINE, "0900000000", is_audio=True,
                                             reference_date="2026-12-05")
        self.assertEqual(turn.normalized_text, clean, "live normalization must survive the pipeline pass")
        return turn

    def test_money_survives_product_correction_and_slot_extraction(self):
        turn = self.turn("ngân sách của tôi năm triệu rưỡi mua ai pua y")
        self.assertEqual(turn.normalized_text, "ngân sách của tôi 5.500.000 mua AirPure Y")
        self.assertEqual(extract_easy_slots(turn.normalized_text, turn.extracted_entities)["budget_vnd"], 5500000)

    def test_two_product_spans_preserve_numbers_and_punctuation(self):
        turn = self.turn("ai pua y giá 5.500.000 đồng, còn ran lai hai pro giá 1.200.000 đồng.")
        self.assertEqual(turn.normalized_text, "AirPure Y giá 5.500.000 đồng, còn RunLite 2 Pro giá 1.200.000 đồng.")

    def test_calendar_boundaries_and_invalid_dates(self):
        self.assertEqual(self.turn("ngày mùng một tháng một năm hai nghìn không trăm hai mươi bảy").normalized_text, "ngày 01/01/2027")
        self.assertEqual(self.turn("mùng một tháng một năm hai nghìn không trăm hai mươi bảy").normalized_text, "ngày 01/01/2027")
        self.assertEqual(self.turn("ngày mùng một tháng một").normalized_text, "ngày 01/01")
        self.assertEqual(self.turn("ngày hai mươi chín tháng hai năm hai nghìn không trăm hai mươi tám").normalized_text, "ngày 29/02/2028")
        self.assertIn("cần xác nhận", self.turn("ngày ba mươi mốt tháng hai năm hai nghìn không trăm hai mươi bảy").normalized_text)
        self.assertIn("cần xác nhận", self.turn("ngày một tháng một năm hai bảy").normalized_text)

    def test_phone_variants_keep_leading_zero(self):
        for last in ("bốn", "tư"):
            turn = self.turn("số điện thoại không chín tám bốn bảy hai sáu bảy một " + last)
            self.assertEqual(turn.extracted_entities["phone"], "0984726714")
        unclear = self.turn("số điện thoại không chín tám bốn bảy hai sáu bảy một")
        self.assertNotIn("phone", unclear.extracted_entities)
        self.assertIn("cần đọc lại", unclear.normalized_text)
        self.assertNotIn("<ID_", unclear.normalized_text)

    def test_address_and_order_do_not_lose_zeros(self):
        self.assertEqual(self.turn("số nhà hai trăm linh năm phường bảy quận ba").normalized_text, "số nhà 205 phường 7 quận 3")
        self.assertEqual(self.turn("giao về ba mươi bốn lê văn sĩ phú nhận").normalized_text, "giao về 34 lê văn sĩ phú nhận")
        self.assertEqual(self.turn("mã đơn ô đê không không một hai ba bốn").normalized_text, "mã đơn OD001234")
        self.assertEqual(self.turn("chuyên viên b hai b").normalized_text, "chuyên viên B2B")

    def test_negation_names_and_free_text_are_not_invented(self):
        for text in ("không lấy màu đen lấy màu trắng", "giao về lê văn sĩ phú nhận", "năm nay tôi chưa mua", "em nói sai rồi"):
            self.assertEqual(self.turn(text).normalized_text, text)


class SpeechTextTest(unittest.TestCase):
    def test_prices_dates_phones_and_order_codes(self):
        self.assertEqual(speech_text("Giá 5.500.000đ."), "Giá năm triệu năm trăm nghìn đồng.")
        self.assertEqual(speech_text("Ngày 01/01/2027."), "ngày một tháng một năm hai nghìn không trăm hai mươi bảy.")
        self.assertEqual(speech_text("0984726714"), "không chín tám bốn bảy hai sáu bảy một bốn")
        self.assertEqual(speech_text("OD001234"), "ô đê không không một hai ba bốn")
        self.assertEqual(speech_text("Phòng 25m², COD."), "Phòng hai mươi lăm mét vuông, thanh toán khi nhận hàng.")

    def test_speech_is_separate_and_idempotent(self):
        written = "Giá 5.500.000 đồng, mã OD001234."
        with mock.patch("api.call_routes._tts", return_value=None):
            audio = _audio(written)
        self.assertIn("năm triệu năm trăm nghìn đồng", audio["speech_text"])
        self.assertEqual(written, "Giá 5.500.000 đồng, mã OD001234.")
        self.assertEqual(speech_text(audio["speech_text"]), audio["speech_text"])

    def test_chunking_preserves_full_text_and_amount_units(self):
        text = "Dạ em báo lại giá 5.500.000 đồng cho mình. Giao trong hai ngày làm việc."
        parts = split_for_speech(text, first_max=25)
        self.assertEqual(" ".join(parts), text)
        self.assertFalse(any(p.endswith("5.500.000") for p in parts))

    def test_long_responses_are_bounded_after_the_first_phrase(self):
        text = "Dạ em xin thông tin cho mình, " + "sản phẩm có chế độ lọc tự động và có thể dùng cho phòng khách " * 8
        parts = split_for_speech(text)
        self.assertEqual(" ".join(parts), text.strip())
        self.assertLessEqual(len(parts[0]), 30)
        self.assertTrue(all(len(part) <= 110 for part in parts[1:]))


class AudioRouteTest(unittest.TestCase):
    def setUp(self):
        from tests.test_pipeline_lifecycle import make_pipeline
        from src.tools.mcp_gateway import LocalToolGateway
        from api.app import create_app
        from api.call_routes import CallStart, start_call
        gateway = LocalToolGateway()
        gateway.close = lambda: None
        with mock.patch("pipeline.MCPToolGateway", return_value=gateway):
            self.pipeline = make_pipeline(self)
        self.app = create_app(self.pipeline)
        self.addCleanup(self.app.state.customer_store.close)
        for name in ("src.channels.tts.synthesize_wav", "api.call_routes.warm_tts"):
            patch = mock.patch(name, return_value=None)
            patch.start(); self.addCleanup(patch.stop)
        from api.customer_routes import _RATE_BUCKETS
        _RATE_BUCKETS.clear()
        self.started = start_call(CallStart(phone="0909998811"), self.request())
        self.conv = self.app.state.customer_store.get_conversation(self.started["conversation_id"])

    def request(self):
        from starlette.requests import Request
        return Request({"type": "http", "app": self.app, "client": ("127.0.0.1", 1234),
                        "headers": []})

    def test_corrected_transcript_reaches_the_agent_and_keeps_money(self):
        from api.call_routes import call_turn
        from starlette.datastructures import UploadFile
        from io import BytesIO
        with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                mock.patch("src.channels.offline_asr.transcribe_audio", return_value="ngân sách của tôi năm triệu rưỡi mua ai pua y"):
            result = call_turn(self.conv["conversation_id"], self.request(), UploadFile(BytesIO(b"test")))
        self.assertIn("5.500.000", result["transcript"])
        self.assertEqual(result["needs_confirmation"], [])
        profile = self.pipeline.memory.get_profile_facts(self.conv["customer_id"])
        self.assertEqual(profile["budget_vnd"], 5500000)

    def test_unclear_phone_reasks_without_tools_or_profile_writes(self):
        from api.call_routes import call_turn
        from starlette.datastructures import UploadFile
        from io import BytesIO
        with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                mock.patch("src.channels.offline_asr.transcribe_audio", return_value="số điện thoại không chín tám bốn bảy hai sáu bảy một"), \
                mock.patch.object(self.pipeline, "handle_incoming_request") as process:
            result = call_turn(self.conv["conversation_id"], self.request(), UploadFile(BytesIO(b"test")))
        process.assert_not_called()
        self.assertEqual(result["needs_confirmation"], ["phone"])
        self.assertIn("đọc lại", result["answer"])
        self.assertFalse(self.pipeline.memory.get_profile_facts(self.conv["customer_id"]))

    def test_discarded_speculative_reask_cannot_write_messages(self):
        from api.call_routes import _start_turn
        from src.harness.speculation import SpecGate
        gate = SpecGate(); gate.abort()
        store = self.app.state.customer_store
        count = len(store.get_conversation(self.conv["conversation_id"])["messages"])
        queue = _start_turn(self.request(), store, self.conv, self.conv["conversation_id"], "[ngày chưa rõ, cần xác nhận lại]", gate)
        kind, _ = queue.get(timeout=2)
        self.assertEqual(kind, "error")
        self.assertEqual(len(store.get_conversation(self.conv["conversation_id"])["messages"]), count)

    def test_streaming_route_preserves_raw_text_and_emits_checked_audio(self):
        import json
        from api.call_routes import call_turn_stream
        from starlette.datastructures import UploadFile
        from io import BytesIO
        def consume(events, **kwargs):
            return [json.loads(line) for line in events]
        with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                mock.patch("src.channels.offline_asr.transcribe_audio", return_value="ngân sách của tôi năm triệu rưỡi mua ai pua y"), \
                mock.patch("api.call_routes.StreamingResponse", side_effect=consume):
            events = call_turn_stream(self.conv["conversation_id"], self.request(), UploadFile(BytesIO(b"test")), draft_id=None)
        self.assertEqual(events[0]["stage"], "asr")
        self.assertIn("năm triệu rưỡi", events[0]["transcript_raw"])
        self.assertIn("5.500.000", events[0]["transcript"])
        self.assertEqual(events[-1]["stage"], "done")
        self.assertFalse(any(e["stage"] == "error" for e in events))
        self.assertTrue(all("speech_text" in e for e in events if e["stage"] == "audio"))
        self.assertEqual(self.pipeline.memory.get_profile_facts(self.conv["customer_id"])["budget_vnd"], 5500000)

    def test_upload_endpoints_share_live_normalization(self):
        from api.customer_routes import customer_asr
        from api.routes import asr
        from starlette.datastructures import UploadFile
        from io import BytesIO
        raw = "ngân sách của tôi năm triệu rưỡi mua ai pua y"
        with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                mock.patch("src.channels.offline_asr.transcribe_audio", return_value=raw), \
                mock.patch("api.customer_routes._require_account", return_value={"phone": "0909998811"}):
            portal = customer_asr(self.request(), UploadFile(BytesIO(b"test"), filename="turn.wav"))
            standalone = asr(UploadFile(BytesIO(b"test"), filename="turn.wav"))
        self.assertEqual(portal["text"], standalone["text"])
        self.assertIn("5.500.000", portal["text"])
        self.assertEqual(portal["raw_text"], raw)

    def test_uploaded_audio_reasks_invalid_calendar_without_agent_action(self):
        from api.customer_routes import customer_chat, CustomerChatRequest
        store = self.app.state.customer_store
        account = store.create_account("0909998811", "private-test-password", "Loan")
        token = store.create_auth_session(account["account_id"])
        request = self.request()
        request.scope["headers"].append((b"authorization", ("Bearer " + token).encode()))
        text = clean_live_transcript("ngày ba mươi mốt tháng hai năm hai nghìn không trăm hai mươi bảy", "0909998811")
        with mock.patch.object(self.pipeline, "handle_incoming_request") as process:
            result = customer_chat(CustomerChatRequest(message=text, is_audio=True), request)
        process.assert_not_called()
        self.assertEqual(result["audio_reask"], ["date"])
        self.assertTrue(result["conversation_id"])
