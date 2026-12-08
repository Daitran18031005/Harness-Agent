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

    def test_hotline_handoff_redirects_to_web_chat_and_survives_hangup(self):
        import json
        from api.staff_routes import DEMO_STAFF_CREDS, seed_demo_accounts

        phone = "0911888777"
        with mock.patch("src.channels.tts.synthesize_wav", return_value=None):
            start_res = self.client.post("/api/call/start", json={"phone": phone})
        self.assertEqual(start_res.status_code, 200, start_res.text)
        cid = start_res.json()["conversation_id"]

        fake_call_result = {
            "customer_id": "CUST-CALL-WEB1",
            "normalized_input": "cho anh gặp nhân viên hỗ trợ nhé",
            "call_brief": {
                "customer_name": "Quý khách",
                "honorific": "anh",
                "phone": phone,
                "product_advised": "SKU-AP-Y",
            },
            "answer": "Dạ em chuyển anh sang nhân viên hỗ trợ ngay ạ.",
            "tool_calls": [
                {
                    "name": "handoff.transfer",
                    "args": {
                        "brief": {
                            "product_advised": "SKU-AP-Y",
                            "escalation_reason": "Khách hotline yêu cầu gặp nhân viên",
                            "next_action": "Nhân viên hỗ trợ trực tiếp trên web",
                        }
                    },
                    "result": {"ticket_id": "HT-CALL-WEB1", "status": "queued", "brief_ok": True},
                }
            ],
            "trace": {"scenario_id": "CUSTOMER-PORTAL", "call": "call_1", "turn": 1, "tool_calls": [], "memory_writes": []},
        }
        with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                mock.patch("src.channels.offline_asr.transcribe_audio", return_value="CHO ANH GẶP NHÂN VIÊN HỖ TRỢ NHÉ"), \
                mock.patch("src.channels.tts.synthesize_wav", return_value=b"RIFFfake"), \
                mock.patch.object(self.app.state.pipeline, "handle_incoming_request", return_value=fake_call_result):
            stream_res = self.client.post(
                f"/api/call/{cid}/turn_stream",
                files={"file": ("turn.wav", b"x" * 3000, "audio/wav")},
            )
        self.assertEqual(stream_res.status_code, 200, stream_res.text)
        events = [json.loads(line) for line in stream_res.text.splitlines() if line.strip()]
        agent_ev = next(e for e in events if e["stage"] == "agent")
        self.assertTrue(agent_ev["handoff_active"])
        self.assertEqual(agent_ev["handoff_ticket_id"], "HT-CALL-WEB1")
        self.assertEqual(agent_ev["web_chat_url"], f"/ui/customer/?phone={phone}&handoff=1")
        self.assertIn("trang web", agent_ev["answer"].lower())
        self.assertIn("điện thoại", agent_ev["answer"].lower())

        staff_client = TestClient(self.app)
        self.addCleanup(staff_client.close)
        seed_demo_accounts(self.store)
        login_res = staff_client.post(
            "/api/staff/auth/login",
            json={"username": DEMO_STAFF_CREDS["username"], "password": DEMO_STAFF_CREDS["password"]},
        )
        self.assertEqual(login_res.status_code, 200, login_res.text)

        queue_res = staff_client.get("/api/staff/conversations", params={"status": "active"})
        self.assertEqual(queue_res.status_code, 200, queue_res.text)
        item = next((c for c in queue_res.json()["conversations"] if c["conversation_id"] == cid), None)
        self.assertIsNotNone(item, queue_res.json())
        self.assertEqual(item["channel"], "hotline")
        self.assertTrue(item["handoff_via_web"])
        self.assertFalse(item["is_call"])
        self.assertEqual(item["channel_label"], "Hotline → Web")

        detail_res = staff_client.get(f"/api/staff/conversations/{cid}")
        self.assertEqual(detail_res.status_code, 200, detail_res.text)
        self.assertTrue(detail_res.json()["conversation"]["handoff_via_web"])
        self.assertEqual(detail_res.json()["conversation"]["channel_label"], "Hotline → Web")

        sug_res = staff_client.post(f"/api/staff/conversations/{cid}/suggest", json={})
        self.assertEqual(sug_res.status_code, 200, sug_res.text)
        self.assertEqual(sug_res.json()["suggestion"]["channel_mode"], "text_chat")

        end_call_res = self.client.post(f"/api/call/{cid}/end")
        self.assertEqual(end_call_res.status_code, 200, end_call_res.text)
        self.assertTrue(end_call_res.json()["ended"])
        self.assertTrue(end_call_res.json()["handoff_active"])
        with mock.patch("src.channels.offline_asr.is_available", return_value=True):
            self.assertEqual(
                self.client.post(f"/api/call/{cid}/turn", files={"file": ("t.webm", b"x" * 3000)}).status_code,
                409,
            )

        conv_after_hangup = self.store.get_conversation(cid)
        self.assertEqual(conv_after_hangup["handoff_status"], "active")
        self.assertFalse(conv_after_hangup["ended"])
        self.assertTrue((conv_after_hangup.get("handoff_brief") or {}).get("call_ended"))

        cust_client = TestClient(self.app)
        self.addCleanup(cust_client.close)
        chk = cust_client.post("/api/customer/auth/check-phone", json={"phone": phone})
        self.assertEqual(chk.status_code, 200, chk.text)
        self.assertEqual(chk.json()["status"], "activate")

        act = cust_client.post(
            "/api/customer/auth/activate",
            json={"phone": phone, "confirm_name": "Minh Tuấn", "password": "secret123"},
        )
        self.assertEqual(act.status_code, 200, act.text)
        self.assertTrue(act.json()["authenticated"])

        cust_convs = cust_client.get("/api/customer/conversations").json()["conversations"]
        self.assertTrue(any(c["conversation_id"] == cid and c["handoff_status"] == "active" for c in cust_convs))

        c_msg = cust_client.post(
            "/api/customer/chat",
            json={"conversation_id": cid, "channel": "web_chat", "message": "Anh vào web rồi đây em"},
        )
        self.assertEqual(c_msg.status_code, 200, c_msg.text)
        self.assertTrue(c_msg.json()["handoff_active"])
        self.assertIsNone(c_msg.json()["answer"])

        s_rep = staff_client.post(
            f"/api/staff/conversations/{cid}/reply",
            json={"message": "Dạ em đã thấy nội dung cuộc gọi của anh rồi ạ!"},
        )
        self.assertEqual(s_rep.status_code, 200, s_rep.text)

        cust_view = cust_client.get(f"/api/customer/conversations/{cid}").json()["conversation"]
        self.assertTrue(
            any(m["role"] == "staff" and "đã thấy nội dung cuộc gọi" in m["content"] for m in cust_view["messages"])
        )

        staff_end = staff_client.post(f"/api/staff/conversations/{cid}/end", json={})
        self.assertEqual(staff_end.status_code, 200, staff_end.text)
        self.assertEqual(staff_end.json()["handoff_status"], "ended")
        self.assertFalse(staff_end.json()["ended"])

    def test_staff_takeover_live_hotline_opens_web_handoff(self):
        from api.staff_routes import DEMO_STAFF_CREDS, seed_demo_accounts

        phone = "0911999888"
        with mock.patch("src.channels.tts.synthesize_wav", return_value=None):
            start_res = self.client.post("/api/call/start", json={"phone": phone})
        self.assertEqual(start_res.status_code, 200, start_res.text)
        cid = start_res.json()["conversation_id"]

        staff_client = TestClient(self.app)
        self.addCleanup(staff_client.close)
        seed_demo_accounts(self.store)
        self.assertEqual(
            staff_client.post(
                "/api/staff/auth/login",
                json={"username": DEMO_STAFF_CREDS["username"], "password": DEMO_STAFF_CREDS["password"]},
            ).status_code,
            200,
        )

        tk = staff_client.post(f"/api/staff/conversations/{cid}/takeover")
        self.assertEqual(tk.status_code, 200, tk.text)
        self.assertEqual(tk.json()["handoff_status"], "active")

        detail = staff_client.get(f"/api/staff/conversations/{cid}").json()
        self.assertTrue(detail["conversation"]["handoff_via_web"])

        hang = self.client.post(f"/api/call/{cid}/end")
        self.assertEqual(hang.status_code, 200, hang.text)
        self.assertTrue(hang.json()["ended"])
        self.assertTrue(hang.json()["handoff_active"])

        conv = self.store.get_conversation(cid)
        self.assertEqual(conv["handoff_status"], "active")
        self.assertFalse(conv["ended"])

        rep = staff_client.post(
            f"/api/staff/conversations/{cid}/reply",
            json={"message": "Chào anh, mình trao đổi tiếp trên web nhé ạ."},
        )
        self.assertEqual(rep.status_code, 200, rep.text)

        cust_client = TestClient(self.app)
        self.addCleanup(cust_client.close)
        self.assertEqual(
            cust_client.post("/api/customer/auth/check-phone", json={"phone": phone}).json()["status"],
            "activate",
        )
        self.assertEqual(
            cust_client.post(
                "/api/customer/auth/activate",
                json={"phone": phone, "confirm_name": "Khách Mới", "password": "secret123"},
            ).status_code,
            200,
        )
        cust_msgs = cust_client.get(f"/api/customer/conversations/{cid}").json()["conversation"]["messages"]
        self.assertTrue(any(m["role"] == "staff" and "trao đổi tiếp trên web" in m["content"] for m in cust_msgs))

    def test_call_brief_endpoint_and_hotline_static_assets(self):
        import re
        from api.staff_routes import seed_demo_accounts
        from scripts.seed_demo_db import seed_demo

        p = self.app.state.pipeline
        seed_demo(p.memory, reset=True, operator=p.memory.as_caller("Operator"))
        seed_demo_accounts(self.store)

        res = self.client.get("/api/call/brief", params={"phone": "0984726714"})
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["phone"], "0984726714")
        self.assertTrue(body["has_history"])
        self.assertEqual(body["call_brief"]["product_advised"], "SKU-AP-Y")
        self.assertTrue(body["recent_episodes"])
        self.assertNotIn("password_hash", res.text)
        self.assertNotIn("bank_account", res.text)

        # rào cản đã bị thay trong bộ nhớ (khách chốt đơn) → Call Brief cũ lưu trong hội thoại không được hiện lại
        self.assertEqual(body["call_brief"]["blocker"], "can hoi chong")
        conv = self.store.create_conversation("0984726714", "web_chat", "2026-10-15", customer_id="C001")
        self.store.save_call_brief(conv["conversation_id"], {"blocker": "can hoi chong"})
        p.memory.set_profile_fact("C001", "blocker", None)
        self.assertIsNone(self.client.get("/api/call/brief", params={"phone": "0984726714"}).json()["call_brief"]["blocker"])

        self.assertEqual(self.client.get("/api/call/brief", params={"phone": "123"}).status_code, 422)
        self.assertEqual(
            self.client.get("/api/call/brief", params={"phone": "0984726714"}, headers={"X-Forwarded-For": "1.2.3.4"}).status_code,
            403,
        )

        page = self.client.get("/ui/channels/hotline/")
        css = self.client.get("/ui/channels/hotline/styles.css")
        js = self.client.get("/ui/channels/hotline/app.js")
        self.assertEqual((page.status_code, css.status_code, js.status_code), (200, 200, 200))
        self.assertIn("--bg-main: #eaeded", css.text)
        self.assertIn("--header-bg: #131921", css.text)
        self.assertIn('id="nav-brief-btn"', page.text)
        self.assertIn('id="nav-settings-btn"', page.text)
        self.assertIn('id="view-brief"', page.text)
        self.assertIn('id="view-settings"', page.text)
        self.assertIn("harness_customer_ui_prefs_v2", js.text)
        self.assertNotIn("innerHTML", page.text)
        self.assertNotIn("innerHTML", js.text)

        ids = set(re.findall(r'id="([\w-]+)"', page.text))
        used = set(re.findall(r'\$\("([\w-]+)"\)', js.text))
        self.assertTrue(used and used <= ids, f"Missing DOM IDs in hotline/index.html: {used - ids}")


if __name__ == "__main__":
    unittest.main()
