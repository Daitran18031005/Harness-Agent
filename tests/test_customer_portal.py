"""Tests cho trang khách hàng (Customer Portal):
- Đóng băng khung chat & khóa API cá nhân (401) khi chưa đăng nhập; Chính sách & Giảm giá vẫn xem công khai.
- Luồng check-phone -> activate (khách đã từng gọi/Zalo/Fanpage: xác nhận tên + tạo mật khẩu, không OTP, không lộ tên trước khi xác minh).
- Luồng check-phone -> register (khách mới: tên, SĐT, mật khẩu, địa chỉ giao hàng, email/STK ngân hàng tùy chọn; STK không bao giờ vào memory/trace).
- Login / Logout / Cookie HttpOnly / Cách ly giữa 2 tài khoản (403).
- Trang Settings: cập nhật thông tin tài khoản, lọc đơn hàng đã mua (`purchased`) vs đang giao (`shipping`), lưu tùy chỉnh giao diện (`ui_prefs`) vào SQLite.
"""
import io
import os
import re
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from tests import _helpers  # noqa: F401
from tests.test_pipeline_lifecycle import make_pipeline

from api.app import create_app
from src.memory.episodic import EpisodeRecord


class CustomerPortalTest(unittest.TestCase):
    def setUp(self):
        self.pipeline = make_pipeline(self)
        self.app = create_app(self.pipeline)
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)

    def test_customer_route_static_assets_and_settings_elements_without_innerhtml(self):
        r = self.client.get("/customer", follow_redirects=False)
        self.assertEqual((r.status_code, r.headers["location"]), (307, "/ui/customer/"))
        with patch.dict(os.environ, {"DEFAULT_UI_PATH": "/ui/customer/"}, clear=False):
            root_redir = self.client.get("/", follow_redirects=False)
            self.assertEqual((root_redir.status_code, root_redir.headers["location"]), (307, "/ui/customer/"))
        page = self.client.get("/ui/customer/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("no-cache", page.headers.get("cache-control", ""))
        for text in (
            "Ngành hàng",
            "Liên hệ tư vấn",
            "Đơn hàng",
            "Lịch sử đơn hàng",
            "Lịch sử tư vấn",
            "Những lần tư vấn trước đó",
            "Cài đặt",
            "Tiếng Việt",
            "English",
            "Nạp audio",
            'id="product-search-input"',
            'id="category-sidebar"',
            'id="chat-drawer"',
            'id="drawer-history-btn"',
            'id="menu-history-btn"',
            'id="drawer-history-panel"',
            'id="drawer-history-list"',
            'id="view-brief"',
            'id="drawer-brief-btn"',
            'id="menu-brief-btn"',
            'id="brief-conv-select"',
            'id="brief-content"',
            "Call Brief",
            'id="account-menu"',
            'id="view-store"',
            'id="audio-preview-bar"',
            "Hãy đăng ký / đăng nhập trước khi sử dụng",
            "Thông tin tài khoản",
            "Đơn hàng đã mua",
            "Đơn hàng đang giao",
            "Chỉnh sửa giao diện",
            "Chỉnh sửa màu chủ đạo",
            "Phông chữ",
            "Cỡ chữ",
            "Nền khung chat",
        ):
            self.assertIn(text, page.text)
        self.assertNotIn('id="nav-promos"', page.text)
        self.assertNotIn('id="history-list"', page.text)
        self.assertNotIn('id="view-inspector"', page.text)
        self.assertNotIn('id="drawer-inspector-btn"', page.text)
        self.assertNotIn('id="menu-inspector-btn"', page.text)
        self.assertNotIn("Vết Tool", page.text)
        self.assertNotIn("Tool &amp; Brief", page.text)
        js = self.client.get("/ui/customer/app.js")
        css = self.client.get("/ui/customer/styles.css")
        self.assertEqual((js.status_code, css.status_code), (200, 200))
        self.assertNotIn("innerHTML", page.text)
        self.assertNotIn("innerHTML", js.text)
        ids = set(re.findall(r'id="([\w-]+)"', page.text))
        used = set(re.findall(r'\$\("([\w-]+)"\)', js.text))
        self.assertTrue(used and used <= ids, f"Missing DOM IDs: {used - ids}")

    def test_unauthenticated_chat_and_orders_are_blocked_but_promos_are_public(self):
        self.assertFalse(self.client.get("/api/customer/auth/me").json()["authenticated"])
        self.assertEqual(self.client.post("/api/customer/chat", json={"message": "alo"}).status_code, 401)
        self.assertEqual(self.client.get("/api/customer/conversations").status_code, 401)
        self.assertEqual(self.client.get("/api/customer/orders").status_code, 401)
        self.assertEqual(self.client.patch("/api/customer/account", json={"name": "Test"}).status_code, 401)

        # Chính sách & Giảm giá vẫn xem công khai không cần đăng nhập
        res = self.client.get("/api/customer/promotions-policies", params={"on_date": "2026-10-15"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        codes = {p["promo_code"] for p in data["promotions"]}
        self.assertIn("AIR-OCT", codes)
        self.assertNotIn("11-11", codes)
        self.assertNotIn("AP-SEP", codes)
        doc_names = {g["doc_name"] for g in data["policies"]}
        self.assertIn("dieu-khoan-khuyen-mai.md", doc_names)
        self.assertNotIn("ghi-chu-nhap-hang-NOI-BO.md", doc_names)
        self.assertNotIn("noi-quy-nhan-vien.md", doc_names)
        self.assertNotIn("playbook-telesale.md", doc_names)
        all_chunk_ids = {it["chunk_id"] for g in data["policies"] for it in g["items"]}
        self.assertNotIn("[KM-02]", all_chunk_ids)
        self.assertNotIn("[KM-06]", all_chunk_ids)

    def test_activate_prior_crm_customer_without_otp_and_load_history_and_orders(self):
        # Seed episode cho chị Oanh (C031, 0985003703 — có sẵn đơn delivered OD188213 trong CRM)
        self.pipeline.memory.begin_turn("call_1#end", call_date="2026-10-15", channel="hotline")
        self.pipeline.memory.add_episode(
            "C031",
            EpisodeRecord(
                session_id="SEED-TEST-C031",
                call_index=1,
                call_date="2026-10-15",
                channel="hotline",
                customer_goal="Hỏi đổi máy lọc không khí mới",
                product_advised="SKU-AP-Y",
                price_quoted_vnd=5200000,
                outcome="hen_goi_lai",
                summary="Đã tư vấn thu cũ đổi mới AirPure Y",
            ),
        )
        self.pipeline.memory.drain_writes()

        # Bước 1: check-phone -> activate, KHÔNG lộ tên "Oanh" trước khi xác minh
        chk = self.client.post("/api/customer/auth/check-phone", json={"phone": "0985003703"})
        self.assertEqual(chk.status_code, 200)
        self.assertEqual(chk.json()["status"], "activate")
        self.assertNotIn("Oanh", chk.text)

        # Sai tên xác nhận -> 403
        bad = self.client.post(
            "/api/customer/auth/activate",
            json={"phone": "0985003703", "confirm_name": "Hùng", "password": "secret123"},
        )
        self.assertEqual(bad.status_code, 403)

        # Đúng tên + tạo mật khẩu (email optional) -> kích hoạt & đăng nhập luôn
        ok = self.client.post(
            "/api/customer/auth/activate",
            json={"phone": "0985003703", "confirm_name": "Oanh", "password": "secret123", "email": "oanh@example.com"},
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertTrue(ok.json()["authenticated"])
        self.assertEqual(ok.json()["account"]["name"], "Oanh")

        # Kiểm tra đơn hàng đã mua (purchased) vs đang giao (shipping)
        purchased = self.client.get("/api/customer/orders", params={"status_group": "purchased"}).json()
        self.assertEqual([o["order_id"] for o in purchased["orders"]], ["OD188213"])
        shipping = self.client.get("/api/customer/orders", params={"status_group": "shipping"}).json()
        self.assertEqual(shipping["orders"], [])

        # Kiểm tra episode cũ xuất hiện trong "Gần đây"
        convs = self.client.get("/api/customer/conversations").json()["conversations"]
        self.assertTrue(any(c["source"] == "memory_episode" for c in convs))

        # Logout -> check-phone lần sau chuyển sang "login", và login lại được bằng mật khẩu vừa tạo
        self.client.post("/api/customer/auth/logout")
        self.assertEqual(self.client.post("/api/customer/auth/check-phone", json={"phone": "0985003703"}).json()["status"], "login")
        self.assertEqual(
            self.client.post("/api/customer/auth/login", json={"phone": "0985003703", "password": "wrong"}).status_code, 401
        )
        relogin = self.client.post("/api/customer/auth/login", json={"phone": "0985003703", "password": "secret123"})
        self.assertEqual(relogin.status_code, 200)

    def test_login_syncs_account_address_only_when_memory_has_none(self):
        store = self.app.state.customer_store
        for phone, cid in (("0977000111", "C900"), ("0977000222", "C901")):
            store.create_account(phone=phone, password="secret123", name="Lan", honorific="chị", email=None,
                                 shipping_address="45 Nguyễn Huệ, Q.1", customer_id=cid, channel="web_chat")
        self.pipeline.memory.set_profile_fact("C901", "shipping_address", "12 Lê Lợi, Q.1")       # khách đã nói địa chỉ mới trong chat
        for phone in ("0977000111", "0977000222"):
            self.assertEqual(self.client.post("/api/customer/auth/login", json={"phone": phone, "password": "secret123"}).status_code, 200)
        self.assertEqual(self.pipeline.memory.get_profile_facts("C900")["shipping_address"], "45 Nguyễn Huệ, Q.1")
        self.assertEqual(self.pipeline.memory.get_profile_facts("C901")["shipping_address"], "12 Lê Lợi, Q.1")

    def test_register_new_customer_chat_settings_appearance_and_pii_safety(self):
        new_phone = "0912345678"
        bank_raw = "19034567890123"
        chk = self.client.post("/api/customer/auth/check-phone", json={"phone": new_phone}).json()
        self.assertEqual(chk["status"], "register")
        self.assertIn("chưa đăng ký", chk["message"].lower())

        reg = self.client.post(
            "/api/customer/auth/register",
            json={
                "name": "Minh Anh",
                "phone": new_phone,
                "password": "password123",
                "shipping_address": "15 Lê Lợi, Quận 1, TP.HCM",
                "bank_account": bank_raw,
            },
        )
        self.assertEqual(reg.status_code, 200, reg.text)
        acc = reg.json()["account"]
        self.assertEqual(acc["name"], "Minh Anh")
        self.assertEqual(acc["bank_account_masked"], "**********0123")
        self.assertNotIn(bank_raw, reg.text)

        # STK ngân hàng KHÔNG được lưu vào mcp-memory
        if acc.get("customer_id"):
            tl = self.pipeline.timeline(acc["customer_id"])
            self.assertNotIn(bank_raw, str(tl))

        # Chat & lưu vào SQLite
        c1 = self.client.post("/api/customer/chat", json={"message": "Mình muốn tư vấn máy lọc không khí cho phòng 25m2"})
        self.assertEqual(c1.status_code, 200, c1.text)
        cid = c1.json()["conversation_id"]
        self.assertNotIn("trace", c1.json())
        self.assertEqual(len(self.client.get(f"/api/customer/conversations/{cid}").json()["conversation"]["messages"]), 2)

        # Cập nhật thông tin tài khoản + tùy chỉnh giao diện (màu, phông, cỡ chữ, nền khung chat, ngôn ngữ)
        upd = self.client.patch(
            "/api/customer/account",
            json={
                "email": "minhanh@example.com",
                "ui_prefs": {"accent": "#10b981", "font_family": "serif", "font_size": "lg", "chat_bg": "midnight", "lang": "en"},
            },
        )
        self.assertEqual(upd.status_code, 200, upd.text)
        prefs = upd.json()["account"]["ui_prefs"]
        self.assertEqual((prefs["accent"], prefs["font_family"], prefs["font_size"], prefs["chat_bg"], prefs["lang"]), ("#10b981", "serif", "lg", "midnight", "en"))

        # Kiểm tra cách ly tài khoản: tài khoản thứ 2 KHÔNG xem/xóa được chat của tài khoản 1
        client2 = TestClient(self.app)
        self.addCleanup(client2.close)
        r2 = client2.post(
            "/api/customer/auth/register",
            json={"name": "Tuấn Kiệt", "phone": "0919876543", "password": "password123", "shipping_address": "88 Cầu Giấy, Hà Nội"},
        )
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(client2.get(f"/api/customer/conversations/{cid}").status_code, 403)
        self.assertEqual(client2.delete(f"/api/customer/conversations/{cid}").status_code, 403)

    def test_customer_asr_auth_validation_offline_and_whisper_fallback(self):
        # Chưa đăng nhập -> 401
        unauth = self.client.post(
            "/api/customer/asr",
            files={"file": ("sample.wav", io.BytesIO(b"RIFFdemo"), "audio/wav")},
        )
        self.assertEqual(unauth.status_code, 401)

        reg = self.client.post(
            "/api/customer/auth/register",
            json={
                "name": "Lan Anh",
                "phone": "0912345001",
                "password": "password123",
                "shipping_address": "12 Nguyễn Huệ, Quận 1, TP.HCM",
            },
        )
        self.assertEqual(reg.status_code, 200, reg.text)

        # Định dạng không hợp lệ -> 415
        bad_ext = self.client.post(
            "/api/customer/asr",
            files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
        )
        self.assertEqual(bad_ext.status_code, 415)

        # Nhánh 1: offline ASR khả dụng
        from src.channels import offline_asr

        with patch.object(offline_asr, "is_available", return_value=True), \
             patch.object(offline_asr, "_backend_name", return_value="faster_whisper"), \
             patch.object(offline_asr, "transcribe_audio", return_value="Cho tôi xem máy lọc không khí"):
            ok_off = self.client.post(
                "/api/customer/asr",
                files={"file": ("voice.wav", io.BytesIO(b"RIFF1234"), "audio/wav")},
            )
            self.assertEqual(ok_off.status_code, 200, ok_off.text)
            self.assertEqual(ok_off.json()["text"], "cho tôi xem máy lọc không khí")   # chuẩn hoá ASR: chữ thường
            self.assertEqual(ok_off.json()["raw_text"], "Cho tôi xem máy lọc không khí")
            self.assertTrue(ok_off.json()["backend"].startswith("offline:"))

        # Nhánh 2: thiếu offline ASR và không có OPENAI_API_KEY -> 503
        with patch.object(offline_asr, "is_available", return_value=False), \
             patch.dict(os.environ, {"OPENAI_API_KEY": ""}, clear=False):
            no_asr = self.client.post(
                "/api/customer/asr",
                files={"file": ("voice.mp3", io.BytesIO(b"ID3demo"), "audio/mpeg")},
            )
            self.assertEqual(no_asr.status_code, 503)

        # Nhánh 3: fallback sang OpenAI whisper-1 khi có OPENAI_API_KEY
        class _FakeTranscriptions:
            def create(self, **kwargs):
                return SimpleNamespace(text="Tư vấn máy lọc không khí phòng ngủ")

        class _FakeAudio:
            transcriptions = _FakeTranscriptions()

        class _FakeOpenAI:
            def __init__(self, api_key=None):
                self.audio = _FakeAudio()

        with patch.object(offline_asr, "is_available", return_value=False), \
             patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test-whisper"}, clear=False), \
             patch("openai.OpenAI", _FakeOpenAI):
            ok_whisper = self.client.post(
                "/api/customer/asr",
                files={"file": ("voice.wav", io.BytesIO(b"RIFFwave"), "audio/wav")},
            )
            self.assertEqual(ok_whisper.status_code, 200, ok_whisper.text)
            self.assertEqual(ok_whisper.json()["backend"], "openai-whisper")
            self.assertEqual(ok_whisper.json()["text"], "tư vấn máy lọc không khí phòng ngủ")

    def test_customer_inspector_persists_tool_logs_call_brief_timestamps_and_isolation(self):
        # Chưa đăng nhập -> 401
        self.assertEqual(self.client.get("/api/customer/inspector").status_code, 401)

        reg = self.client.post(
            "/api/customer/auth/register",
            json={
                "name": "Minh Quân",
                "phone": "0912345601",
                "password": "password123",
                "shipping_address": "88 Hai Bà Trưng, Hà Nội",
            },
        )
        self.assertEqual(reg.status_code, 200, reg.text)
        cid_cust = reg.json()["account"].get("customer_id")

        real_handle = self.pipeline.handle_incoming_request

        def _fake_with_multi_tools(*args, **kwargs):
            res = real_handle(*args, **kwargs)
            res["tool_calls"] = [
                {
                    "name": "catalog.search",
                    "args": {"query": "AirPure", "room_m2": 25},
                    "result": {"items": [{"sku": "SKU-AP-S", "name": "AirPure S"}]},
                },
                {
                    "name": "pricing.get_quote",
                    "args": {"sku": "SKU-AP-S", "qty": 1},
                    "result": {"final_vnd": 2990000},
                },
            ]
            return res

        with patch.object(self.pipeline, "handle_incoming_request", side_effect=_fake_with_multi_tools):
            chat = self.client.post(
                "/api/customer/chat",
                json={"message": "Tư vấn máy lọc không khí phòng 25m2", "is_audio": True},
            )
        self.assertEqual(chat.status_code, 200, chat.text)
        chat_data = chat.json()
        conv_id = chat_data["conversation_id"]
        self.assertNotIn("trace", chat_data)
        expected_count = chat_data["tool_calls_count"]
        self.assertGreaterEqual(expected_count, 2)
        self.assertTrue(chat_data.get("created_at"))

        # Kiểm tra danh sách "Gần đây" có created_at, updated_at, tool_count
        convs = self.client.get("/api/customer/conversations").json()["conversations"]
        portal_conv = next(c for c in convs if c["conversation_id"] == conv_id)
        self.assertTrue(portal_conv.get("created_at"))
        self.assertTrue(portal_conv.get("updated_at"))
        self.assertEqual(portal_conv["tool_count"], expected_count)

        # Kiểm tra inspector trả về đủ tool + summary + call_brief
        insp = self.client.get("/api/customer/inspector", params={"conversation_id": conv_id})
        self.assertEqual(insp.status_code, 200, insp.text)
        insp_data = insp.json()
        self.assertEqual(insp_data["conversation_id"], conv_id)
        self.assertEqual(insp_data["summary"]["total_calls"], expected_count)
        self.assertEqual(insp_data["summary"]["ok_calls"], expected_count)
        logged_names = {t["tool_name"] for t in insp_data["tool_logs"]}
        self.assertTrue({"catalog.search", "pricing.get_quote"}.issubset(logged_names))
        brief = insp_data["call_brief"]
        self.assertEqual(brief["phone"], "0912345601")
        self.assertEqual(brief["shipping_address"], "88 Hai Bà Trưng, Hà Nội")
        if cid_cust:
            self.assertEqual(brief["customer_id"], cid_cust)

        # Cách ly tài khoản: người khác hỏi inspector conversation_id này -> 403
        other = TestClient(self.app)
        self.addCleanup(other.close)
        other.post(
            "/api/customer/auth/register",
            json={"name": "Người Lạ", "phone": "0912345699", "password": "password123", "shipping_address": "10 Cầu Giấy"},
        )
        self.assertEqual(other.get("/api/customer/inspector", params={"conversation_id": conv_id}).status_code, 403)

    def test_customer_products_catalog_discounts_promos_and_images(self):
        res = self.client.get("/api/customer/products")
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertEqual(data["total"], 38)
        by_sku = {p["sku"]: p for p in data["products"]}
        self.assertNotIn("SKU-AP-X-2024", by_sku)
        self.assertNotIn("SKU-SN-RUN1-OLD", by_sku)

        # Kiểm tra không lộ CT tương lai (11-11) hay hết hạn (AP-SEP, RUN2-SALE, PUMP-GIFT)
        all_promo_codes = {pr["promo_code"] for p in data["products"] for pr in p["promos"]}
        for forbidden in ("11-11", "AP-SEP", "RUN2-SALE", "PUMP-GIFT"):
            self.assertNotIn(forbidden, all_promo_codes)

        # Kiểm tra tính giá giảm + giá gốc gạch ngang + % giảm theo khuyến mãi hiệu lực
        ap_pro = by_sku["SKU-AP-PRO"]
        self.assertEqual((ap_pro["original_price_vnd"], ap_pro["sale_price_vnd"], ap_pro["discount_percent"], ap_pro["applied_promo_code"]), (7990000, 7690000, 4, "AIR-OCT"))

        run1 = by_sku["SKU-SN-RUN1"]
        self.assertEqual((run1["original_price_vnd"], run1["sale_price_vnd"], run1["discount_percent"], run1["applied_promo_code"]), (1290000, 1161000, 10, "RUN-10"))

        bdl_air = by_sku["SKU-BDL-AIR"]
        self.assertEqual((bdl_air["original_price_vnd"], bdl_air["sale_price_vnd"], bdl_air["discount_percent"]), (6580000, 6390000, 3))

        ap_y = by_sku["SKU-AP-Y"]
        self.assertIn("GIFT-FILTER", [pr["promo_code"] for pr in ap_y["promos"]])

        # Lọc theo ngành hàng, từ khóa tìm kiếm, deals_only
        shoes = self.client.get("/api/customer/products", params={"category": "thoi-trang/giay"}).json()
        self.assertEqual(shoes["total"], 4)
        q_air = self.client.get("/api/customer/products", params={"q": "airpure"}).json()
        self.assertGreaterEqual(q_air["total"], 4)
        deals = self.client.get("/api/customer/products", params={"deals_only": "true"}).json()
        self.assertGreater(deals["total"], 0)
        self.assertLess(deals["total"], 38)

        # Ảnh thật tồn tại trên ổ đĩa và phục vụ 200 OK qua FastAPI static
        for p in data["products"]:
            self.assertTrue(p["image_url"].startswith("/ui/customer/assets/products/"), p["sku"])
        sample_img = self.client.get(ap_pro["image_url"])
        self.assertEqual(sample_img.status_code, 200)
        self.assertGreater(len(sample_img.content), 2000)


if __name__ == "__main__":
    unittest.main()
