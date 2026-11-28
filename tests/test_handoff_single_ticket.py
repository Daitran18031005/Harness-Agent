"""1 khách chỉ có 1 phiếu chuyển nhân viên đang mở, kể cả sau đăng xuất/đăng nhập lại."""
import unittest

from fastapi.testclient import TestClient

from tests import _helpers  # noqa: F401
from tests.test_pipeline_lifecycle import make_pipeline

from api.app import create_app


class HandoffSingleTicketTest(unittest.TestCase):
    def test_relogin_reuses_active_handoff(self):
        app = create_app(make_pipeline(self))
        client = TestClient(app)
        self.addCleanup(client.close)
        phone, pw = "0912345688", "password123"
        r = client.post("/api/customer/auth/register", json={
            "name": "Lan Anh", "phone": phone, "password": pw, "shipping_address": "1 Lê Lợi, Huế"})
        self.assertEqual(r.status_code, 200, r.text)
        store = app.state.customer_store
        a = store.create_conversation(contact_id=phone, channel="web_chat", call_date="2026-11-01")["conversation_id"]
        h1 = client.post(f"/api/customer/conversations/{a}/request-handoff", json={})
        self.assertEqual(h1.status_code, 200, h1.text)
        ticket = h1.json()["handoff_ticket_id"]

        client.post("/api/customer/auth/logout", json={})
        self.assertEqual(client.post("/api/customer/auth/login", json={"phone": phone, "password": pw}).status_code, 200)

        # Chat mới không kèm conversation_id -> nối vào cuộc đang chờ nhân viên
        c = client.post("/api/customer/chat", json={"message": "Em còn đó không?"})
        self.assertEqual(c.status_code, 200, c.text)
        self.assertEqual(c.json()["conversation_id"], a)

        # Yêu cầu gặp nhân viên từ cuộc khác -> trả về phiếu cũ, không tạo phiếu 2
        b = store.create_conversation(contact_id=phone, channel="web_chat", call_date="2026-11-01")["conversation_id"]
        h2 = client.post(f"/api/customer/conversations/{b}/request-handoff", json={})
        self.assertEqual(h2.json()["conversation_id"], a)
        self.assertEqual(h2.json()["handoff_ticket_id"], ticket)
        active = [x for x in store.list_conversations(contact_id=phone) if x["handoff_status"] == "active"]
        self.assertEqual(len(active), 1)


    def test_chat_return_to_ai_keeps_conversation_open_and_hotline_end_closes(self):
        from api.staff_routes import DEMO_STAFF_CREDS, seed_demo_accounts
        app = create_app(make_pipeline(self))
        client = TestClient(app)
        self.addCleanup(client.close)
        store = app.state.customer_store
        seed_demo_accounts(store)
        phone, pw = "0912345699", "password123"
        client.post("/api/customer/auth/register", json={"name": "Hà", "phone": phone, "password": pw, "shipping_address": "2 Lê Lợi, Huế"})
        a = store.create_conversation(contact_id=phone, channel="web_chat", call_date="2026-11-01")["conversation_id"]
        self.assertEqual(client.post(f"/api/customer/conversations/{a}/request-handoff", json={}).status_code, 200)

        staff = TestClient(app)
        self.addCleanup(staff.close)
        staff.post("/api/staff/auth/login", json={"username": DEMO_STAFF_CREDS["username"], "password": DEMO_STAFF_CREDS["password"]})
        r = staff.post(f"/api/staff/conversations/{a}/end", json={}).json()
        self.assertFalse(r["ended"])
        conv = store.get_conversation(a)
        self.assertEqual((conv["handoff_status"], conv["ended"]), ("ended", False))
        self.assertEqual(staff.get("/api/staff/conversations", params={"status": "ended"}).json()["counts"]["ended"], 1)

        # khách nhắn tiếp trong cùng cuộc → AI trả lời; gọi nhân viên lại → phiếu mới, cùng cuộc
        c = client.post("/api/customer/chat", json={"conversation_id": a, "message": "cho mình hỏi thêm"}).json()
        self.assertEqual(c["conversation_id"], a)
        self.assertIsNotNone(c["answer"])
        h = client.post(f"/api/customer/conversations/{a}/request-handoff", json={}).json()
        self.assertEqual((h["conversation_id"], h["handoff_status"]), (a, "active"))

        # hotline: kết thúc là đóng cuộc; cuộc gọi đã đóng không tính là "AI đang xử lý"
        call = store.create_conversation(contact_id=phone, channel="hotline", call_date="2026-11-01")["conversation_id"]
        store.start_handoff(call, "HT-X", "gọi")
        self.assertTrue(staff.post(f"/api/staff/conversations/{call}/end", json={}).json()["ended"])
        old_call = store.create_conversation(contact_id="0900000001", channel="hotline", call_date="2026-11-01")["conversation_id"]
        store.mark_ended(old_call)
        ai_ids = [x["conversation_id"] for x in staff.get("/api/staff/conversations", params={"status": "ai"}).json()["conversations"]]
        self.assertNotIn(old_call, ai_ids)
        self.assertEqual(staff.post(f"/api/staff/conversations/{old_call}/takeover").status_code, 409)


if __name__ == "__main__":
    unittest.main()
