"""Giả lập gọi hotline: lời chào theo Call Brief, lượt nói ASR → Agent → TTS, cúp máy, chỉ nhận yêu cầu từ máy chạy server."""
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from tests import _helpers  # noqa: F401
from tests.test_pipeline_lifecycle import make_pipeline

from api.app import create_app


class CallTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(make_pipeline(self))
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)
        self.store = self.app.state.customer_store

    def _start(self, phone="0911000222"):
        with mock.patch("src.channels.tts.synthesize_wav", return_value=None):
            r = self.client.post("/api/call/start", json={"phone": phone, "name": "Chị Lan"})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_full_call_turn_and_hangup(self):
        res = self._start()
        cid = res["conversation_id"]
        self.assertFalse(res["has_history"])
        self.assertIn("trợ lý AI", res["greeting"])                  # thông báo là AI + ghi lại cuộc gọi ngay câu chào
        self.assertTrue(res["ai_disclosed"])
        self.assertIn("trợ lý AI", self.store.get_conversation(cid)["messages"][0]["content"])   # tin chào đã lưu = bản ghi đã thông báo
        self.assertEqual(res["tts_backend"], "browser")
        with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                mock.patch("src.channels.offline_asr.transcribe_audio", return_value="TƯ VẤN MÁY LỌC KHÔNG KHÍ CHO PHÒNG HAI MƯƠI LĂM MÉT VUÔNG"), \
                mock.patch("src.channels.tts.synthesize_wav", return_value=b"RIFFfake"):
            t = self.client.post(f"/api/call/{cid}/turn", files={"file": ("turn.webm", b"x" * 3000, "audio/webm")}).json()
        self.assertIn("máy lọc", t["transcript"])
        # pipeline (và tin nhắn lưu lại) nhận câu đã chuẩn hóa — cùng bản người gọi thấy
        self.assertIn("25", self.store.get_conversation(cid)["messages"][1]["content"])
        self.assertIn("25", t["transcript"])
        self.assertTrue(t["answer"])
        self.assertEqual((t["tts_backend"], t["audio_mime"]), ("vieneu", "audio/wav"))
        self.assertEqual(t["total_ms"], t["asr_ms"] + t["agent_ms"] + t["tts_ms"])
        conv = self.store.get_conversation(cid)
        self.assertEqual(conv["channel"], "hotline")
        self.assertEqual([m["role"] for m in conv["messages"]][:3], ["assistant", "user", "assistant"])
        self.assertTrue(self.client.post(f"/api/call/{cid}/end").json()["ended"])
        self.assertEqual(self.client.post(f"/api/call/{cid}/turn", files={"file": ("t.webm", b"x" * 3000)}).status_code, 409)

    def test_empty_transcript_asks_again_and_no_asr_is_503(self):
        cid = self._start()["conversation_id"]
        with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                mock.patch("src.channels.offline_asr.transcribe_audio", return_value=""), \
                mock.patch("src.channels.tts.synthesize_wav", return_value=None):
            t = self.client.post(f"/api/call/{cid}/turn", files={"file": ("t.webm", b"x" * 3000)}).json()
        self.assertIn("chưa nghe rõ", t["answer"])
        with mock.patch("src.channels.offline_asr.is_available", return_value=False):
            self.assertEqual(self.client.post(f"/api/call/{cid}/turn", files={"file": ("t.webm", b"x" * 3000)}).status_code, 503)

    def test_returning_caller_hears_call_brief_opening(self):
        from types import SimpleNamespace
        p = self.app.state.pipeline
        brief = SimpleNamespace(previous_calls_count=1, crm_known=True, suggested_opening="Dạ em chào chị Hoa, hôm 15/10 bên em có tư vấn máy lọc AirPure Y ạ.",
                                customer_id="C001", customer_name="Hoa", last_call_date="2026-10-15", product_advised="SKU-AP-Y",
                                price_quoted_vnd=5200000, blocker="gia_dinh")
        with mock.patch.object(p, "preview_brief", return_value=(None, brief)):
            res = self._start("0984726714")
        self.assertTrue(res["has_history"])
        self.assertIn("15/10", res["greeting"])
        self.assertEqual(res["brief"]["previous_calls_count"], 1)

    def test_facts_without_episode_still_greets_by_name_and_product(self):
        from types import SimpleNamespace
        p = self.app.state.pipeline
        brief = SimpleNamespace(previous_calls_count=0, crm_known=False, suggested_opening="Dạ em chào anh/chị, em có thể hỗ trợ gì ạ?",
                                customer_id="CUST-ANON-x", customer_name="Trần Quang Đại", honorific="anh", last_call_date=None,
                                product_advised="SKU-XM-4L", price_quoted_vnd=2990000, blocker=None)
        with mock.patch.object(p, "preview_brief", return_value=(None, brief)):
            res = self._start("0797272046")
        self.assertTrue(res["has_history"])
        self.assertIn("anh Trần Quang Đại", res["greeting"])
        self.assertIn("Xiaomi Smart 4 Lite giá 2.990.000đ", res["greeting"])

    def test_open_call_is_finalized_when_server_stops(self):
        cid = self._start()["conversation_id"]
        with mock.patch("src.channels.offline_asr.is_available", return_value=True),                 mock.patch("src.channels.offline_asr.transcribe_audio", return_value="tư vấn máy lọc không khí cho phòng 25 mét vuông"),                 mock.patch("src.channels.tts.synthesize_wav", return_value=None):
            self.client.post(f"/api/call/{cid}/turn", files={"file": ("t.webm", b"x" * 3000)})
        p = self.app.state.pipeline
        self.assertEqual(p.end_all_calls("timeout"), 1)
        from src.channels.normalizer import InputChannel
        _, brief = p.preview_brief("0911000222", InputChannel.HOTLINE, self.store.get_conversation(cid)["call_date"])
        self.assertEqual(brief.previous_calls_count, 1)

    def test_turn_stream_sends_events_in_order(self):
        import json
        cid = self._start()["conversation_id"]
        with mock.patch("src.channels.offline_asr.is_available", return_value=True),                 mock.patch("src.channels.offline_asr.transcribe_audio", return_value="TƯ VẤN MÁY LỌC KHÔNG KHÍ CHO PHÒNG HAI MƯƠI LĂM MÉT VUÔNG"),                 mock.patch("src.channels.tts.synthesize_wav", return_value=b"RIFFfake"):
            r = self.client.post(f"/api/call/{cid}/turn_stream", files={"file": ("turn.wav", b"x" * 3000, "audio/wav")})
        self.assertEqual(r.headers["content-type"], "application/x-ndjson")
        events = [json.loads(l) for l in r.text.splitlines() if l.strip()]
        stages = [e["stage"] for e in events]
        self.assertEqual(stages[:2], ["asr", "agent"])
        self.assertEqual(stages[-1], "done")
        self.assertIn("25 mét vuông", events[0]["transcript"])
        audio = [e for e in events if e["stage"] == "audio"]
        self.assertTrue(audio and audio[0]["audio_mime"] == "audio/wav")
        self.assertEqual(" ".join(a["text"] for a in audio).replace(" ", ""), events[1]["answer"].replace(" ", ""))

    def test_split_for_speech_and_filler(self):
        from api.call_routes import split_for_speech
        self.assertEqual(split_for_speech("Dạ có ạ. Giá 5.200.000đ! Anh lấy không?"), ["Dạ có ạ.", "Giá 5.200.000đ!", "Anh lấy không?"])
        long = "Dạ máy lọc không khí AirPure Y hiện còn hàng, giá 5.200.000đ kèm quà tặng màng lọc thay thế ạ. Anh cần thêm gì không?"
        parts = split_for_speech(long)
        self.assertTrue(len(parts[0]) <= 45)
        self.assertEqual("".join(parts).replace(" ", ""), long.replace(" ", ""))
        self.assertEqual(split_for_speech(""), [])
        with mock.patch("src.channels.tts.synthesize_wav", return_value=None):
            f = self.client.get("/api/call/filler").json()
        self.assertTrue(f["text"] and f["tts_backend"] == "browser")

    def test_rejects_requests_from_outside_the_server_machine(self):
        r = self.client.post("/api/call/start", json={"phone": "0911000222"}, headers={"X-Forwarded-For": "1.2.3.4"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.post("/api/call/start", json={"phone": "12345"}).status_code, 422)

    def test_tts_wav_encoding(self):
        import wave, io
        from src.channels.tts import to_wav
        data = to_wav([0.0, 0.5, -0.5, 2.0], 48000)
        with wave.open(io.BytesIO(data)) as w:
            self.assertEqual((w.getframerate(), w.getnframes(), w.getsampwidth()), (48000, 4, 2))


if __name__ == "__main__":
    unittest.main()
