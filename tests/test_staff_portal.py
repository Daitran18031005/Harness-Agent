"""Tests cho trang nhân viên bán hàng (Sales Staff Hand-Off Portal) & luồng hand-off 2 chiều:
- Route `/staff` -> `/ui/staff/`, static assets không chứa `innerHTML`, toàn bộ ID khớp HTML.
- Migration tự động bảng SQLite `conversations` / `messages` từ schema cũ sang schema hand-off.
- Hand-off 2 chiều: khách chat với AI -> bấm "Gặp nhân viên" (hoặc AI gọi `handoff.transfer`) -> xuất hiện ở `/api/staff/conversations` trạng thái `active` -> khách nhắn tiếp không bị AI chen ngang -> nhân viên xem Call Brief + Gợi ý Agent (kể cả fallback khi chạm trần `BudgetExceeded`) -> nhân viên trả lời trực tiếp (`staff`) -> khách nhìn thấy -> nhân viên kết thúc (`ended`, trả 409 nếu gửi tiếp).
- Bảo mật PII: Staff thấy SĐT & Call Brief đầy đủ nhưng KHÔNG bao giờ thấy `password_hash` hay `bank_account_*`; `/suggest` che PII trước khi gọi LLM; Customer UI không thấy `last_suggestion` hay tài liệu nội bộ `[KM-02]`/`noi-quy-nhan-vien.md`, còn Staff UI xem được.
- Idempotent demo seed (`POST /api/staff/demo/seed`).
"""
import os
import re
import sqlite3
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from tests import _helpers  # noqa: F401
from tests.test_pipeline_lifecycle import make_pipeline

from api.app import create_app
from api.customer_store import CustomerPortalStore
from api.staff_routes import DEMO_CUSTOMER_CREDS, DEMO_STAFF_CREDS, seed_demo_accounts
from src.llm.cost_tracker import BudgetExceeded


