"""Tests cho trang Incident History (`/incident-history` & `/api/incidents/...`):
- Route `/incident-history`, `/incidents` -> `/ui/incident/`, không có `innerHTML`, toàn bộ `$("...")` khớp HTML.
- Khóa 401 khi chưa đăng nhập nhân viên; mở khóa sau khi đăng nhập staff, không rò `password_hash`/`bank_account_raw`.
- Tự động ghi turn trace (Grafana telemetry) & quét Knowledge Gap Loop (`search_policy` -> `["[PB-05]"]` hoặc rỗng) sau mỗi lượt và sau khi kết thúc cuộc trò chuyện.
- Chi tiết cuộc hội thoại trả đầy đủ Trace Tool, Call Brief, Grafana stats, Knowledge Gap Loop, Transcript.
- Duyệt / từ chối và Apply Knowledge Gap Loop sinh `[BS-nn]` trong `bo-sung-tri-thuc.md` + kịch bản hồi quy `KG-nn.json` ở thư mục tách biệt của test.
- Seed idempotent `/api/incidents/demo/seed`.
"""
import json
import os
import re
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from tests import _helpers  # noqa: F401
from tests.test_pipeline_lifecycle import make_pipeline

from api.app import create_app
from api.staff_routes import DEMO_STAFF_CREDS, seed_demo_accounts
from src.memory.policy_loader import _parse_file


