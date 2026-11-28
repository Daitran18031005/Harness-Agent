"""Zalo / Facebook đi chung luồng web chat; tin nhân viên được gửi ra kênh; webhook thật bắt buộc chữ ký."""
import hashlib
import hmac
import json
import os
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from tests import _helpers  # noqa: F401
from tests.test_pipeline_lifecycle import make_pipeline

from api.app import create_app


class ChannelsTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(make_pipeline(self))
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)
        self.store = self.app.state.customer_store

    def _zalo(self, uid, text):
        return self.client.post("/api/channels/zalo/webhook", json={
            "event_name": "user_send_text", "timestamp": "1", "sender": {"id": uid}, "message": {"text": text}})

    def test_zalo_message_runs_pipeline_and_keeps_one_conversation(self):
        with mock.patch.dict(os.environ, {"ZALO_OA_ACCESS_TOKEN": ""}):
            self.assertEqual(self._zalo("u1", "xin chào").json()["queued"], 1)
            self._zalo("u1", "có quạt nào không")
            sim = self.client.get("/api/channels/zalo/sim/u1/messages").json()
        roles = [m["role"] for m in sim["messages"]]
        self.assertEqual(roles.count("user"), 2)
        self.assertEqual(roles.count("assistant"), 3)  # 2 câu trả lời + 1 lần hỏi SĐT
        convs = self.store.list_conversations(contact_id="zalo:u1")
        self.assertEqual(len(convs), 1)
        self.assertEqual(convs[0]["channel"], "zalo")

    def test_facebook_message_and_staff_reply_goes_out(self):
        with mock.patch.dict(os.environ, {"FB_PAGE_ACCESS_TOKEN": ""}):
            self.client.post("/api/channels/facebook/webhook", json={
                "object": "page", "entry": [{"messaging": [{"sender": {"id": "p9"}, "message": {"text": "alo shop"}}]}]})
        conv = self.store.list_conversations(contact_id="fb:p9")[0]
        self.assertEqual(conv["channel"], "fanpage")
        from api import channel_routes
        with mock.patch.dict(os.environ, {"FB_PAGE_ACCESS_TOKEN": "tok"}), mock.patch.object(channel_routes, "_post_json") as post:
            self.assertTrue(channel_routes.send_outbound_for_conversation(conv, "Chào anh"))
        self.assertEqual(post.call_args[0][1]["recipient"], {"id": "p9"})
        self.assertFalse(channel_routes.send_outbound_for_conversation({"contact_id": "0912345678"}, "x"))

    def test_real_facebook_webhook_requires_valid_signature(self):
        body = json.dumps({"object": "page", "entry": []}).encode()
        with mock.patch.dict(os.environ, {"FB_PAGE_ACCESS_TOKEN": "tok", "FB_APP_SECRET": ""}):
            self.assertEqual(self.client.post("/api/channels/facebook/webhook", content=body).status_code, 503)
        with mock.patch.dict(os.environ, {"FB_PAGE_ACCESS_TOKEN": "tok", "FB_APP_SECRET": "s3"}):
            self.assertEqual(self.client.post("/api/channels/facebook/webhook", content=body,
                                              headers={"X-Hub-Signature-256": "sha256=bad"}).status_code, 403)
            sig = "sha256=" + hmac.new(b"s3", body, hashlib.sha256).hexdigest()
            self.assertEqual(self.client.post("/api/channels/facebook/webhook", content=body,
                                              headers={"X-Hub-Signature-256": sig}).status_code, 200)
            self.assertEqual(self.client.get("/api/channels/facebook/sim/x/messages").status_code, 404)

    def test_find_phone(self):
        from api.channel_routes import find_phone
        self.assertEqual(find_phone("sdt em 0912 345 678 nhé"), "0912345678")
        self.assertEqual(find_phone("+84912345678"), "0912345678")
        self.assertIsNone(find_phone("mã đơn 123456"))
        self.assertIsNone(find_phone("091234567890"))

    def test_typed_phone_links_zalo_user_and_moves_conversation(self):
        with mock.patch.dict(os.environ, {"ZALO_OA_ACCESS_TOKEN": ""}):
            self._zalo("u7", "chào shop")
            first = self.client.get("/api/channels/zalo/sim/u7/messages").json()
            self.assertIsNone(first["linked_phone"])
            self.assertTrue(any("số điện thoại" in m["content"] for m in first["messages"]))  # hỏi SĐT 1 lần
            self._zalo("u7", "sđt của mình là 0938 611 825")
            sim = self.client.get("/api/channels/zalo/sim/u7/messages").json()
        self.assertEqual((sim["linked_phone"], sim["verified"]), ("0938611825", False))
        convs = self.store.list_conversations(contact_id="0938611825")
        self.assertEqual([c["external_ref"] for c in convs], ["zalo:u7"])  # vẫn 1 cuộc, đã chuyển sang SĐT
        self.assertEqual(self.store.list_conversations(contact_id="zalo:u7"), [])
        # web chat của cùng SĐT không gộp vào phiếu Zalo
        self.assertIsNone(self.store.find_active_handoff("0938611825"))

    def test_zalo_shared_info_is_verified(self):
        r = self.client.post("/api/channels/zalo/webhook", json={
            "event_name": "user_submit_info", "timestamp": "1", "sender": {"id": "u8"}, "info": {"name": "A", "phone": "84901234567"}})
        self.assertTrue(r.json()["linked"])
        link = self.store.get_channel_link("zalo:u8")
        self.assertEqual((link["phone"], link["verified"]), ("0901234567", 1))

    def test_staff_sees_ai_chats_by_channel_and_can_take_over(self):
        from api.staff_routes import DEMO_STAFF_CREDS, seed_demo_accounts
        seed_demo_accounts(self.store)
        self.client.post("/api/staff/auth/login", json={"username": DEMO_STAFF_CREDS["username"], "password": DEMO_STAFF_CREDS["password"]})
        with mock.patch.dict(os.environ, {"FB_PAGE_ACCESS_TOKEN": ""}):
            self.client.post("/api/channels/facebook/webhook", json={
                "object": "page", "entry": [{"messaging": [{"sender": {"id": "p5"}, "message": {"text": "alo"}}]}]})
        lst = self.client.get("/api/staff/conversations", params={"status": "ai", "channel": "fanpage"}).json()
        self.assertEqual(len(lst["conversations"]), 1)
        self.assertEqual(lst["counts"]["ai"], 1)
        self.assertEqual(self.client.get("/api/staff/conversations", params={"channel": "zalo"}).json()["conversations"], [])
        cid = lst["conversations"][0]["conversation_id"]
        self.assertEqual(self.client.get(f"/api/staff/conversations/{cid}").status_code, 200)
        self.assertEqual(self.client.post(f"/api/staff/conversations/{cid}/reply", json={"message": "x"}).status_code, 404)
        from api import channel_routes
        with mock.patch.object(channel_routes, "send_outbound", return_value=True) as out:
            t = self.client.post(f"/api/staff/conversations/{cid}/takeover")
            self.assertEqual(t.json()["handoff_status"], "active")
            self.assertEqual(self.client.post(f"/api/staff/conversations/{cid}/reply", json={"message": "Em chào anh"}).status_code, 200)
        self.assertEqual([c.args[1] for c in out.call_args_list], ["p5", "p5"])

    def test_open_link_goes_to_real_messenger_only_when_live(self):
        with mock.patch.dict(os.environ, {"FB_PAGE_ACCESS_TOKEN": "", "FB_MESSENGER_URL": "https://m.me/team4shop"}):
            r = self.client.get("/api/channels/facebook/open", follow_redirects=False)
            self.assertEqual(r.headers["location"], "/ui/channels/facebook/")
        with mock.patch.dict(os.environ, {"FB_PAGE_ACCESS_TOKEN": "tok", "FB_MESSENGER_URL": "https://m.me/team4shop"}):
            r = self.client.get("/api/channels/facebook/open", follow_redirects=False)
            self.assertEqual(r.headers["location"], "https://m.me/team4shop")
            self.assertTrue(self.client.get("/api/channels/facebook/link").json()["live"])

    def test_zalo_domain_verifier_file_served_only_by_exact_name(self):
        import tempfile
        from api import channel_routes
        with tempfile.TemporaryDirectory() as d, mock.patch.object(channel_routes, "ZALO_VERIFY_DIR", d):
            with open(os.path.join(d, "zalo_verifierABC123.html"), "w") as f:
                f.write("ok-zalo")
            self.assertEqual(self.client.get("/zalo_verifierABC123.html").text, "ok-zalo")
            self.assertEqual(self.client.get("/zalo_verifierNOPE.html").status_code, 404)
            self.assertEqual(self.client.get("/requirements.txt").status_code, 404)
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_facebook_verify(self):
        with mock.patch.dict(os.environ, {"FB_VERIFY_TOKEN": "v"}):
            ok = self.client.get("/api/channels/facebook/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "v", "hub.challenge": "42"})
            bad = self.client.get("/api/channels/facebook/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "42"})
        self.assertEqual((ok.status_code, ok.text), (200, "42"))
        self.assertEqual(bad.status_code, 403)


if __name__ == "__main__":
    unittest.main()