class StaffPortalTest(unittest.TestCase):
    def setUp(self):
        self.pipeline = make_pipeline(self)
        self.app = create_app(self.pipeline)
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)

    def _login_staff(self, client=None):
        c = client or self.client
        seed_demo_accounts(self.app.state.customer_store)
        res = c.post(
            "/api/staff/auth/login",
            json={"username": DEMO_STAFF_CREDS["username"], "password": DEMO_STAFF_CREDS["password"]},
        )
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["staff"]

    def test_staff_route_static_assets_without_innerhtml_and_matching_ids(self):
        r = self.client.get("/staff", follow_redirects=False)
        self.assertEqual((r.status_code, r.headers["location"]), (307, "/ui/staff/"))

        page = self.client.get("/ui/staff/")
        self.assertEqual(page.status_code, 200)
        for needle in (
            "Trò chuyện trực tiếp",
            "Tra cứu đơn hàng",
            "Chính sách &amp; Giảm giá",
            '<span class="nav-label">Dashboard</span>',
            'id="nav-dashboard"',
            'id="view-dashboard"',
            'id="c4-a6-table"',
            'id="c4-compare-chart"',
            'id="voice-call-console"',
            'id="call-audio-player"',
            'id="demo-call-btn"',
            'id="call-live-timer"',
            'id="call-transcript-toggle"',
            "Hồ sơ &amp; Call Brief",
            "Gợi ý từ Agent",
            "Kết thúc hỗ trợ",
            "Đang diễn ra",
        ):
            self.assertIn(needle, page.text)
        self.assertNotIn("C.4", page.text)

        js = self.client.get("/ui/staff/app.js")
        css = self.client.get("/ui/staff/styles.css")
        self.assertEqual((js.status_code, css.status_code), (200, 200))
        self.assertIn(".handoff-card.status-active", css.text)
        self.assertIn(".handoff-card.status-call-active", css.text)
        self.assertIn(".handoff-card.status-ended", css.text)
        self.assertIn("status-active", js.text)
        self.assertIn("status-call-active", js.text)
        self.assertIn("status-ended", js.text)
        self.assertNotIn("innerHTML", page.text)
        self.assertNotIn("innerHTML", js.text)

        ids = set(re.findall(r'id="([\w-]+)"', page.text))
        used = set(re.findall(r'\$\("([\w-]+)"\)', js.text))
        self.assertTrue(used and used <= ids, f"Missing DOM IDs in ui/staff/index.html: {used - ids}")

    def test_sqlite_schema_migration_upgrades_legacy_portal_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "legacy_portal.db")
            conn = sqlite3.connect(db_path)
            conn.executescript(
                """
                CREATE TABLE conversations (
                    conversation_id TEXT PRIMARY KEY,
                    contact_id TEXT NOT NULL,
                    customer_id TEXT,
                    customer_name TEXT,
                    honorific TEXT,
                    channel TEXT NOT NULL DEFAULT 'web_chat',
                    call_date TEXT NOT NULL,
                    session_id TEXT,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    ended INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                INSERT INTO conversations (conversation_id, contact_id, channel, call_date, title, created_at, updated_at, ended)
                VALUES ('conv_old', '0984726714', 'web_chat', '2026-10-15', 'Cuộc cũ', '2026-10-15T09:00:00', '2026-10-15T09:00:00', 0);
                """
            )
            conn.commit()
            conn.close()

            store = CustomerPortalStore(db_path=db_path)
            try:
                old = store.get_conversation("conv_old")
                self.assertIsNotNone(old)
                self.assertEqual(old["handoff_status"], "none")
                res = store.start_handoff("conv_old", "HT-MIG-1", "Kiểm thử nâng cấp", {"customer_name": "Hoa"})
                self.assertEqual(res["handoff_status"], "active")
                msg = store.add_message("conv_old", "staff", "Chào chị Hoa", sender_name="Nhân viên A", assigned_staff_name="Nhân viên A")
                self.assertEqual(msg["sender_name"], "Nhân viên A")
            finally:
                store.close()

    def test_staff_auth_gate_demo_accounts_and_cookie_isolation(self):
        # Chưa đăng nhập nhân viên -> 401 mọi API vận hành
        self.assertFalse(self.client.get("/api/staff/auth/me").json()["authenticated"])
        self.assertEqual(self.client.get("/api/staff/conversations").status_code, 401)
        self.assertEqual(self.client.get("/api/staff/orders").status_code, 401)
        self.assertEqual(self.client.get("/api/staff/promotions-policies").status_code, 401)
        self.assertEqual(self.client.patch("/api/staff/account", json={"display_name": "X"}).status_code, 401)

        # Seed 2 tài khoản demo idempotent
        s1 = seed_demo_accounts(self.app.state.customer_store)
        self.assertEqual(len(s1["created"]), 2)
        s2 = seed_demo_accounts(self.app.state.customer_store)
        self.assertEqual(s2["created"], [])

        # Sai mật khẩu -> 401
        bad = self.client.post("/api/staff/auth/login", json={"username": "sale01", "password": "wrong"})
        self.assertEqual(bad.status_code, 401)

        # Đăng nhập đồng thời Staff + Customer trên cùng một trình duyệt (cùng TestClient) không đá cookie nhau
        staff_login = self.client.post(
            "/api/staff/auth/login",
            json={"username": DEMO_STAFF_CREDS["username"], "password": DEMO_STAFF_CREDS["password"]},
        )
        self.assertEqual(staff_login.status_code, 200, staff_login.text)
        self.assertEqual(staff_login.json()["staff"]["display_name"], DEMO_STAFF_CREDS["display_name"])

        cust_login = self.client.post(
            "/api/customer/auth/login",
            json={"phone": DEMO_CUSTOMER_CREDS["phone"], "password": DEMO_CUSTOMER_CREDS["password"]},
        )
        self.assertEqual(cust_login.status_code, 200, cust_login.text)
        self.assertEqual(cust_login.json()["account"]["name"], DEMO_CUSTOMER_CREDS["name"])

        self.assertTrue(self.client.get("/api/staff/auth/me").json()["authenticated"])
        self.assertTrue(self.client.get("/api/customer/auth/me").json()["authenticated"])

        # Cập nhật tên & giao diện nhân viên
        upd = self.client.patch(
            "/api/staff/account",
            json={"display_name": "Minh Quân Pro", "ui_prefs": {"accent": "#10b981"}},
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["staff"]["display_name"], "Minh Quân Pro")
        self.assertEqual(upd.json()["staff"]["ui_prefs"]["accent"], "#10b981")

        # Đăng xuất Staff KHÔNG làm rớt phiên Customer
        self.assertFalse(self.client.post("/api/staff/auth/logout").json()["authenticated"])
        self.assertFalse(self.client.get("/api/staff/auth/me").json()["authenticated"])
        self.assertEqual(self.client.get("/api/staff/conversations").status_code, 401)
        self.assertTrue(self.client.get("/api/customer/auth/me").json()["authenticated"])

    def test_two_way_handoff_lifecycle_suggestions_pii_and_end(self):
        self._login_staff()
        # 1. Khách hàng đăng ký mới (có STK ngân hàng để kiểm tra không rò sang Staff/LLM)
        cust_client = TestClient(self.app)
        self.addCleanup(cust_client.close)
        bank_secret = "19039998887776"
        reg = cust_client.post(
            "/api/customer/auth/register",
            json={
                "name": "Minh Thư",
                "phone": "0912345678",
                "password": "password123",
                "shipping_address": "22 Hai Bà Trưng, Quận 1, TP.HCM",
                "bank_account": bank_secret,
            },
        )
        self.assertEqual(reg.status_code, 200, reg.text)

        # 2. Khách nhắn 1 lượt với AI
        c1 = cust_client.post(
            "/api/customer/chat",
            json={"message": "Tư vấn giúp mình máy lọc không khí cho phòng 25m2"},
        )
        self.assertEqual(c1.status_code, 200, c1.text)
        cid = c1.json()["conversation_id"]
        self.assertFalse(c1.json()["handoff_active"])

        # 3. Khách bấm "Gặp nhân viên"
        req_ho = cust_client.post(
            f"/api/customer/conversations/{cid}/request-handoff",
            json={"reason": "Khách muốn hỏi trực tiếp về lịch lắp đặt cuối tuần"},
        )
        self.assertEqual(req_ho.status_code, 200, req_ho.text)
        self.assertEqual(req_ho.json()["handoff_status"], "active")
        ticket_id = req_ho.json()["handoff_ticket_id"]

        # 4. Cuộc trò chuyện xuất hiện ở danh sách Staff với trạng thái active
        q_res = self.client.get("/api/staff/conversations", params={"status": "active"})
        self.assertEqual(q_res.status_code, 200)
        ids = [it["conversation_id"] for it in q_res.json()["conversations"]]
        self.assertIn(cid, ids)

        # 5. Khách nhắn tiếp trong lúc hand-off đang active -> KHÔNG gọi LLM AI tự trả lời (answer is None)
        follow = cust_client.post(
            "/api/customer/chat",
            json={"conversation_id": cid, "message": "Em ơi thứ 7 giao trước 10h được không?"},
        )
        self.assertEqual(follow.status_code, 200, follow.text)
        self.assertTrue(follow.json()["handoff_active"])
        self.assertIsNone(follow.json()["answer"])

        # 6. Staff mở chi tiết -> thấy SĐT & Call Brief & lịch sử, KHÔNG thấy password_hash hay bank_account
        detail_res = self.client.get(f"/api/staff/conversations/{cid}")
        self.assertEqual(detail_res.status_code, 200, detail_res.text)
        detail = detail_res.json()
        self.assertEqual(detail["call_brief"]["phone"], "0912345678")
        self.assertEqual(detail["call_brief"]["customer_name"], "Minh Thư")
        self.assertEqual(detail["conversation"]["handoff_ticket_id"], ticket_id)
        self.assertNotIn("password_hash", detail_res.text)
        self.assertNotIn(bank_secret, detail_res.text)
        self.assertEqual(detail["messages"][-1]["content"], "Em ơi thứ 7 giao trước 10h được không?")

        # 7. Staff gọi /suggest (cả mặc định lẫn khi BudgetExceeded khi có LLM giả lập -> fallback sạch)
        sug1 = self.client.post(f"/api/staff/conversations/{cid}/suggest", json={"force": True})
        self.assertEqual(sug1.status_code, 200, sug1.text)
        sdata = sug1.json()["suggestion"]
        self.assertTrue(sdata["analysis"])
        self.assertGreaterEqual(len(sdata["suggestions"]), 2)

        with mock.patch.object(self.pipeline.llm_client, "available", True), \
                mock.patch.object(self.pipeline.llm_client, "complete_json", create=True, side_effect=BudgetExceeded(2100, 2000)):
            sug2 = self.client.post(
                f"/api/staff/conversations/{cid}/suggest",
                json={"force": True, "staff_question": "Khách đòi giảm thêm thì đáp sao?"},
            )
        self.assertEqual(sug2.status_code, 200, sug2.text)
        self.assertEqual(sug2.json()["suggestion"]["source"], "rule_based")
        self.assertGreaterEqual(len(sug2.json()["suggestion"]["suggestions"]), 3)

        # Kiểm tra PII (SĐT / địa chỉ) KHÔNG được gửi thô vào complete_json khi LLM bật
        captured_prompts = []

        def fake_complete_json(messages, **kwargs):
            captured_prompts.append(str(messages))
            return {
                "analysis": "Khách hỏi lịch giao.",
                "reminders": ["Giữ đúng giá"],
                "suggestions": [{"label": "Hẹn lịch", "reply": "Dạ bên em hỗ trợ giao sáng thứ 7 ạ."}],
            }, {"vnd_cost": 0}

        with mock.patch.object(self.pipeline.llm_client, "available", True), \
                mock.patch.object(self.pipeline.llm_client, "complete_json", create=True, side_effect=fake_complete_json):
            sug_llm = self.client.post(f"/api/staff/conversations/{cid}/suggest", json={"force": True})
        self.assertEqual(sug_llm.status_code, 200)
        self.assertEqual(sug_llm.json()["suggestion"]["source"], "llm")
        self.assertTrue(captured_prompts)
        self.assertNotIn("0912345678", captured_prompts[0])
        self.assertNotIn("22 Hai Bà Trưng", captured_prompts[0])

        # 8. Staff trả lời trực tiếp -> khách hàng nhìn thấy trên /api/customer/conversations/{cid}
        rep = self.client.post(
            f"/api/staff/conversations/{cid}/reply",
            json={"message": "Dạ được ạ, sáng thứ 7 9h30 bên em giao tận nơi cho mình nhé.", "staff_name": "Lan Anh (Sale)"},
        )
        self.assertEqual(rep.status_code, 200, rep.text)

        cust_view = cust_client.get(f"/api/customer/conversations/{cid}").json()["conversation"]
        self.assertNotIn("last_suggestion", cust_view)
        self.assertNotIn("handoff_brief", cust_view)
        staff_msgs = [m for m in cust_view["messages"] if m["role"] == "staff"]
        self.assertEqual(len(staff_msgs), 1)
        self.assertEqual(staff_msgs[0]["sender_name"], "Lan Anh (Sale)")
        self.assertIn("9h30", staff_msgs[0]["content"])

        # 9. Staff kết thúc hỗ trợ -> chuyển sang ended, gửi thêm trả 409, bộ lọc active/ended tách đúng
        end_res = self.client.post(f"/api/staff/conversations/{cid}/end", json={"staff_name": "Lan Anh (Sale)"})
        self.assertEqual(end_res.status_code, 200, end_res.text)
        self.assertEqual(end_res.json()["handoff_status"], "ended")
        # chat: trả lại cho AI (cuộc chat vẫn mở), không "kết thúc hỗ trợ" như cuộc gọi
        self.assertTrue(end_res.json()["system_message"]["content"].startswith("Lan Anh (Sale) đã chuyển lại cho Trợ lý AI."))
        self.assertFalse(end_res.json()["ended"])

        blocked_reply = self.client.post(f"/api/staff/conversations/{cid}/reply", json={"message": "Thêm câu nữa"})
        self.assertEqual(blocked_reply.status_code, 409)

        active_ids = [it["conversation_id"] for it in self.client.get("/api/staff/conversations", params={"status": "active"}).json()["conversations"]]
        ended_ids = [it["conversation_id"] for it in self.client.get("/api/staff/conversations", params={"status": "ended"}).json()["conversations"]]
        self.assertNotIn(cid, active_ids)
        self.assertIn(cid, ended_ids)

    def test_ai_handoff_transfer_tool_auto_triggers_staff_queue(self):
        self._login_staff()
        cclient = TestClient(self.app)
        self.addCleanup(cclient.close)
        cclient.post(
            "/api/customer/auth/register",
            json={"name": "Tuấn Vũ", "phone": "0933445566", "password": "password123", "shipping_address": "10 Trần Hưng Đạo, Hà Nội"},
        )

        fake_result = {
            "customer_id": "CUST-TEST-HO",
            "normalized_input": "Cho anh gặp nhân viên trực tiếp đi em",
            "call_brief": {"customer_name": "Tuấn Vũ", "honorific": "anh", "phone": "0933445566", "product_advised": "SKU-AP-Y"},
            "answer": "Dạ em đã chuyển yêu cầu cho nhân viên bán hàng hỗ trợ trực tiếp cho anh ngay ạ.",
            "tool_calls": [
                {
                    "name": "handoff.transfer",
                    "args": {
                        "brief": {
                            "product_advised": "SKU-AP-Y",
                            "escalation_reason": "Khách yêu cầu gặp nhân viên trực tiếp",
                            "next_action": "Nhân viên liên hệ ngay",
                        }
                    },
                    "result": {"ticket_id": "HT0099", "status": "queued", "brief_ok": True},
                }
            ],
            "trace": {"scenario_id": "CUSTOMER-PORTAL", "call": "call_1", "turn": 1, "tool_calls": [], "memory_writes": []},
        }
        with mock.patch.object(self.pipeline, "handle_incoming_request", return_value=fake_result):
            res = cclient.post("/api/customer/chat", json={"message": "Cho anh gặp nhân viên trực tiếp đi em"})

        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertTrue(data["handoff_active"])
        self.assertEqual(data["handoff_ticket_id"], "HT0099")
        queue = self.client.get("/api/staff/conversations", params={"status": "active"}).json()["conversations"]
        self.assertTrue(any(it["conversation_id"] == data["conversation_id"] and it["handoff_ticket_id"] == "HT0099" for it in queue))

    def test_staff_policies_include_internal_while_customer_excludes_and_demo_seed_idempotent(self):
        self._login_staff()
        staff_pol = self.client.get("/api/staff/promotions-policies", params={"on_date": "2026-10-15"}).json()
        cust_pol = self.client.get("/api/customer/promotions-policies", params={"on_date": "2026-10-15"}).json()

        staff_docs = {g["doc_name"] for g in staff_pol["policies"]}
        cust_docs = {g["doc_name"] for g in cust_pol["policies"]}
        self.assertIn("noi-quy-nhan-vien.md", staff_docs)
        self.assertIn("playbook-telesale.md", staff_docs)
        self.assertNotIn("noi-quy-nhan-vien.md", cust_docs)

        staff_chunks = {it["chunk_id"] for g in staff_pol["policies"] for it in g["items"]}
        cust_chunks = {it["chunk_id"] for g in cust_pol["policies"] for it in g["items"]}
        self.assertIn("[KM-02]", staff_chunks)
        self.assertNotIn("[KM-02]", cust_chunks)

        # Demo seed idempotent + Staff tra đơn theo SĐT
        s1 = self.client.post("/api/staff/demo/seed").json()
        self.assertEqual(s1["counts"], {"active": 1, "ended": 1, "ai": 0, "all": 2})
        s2 = self.client.post("/api/staff/demo/seed").json()
        self.assertEqual(s2["seeded"], [])
        self.assertEqual(s2["counts"], {"active": 1, "ended": 1, "ai": 0, "all": 2})

        orders = self.client.get("/api/staff/orders", params={"phone": "0985003703"}).json()["orders"]
        self.assertTrue(any(o["order_id"] == "OD188213" for o in orders))

    def test_staff_dashboard_c4_metrics_and_hotline_call_handoff_sync(self):
        unauth = self.client.get("/api/staff/dashboard-c4")
        self.assertEqual(unauth.status_code, 401)

        self._login_staff()
        dash = self.client.get("/api/staff/dashboard-c4")
        self.assertEqual(dash.status_code, 200, dash.text)
        data = dash.json()
        self.assertEqual(data["dataset"]["n_scenarios"], 277)
        self.assertEqual(data["dataset"]["asr_dialogues_evaluated"], 4)
        self.assertEqual(data["dataset"]["rag_questions_total"], 60)
        self.assertEqual(len(data["m1_mandatory"]), 5)
        self.assertGreaterEqual(len(data["appendix_a6_table"]), 8)

        m2 = data["m2_and_adjustments"]
        self.assertTrue(m2["asr"]["available"])
        self.assertIsInstance(m2["asr"]["wer"], (int, float))
        self.assertIsInstance(m2["asr"]["cer"], (int, float))
        self.assertIsInstance(m2["asr"]["entity_accuracy"], (int, float))
        self.assertTrue(m2["rag"]["available"])
        self.assertGreater(m2["rag"]["bm25"]["recall@3"], 0)
        self.assertGreater(m2["rag"]["bm25"]["recall@5"], 0)
        self.assertIn("guardrail_violations", m2)
        self.assertIn("latency", m2)
        self.assertIn("live_ops", data)

        fake_call_result = {
            "customer_id": "CUST-CALL-01",
            "normalized_input": "Alo cho anh gặp trực tiếp nhân viên tư vấn đơn máy lọc không khí",
            "call_brief": {"customer_name": "Minh Anh", "honorific": "anh", "phone": "0988776655", "product_advised": "SKU-AP-Y"},
            "answer": "Dạ em chuyển cuộc gọi sang nhân viên hỗ trợ trực tiếp cho anh ngay ạ.",
            "tool_calls": [
                {
                    "name": "handoff.transfer",
                    "args": {
                        "brief": {
                            "product_advised": "SKU-AP-Y",
                            "escalation_reason": "Khách hotline yêu cầu gặp nhân viên",
                            "next_action": "Nhân viên nghe máy và kiểm tra đơn",
                        }
                    },
                    "result": {"ticket_id": "HT-CALL-01", "status": "queued", "brief_ok": True},
                }
            ],
            "trace": {"scenario_id": "API-SESSION", "call": "call_1", "turn": 1, "tool_calls": [], "memory_writes": []},
        }
        with mock.patch.object(self.pipeline, "handle_incoming_request", return_value=fake_call_result):
            chat_res = self.client.post(
                "/chat",
                json={
                    "contact_id": "0988776655",
                    "channel": "hotline",
                    "is_audio": True,
                    "message": "Alo cho anh gặp trực tiếp nhân viên tư vấn đơn máy lọc không khí",
                },
            )
        self.assertEqual(chat_res.status_code, 200, chat_res.text)
        conv_id = f"conv_api_{chat_res.json()['session_id']}"

        queue = self.client.get("/api/staff/conversations", params={"status": "active"})
        self.assertEqual(queue.status_code, 200, queue.text)
        active_convs = queue.json()["conversations"]
        self.assertTrue(
            any(
                c["conversation_id"] == conv_id and c["channel"] == "hotline" and c["handoff_ticket_id"] == "HT-CALL-01"
                for c in active_convs
            ),
            active_convs,
        )

        suggest = self.client.post(f"/api/staff/conversations/{conv_id}/suggest", json={})
        self.assertEqual(suggest.status_code, 200, suggest.text)
        sug_body = suggest.json().get("suggestion") or {}
        self.assertTrue(sug_body.get("suggestions"), suggest.text)

        dash_after = self.client.get("/api/staff/dashboard-c4")
        self.assertEqual(dash_after.status_code, 200)
        live_after = dash_after.json()["live_ops"]
        self.assertGreaterEqual(live_after["hotline_calls"], 1)
        self.assertGreaterEqual(live_after["active_handoffs"], 1)

    @unittest.skipUnless(os.path.isfile(os.path.join(os.path.dirname(__file__), "..", "BTC-Data-Vong1-TEAMS", "asr", "audio", "D01.segments.json")),
                         "thiếu BTC-Data-Vong1-TEAMS/asr/audio/D01.wav + D01.segments.json (sinh bằng asr/make_audio.py)")
    def test_staff_demo_call_audio_endpoint_and_streaming(self):
        self.assertEqual(self.client.post("/api/staff/demo/call-audio", json={"sample_id": "D01"}).status_code, 401)
        self.assertEqual(self.client.get("/api/staff/call-audio/D01.wav").status_code, 401)

        self._login_staff()
        res = self.client.post("/api/staff/demo/call-audio", json={"sample_id": "D01", "use_live_asr": False})
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["conversation_id"], "conv_demo_call_d01")
        self.assertEqual(body["sample_id"], "D01")
        self.assertEqual(body["ticket_id"], "HT-CALL-D01")
        self.assertEqual(body["audio_url"], "/api/staff/call-audio/D01.wav")

        audio_res = self.client.get(body["audio_url"])
        self.assertEqual(audio_res.status_code, 200)
        self.assertIn("audio/wav", audio_res.headers.get("content-type", ""))
        self.assertGreater(len(audio_res.content), 100000)

        self.assertEqual(self.client.get("/api/staff/call-audio/invalid.txt").status_code, 400)
        self.assertEqual(self.client.get("/api/staff/call-audio/nonexistent_999.wav").status_code, 404)

        detail_res = self.client.get("/api/staff/conversations/conv_demo_call_d01")
        self.assertEqual(detail_res.status_code, 200, detail_res.text)
        detail = detail_res.json()
        self.assertEqual(detail["conversation"]["channel"], "hotline")
        self.assertIsNotNone(detail.get("call_meta"))
        self.assertEqual(len(detail["call_meta"]["segments"]), 10)

        sug_res = self.client.post("/api/staff/conversations/conv_demo_call_d01/suggest", json={})
        self.assertEqual(sug_res.status_code, 200, sug_res.text)
        sug_obj = sug_res.json().get("suggestion") or {}
        self.assertEqual(sug_obj.get("channel_mode"), "voice_call")
        self.assertTrue(sug_obj.get("suggestions"), sug_res.text)


if __name__ == "__main__":
    unittest.main()