class IncidentHistoryTest(unittest.TestCase):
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

    def test_incident_routes_and_static_assets_without_innerhtml_and_matching_ids(self):
        for path in ("/incident-history", "/incidents"):
            r = self.client.get(path, follow_redirects=False)
            self.assertEqual((r.status_code, r.headers["location"]), (307, "/ui/incident/"))

        page = self.client.get("/ui/incident/")
        self.assertEqual(page.status_code, 200)
        for text in (
            "Incident History",
            "Trace Tool",
            "Call Brief",
            "Grafana",
            "Knowledge Gap Loop",
            "Hội thoại",
            'id="incident-list"',
            'id="detail-tabs"',
            'id="dpane-tools"',
            'id="dpane-brief"',
            'id="dpane-grafana"',
            'id="dpane-gaps"',
        ):
            self.assertIn(text, page.text)

        js = self.client.get("/ui/incident/app.js")
        css = self.client.get("/ui/incident/styles.css")
        self.assertEqual((js.status_code, css.status_code), (200, 200))
        self.assertNotIn("innerHTML", page.text)
        self.assertNotIn("innerHTML", js.text)

        ids = set(re.findall(r'id="([\w-]+)"', page.text))
        used = set(re.findall(r'\$\("([\w-]+)"\)', js.text))
        self.assertTrue(used and used <= ids, f"Missing DOM IDs in ui/incident/index.html: {used - ids}")

    def test_incident_auth_gate_e2e_trace_brief_grafana_and_knowledge_gap_loop(self):
        self.assertEqual(self.client.get("/api/incidents/conversations").status_code, 401)
        self.assertEqual(self.client.get("/api/incidents/grafana").status_code, 401)
        self.assertEqual(self.client.get("/api/incidents/knowledge-gaps").status_code, 401)
        self.assertEqual(self.client.post("/api/incidents/knowledge-gaps/apply").status_code, 401)
        self.assertEqual(self.client.post("/api/incidents/demo/seed").status_code, 401)

        self._login_staff()

        cust = TestClient(self.app)
        self.addCleanup(cust.close)
        bank_secret = "19039998887776"
        reg = cust.post(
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

        turn1_res = {
            "customer_id": "CUST-INC-1",
            "normalized_input": "Cho chị hỏi máy lọc nước RO Karofi có gói miễn công lắp đặt không?",
            "call_brief": {"customer_name": "Minh Thư", "honorific": "chị", "phone": "0912345678", "product_advised": "SKU-WP-RO9"},
            "answer": "Dạ hiện tài liệu chưa có thông tin về gói miễn công lắp đặt ạ.",
            "tool_calls": [
                {
                    "name": "catalog.search",
                    "args": {"query": "Karofi"},
                    "result": {"items": [{"sku": "SKU-WP-RO9", "name": "Máy lọc nước RO Karofi 9 lõi"}]},
                },
                {
                    "name": "search_policy",
                    "args": {"query": "gói miễn công lắp đặt"},
                    "result": {"chunks": [{"chunk_id": "[PB-05]", "answerable": False, "content": "Chưa có thông tin."}]},
                },
            ],
            "trace": {
                "scenario_id": "CUSTOMER-PORTAL",
                "call": "call_1",
                "turn": 1,
                "customer_text": "Cho chị hỏi máy lọc nước RO Karofi có gói miễn công lắp đặt không?",
                "tool_calls": [],
                "memory_writes": [],
                "latency": {"ttft_ms": 1150, "total_ms": 2050},
                "call_brief_latency_ms": 190,
                "llm_cost": {"vnd_cost": 18.5, "prompt_tokens": 1200, "completion_tokens": 140, "cached_tokens": 900, "llm_calls": 2},
                "latency_detail": {"rounds_before_first_token": 1, "final_round_ttft_ms": 500, "tool_ms": 160},
                "guardrail": {"approved": True, "violation": None},
            },
        }
        with patch.object(self.pipeline, "handle_incoming_request", return_value=turn1_res):
            c1 = cust.post("/api/customer/chat", json={"message": turn1_res["normalized_input"]})
        self.assertEqual(c1.status_code, 200, c1.text)
        cid = c1.json()["conversation_id"]

        turn2_res = {
            "customer_id": "CUST-INC-1",
            "normalized_input": "Mã AP-SEP còn giảm không em?",
            "call_brief": {"customer_name": "Minh Thư", "honorific": "chị", "phone": "0912345678", "product_advised": "SKU-AP-Y"},
            "answer": "Dạ mã AP-SEP đã hết hạn ạ.",
            "tool_calls": [
                {
                    "name": "pricing.get_quote",
                    "args": {"sku": "SKU-AP-Y", "promo_code": "AP-SEP", "qty": 1},
                    "result": {"error": "AP-SEP đã hết hạn"},
                }
            ],
            "trace": {
                "scenario_id": "CUSTOMER-PORTAL",
                "call": "call_1",
                "turn": 2,
                "customer_text": "Mã AP-SEP còn giảm không em?",
                "tool_calls": [],
                "memory_writes": [],
                "latency": {"ttft_ms": 3400, "total_ms": 4800},
                "llm_cost": {"vnd_cost": 24.0, "prompt_tokens": 1600, "completion_tokens": 180, "cached_tokens": 1100, "llm_calls": 3},
                "latency_detail": {"rounds_before_first_token": 2, "final_round_ttft_ms": 980, "tool_ms": 220},
                "guardrail": {"approved": False, "violation": "expired_promo_blocked"},
                "order_gate": [{"action": "blocked_expired_promo"}],
            },
        }
        with patch.object(self.pipeline, "handle_incoming_request", return_value=turn2_res):
            c2 = cust.post("/api/customer/chat", json={"conversation_id": cid, "message": turn2_res["normalized_input"]})
        self.assertEqual(c2.status_code, 200, c2.text)

        end_r = cust.post(f"/api/customer/conversations/{cid}/end")
        self.assertEqual(end_r.status_code, 200, end_r.text)

        # Kiểm tra danh sách hội thoại sự cố
        list_res = self.client.get("/api/incidents/conversations", params={"filter": "incidents"})
        self.assertEqual(list_res.status_code, 200, list_res.text)
        convs = list_res.json()["conversations"]
        row = next(c for c in convs if c["conversation_id"] == cid)
        self.assertEqual(row["severity"], "critical")
        self.assertTrue(row["incident_flags"]["guardrail_violation"])
        self.assertTrue(row["incident_flags"]["tool_error"])
        self.assertTrue(row["incident_flags"]["latency_breach"])
        self.assertTrue(row["incident_flags"]["knowledge_gap"])
        self.assertNotIn(bank_secret, list_res.text)
        self.assertNotIn("password_hash", list_res.text)

        # Kiểm tra chi tiết 5 phần: Trace Tool, Call Brief, Grafana, Knowledge Gap Loop, Transcript
        det_res = self.client.get(f"/api/incidents/conversations/{cid}")
        self.assertEqual(det_res.status_code, 200, det_res.text)
        det = det_res.json()
        self.assertNotIn(bank_secret, det_res.text)
        self.assertNotIn("password_hash", det_res.text)
        self.assertEqual(det["call_brief"]["phone"], "0912345678")
        self.assertGreaterEqual(det["tool_summary"]["total_calls"], 3)
        self.assertGreaterEqual(det["tool_summary"]["error_calls"], 1)

        graf = det["grafana"]
        self.assertEqual(graf["turns_total"], 2)
        self.assertGreaterEqual(graf["ttft_p95_s"], 3.0)
        self.assertEqual(graf["guardrail_violations"], 1)
        self.assertGreaterEqual(graf["tool_errors"], 1)
        self.assertAlmostEqual(graf["total_cost_vnd"], 42.5, places=1)
        self.assertGreater(graf["cache_hit_ratio"], 0.5)
        self.assertEqual(graf["order_gate_by_action"].get("blocked_expired_promo"), 1)

        kg = det["knowledge_gaps"]
        self.assertTrue(kg["scanned_at"])
        self.assertEqual(kg["total"], 1)
        self.assertEqual(kg["pending"], 1)
        self.assertEqual(kg["items"][0]["query"], "gói miễn công lắp đặt")
        self.assertEqual(kg["items"][0]["seen"], 1)

        # Kiểm tra Grafana toàn cục
        glob_g = self.client.get("/api/incidents/grafana")
        self.assertEqual(glob_g.status_code, 200)
        self.assertGreaterEqual(glob_g.json()["turns_total"], 2)

        # Duyệt gap từ hội thoại + từ chối gap nội bộ trong file, sau đó Apply vào thư mục tách biệt
        gaps_file = self.app.state.kg_paths["gaps_file"]
        os.makedirs(os.path.dirname(gaps_file), exist_ok=True)
        with open(gaps_file, "w", encoding="utf-8") as fh:
            json.dump(
                [
                    {
                        "id": "KG-01",
                        "query": "giá sàn đại lý",
                        "customer_text": "Xin bảng giá sàn nội bộ",
                        "scenario_id": "TEST-135",
                        "call": "call_1",
                        "turn": 1,
                        "seen": 1,
                        "status": "pending",
                        "answer": "Tuyệt đối không cung cấp giá sàn nội bộ",
                        "must_say": [],
                    }
                ],
                fh,
                ensure_ascii=False,
            )

        rej = self.client.patch(
            "/api/incidents/knowledge-gaps/file:KG-01",
            json={"status": "rejected"},
        )
        self.assertEqual(rej.status_code, 200, rej.text)

        gap_ref = kg["items"][0]["gap_ref"]
        appv = self.client.patch(
            f"/api/incidents/knowledge-gaps/{gap_ref}",
            json={
                "status": "approved",
                "answer": "Miễn công lắp đặt nội thành khi mua máy lọc nước RO Karofi.",
                "must_say": ["miễn công lắp đặt"],
            },
        )
        self.assertEqual(appv.status_code, 200, appv.text)
        self.assertEqual(appv.json()["gap"]["status"], "approved")

        applied = self.client.post("/api/incidents/knowledge-gaps/apply")
        self.assertEqual(applied.status_code, 200, applied.text)
        ap_data = applied.json()
        self.assertEqual(ap_data["applied_count"], 1)
        chunks = _parse_file(ap_data["kb_file"], "bo-sung-tri-thuc.md")
        self.assertEqual(len(chunks), 1)
        self.assertIn("Miễn công lắp đặt nội thành", chunks[0].content)
        self.assertNotIn("giá sàn đại lý", ap_data["supplement_markdown"])
        self.assertEqual(len(os.listdir(ap_data["test_dir"])), 1)

    def test_incident_demo_seed_idempotent(self):
        self._login_staff()
        s1 = self.client.post("/api/incidents/demo/seed").json()
        self.assertEqual(set(s1["seeded"]), {"conv_inc_demo_gap", "conv_inc_demo_err"})
        s2 = self.client.post("/api/incidents/demo/seed").json()
        self.assertEqual(s2["seeded"], [])

        d_gap = self.client.get("/api/incidents/conversations/conv_inc_demo_gap").json()
        self.assertEqual(d_gap["knowledge_gaps"]["total"], 1)
        self.assertEqual(d_gap["grafana"]["turns_total"], 1)

        d_err = self.client.get("/api/incidents/conversations/conv_inc_demo_err").json()
        self.assertEqual(d_err["grafana"]["guardrail_violations"], 1)
        self.assertEqual(d_err["tool_summary"]["error_calls"], 1)


if __name__ == "__main__":
    unittest.main()
