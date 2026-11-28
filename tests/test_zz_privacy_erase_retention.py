"""NĐ 13/2023: xóa toàn bộ dữ liệu một khách theo yêu cầu (cổng khách + bộ nhớ Agent) và thời hạn lưu hội thoại."""
import unittest
from datetime import datetime, timedelta
from unittest import mock

from fastapi.testclient import TestClient

from tests import _helpers  # noqa: F401
from tests.test_pipeline_lifecycle import make_pipeline

from api.app import create_app
from api.customer_store import CustomerPortalStore
from api.staff_routes import DEMO_STAFF_CREDS, seed_demo_accounts

PHONE = "0911000444"


class EraseCustomerTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(make_pipeline(self))
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)
        self.store = self.app.state.customer_store

    def _call_turn(self, text="TƯ VẤN MÁY LỌC KHÔNG KHÍ CHO PHÒNG HAI MƯƠI LĂM MÉT VUÔNG"):
        with mock.patch("src.channels.tts.synthesize_wav", return_value=None):
            cid = self.client.post("/api/call/start", json={"phone": PHONE, "name": "Chị Lan"}).json()["conversation_id"]
        with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                mock.patch("src.channels.offline_asr.transcribe_audio", return_value=text), \
                mock.patch("src.channels.tts.synthesize_wav", return_value=None):
            self.client.post(f"/api/call/{cid}/turn", files={"file": ("t.wav", b"x" * 3000, "audio/wav")})
        self.client.post(f"/api/call/{cid}/end")
        return cid

    def _login(self):
        seed_demo_accounts(self.store)
        r = self.client.post("/api/staff/auth/login", json={"username": DEMO_STAFF_CREDS["username"], "password": DEMO_STAFF_CREDS["password"]})
        self.assertEqual(r.status_code, 200, r.text)

    def test_requires_staff_and_valid_phone(self):
        self.assertEqual(self.client.delete(f"/api/staff/customers/{PHONE}").status_code, 401)
        self._login()
        self.assertEqual(self.client.delete("/api/staff/customers/123").status_code, 422)

    def test_erases_portal_and_agent_memory(self):
        conv = self._call_turn()
        self.assertIsNotNone(self.store.get_conversation(conv))
        p = self.app.state.pipeline
        cust = self.store.get_customer(PHONE)
        cid = (cust or {}).get("customer_id") or self.store.get_conversation(conv).get("customer_id")
        self.assertTrue(cid)
        before = p.memory.as_caller("Operator").timeline(cid)
        self.assertTrue(before.get("episodes") or before.get("versions"), before)   # có dữ liệu thật để xóa (không qua test vì bộ nhớ vốn rỗng)
        self._login()
        r = self.client.delete(f"/api/staff/customers/{PHONE}")
        self.assertEqual(r.status_code, 200, r.text)
        out = r.json()
        self.assertGreaterEqual(out["conversations"], 1)
        self.assertNotIn(PHONE, r.text)                                   # phản hồi chỉ có SĐT đã che
        self.assertIsNone(self.store.get_conversation(conv))
        self.assertIsNone(self.store.get_customer(PHONE))
        self.assertTrue(out["memory_erased"])
        tl = p.memory.as_caller("Operator").timeline(cid)
        self.assertFalse(tl.get("episodes") or tl.get("versions"))           # bộ nhớ Agent không còn gì của khách


class RetentionTest(unittest.TestCase):
    def test_purges_old_conversations_keeps_recent_and_active_handoff(self):
        st = CustomerPortalStore(":memory:")
        old = st.create_conversation(contact_id=PHONE, channel="web_chat", call_date="2026-10-15")["conversation_id"]
        live = st.create_conversation(contact_id=PHONE, channel="web_chat", call_date="2026-10-15")["conversation_id"]
        keep = st.create_conversation(contact_id=PHONE, channel="web_chat", call_date="2026-10-15")["conversation_id"]
        st.add_message(old, "user", "xin chào")
        past = (datetime.now() - timedelta(days=400)).isoformat(timespec="seconds")
        st._conn.execute("UPDATE conversations SET updated_at = ? WHERE conversation_id IN (?, ?)", (past, old, live))
        st._conn.execute("UPDATE conversations SET handoff_status = 'active' WHERE conversation_id = ?", (live,))
        st._conn.commit()
        self.assertEqual(st.purge_expired_conversations(days=365), 1)
        self.assertIsNone(st.get_conversation(old))
        self.assertEqual(st._conn.execute("SELECT COUNT(*) FROM messages WHERE conversation_id = ?", (old,)).fetchone()[0], 0)   # CASCADE
        self.assertIsNotNone(st.get_conversation(live))                   # đang có nhân viên: không xóa
        self.assertIsNotNone(st.get_conversation(keep))
        self.assertEqual(st.purge_expired_conversations(days=0), 0)       # 0 = tắt


if __name__ == "__main__":
    unittest.main()
