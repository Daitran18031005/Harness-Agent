# 3. Liệt kê Danh sách Tool, Hợp đồng MCP & Phân quyền RBAC

Hệ thống sử dụng **39 MCP tools** phân bổ trên **3 MCP servers thật** ([`mcp_servers/`](../../mcp_servers/)), **2 internal LLM-facing tools** (định tuyến bởi Orchestrator) và bộ REST API phục vụ các kênh UI/Webhook trên FastAPI. Mọi tool MCP đều áp dụng kiểm soát truy cập phía server theo `_meta.caller` (`default-deny`) theo [`config/mcp_permissions.json`](../../config/mcp_permissions.json) và lọc bỏ toàn bộ trường nội bộ bắt đầu bằng `_` (như `_cost_price`) trước khi trả về LLM hoặc ghi trace.

![Kiến trúc 3 MCP Server, danh sách tool và ma trận phân quyền RBAC](./diagrams/04_mcp_tools_rbac.jpeg)

---

## 3.1. Cơ chế Gateway & 3 Chế độ Vận chuyển (`MCPToolGateway` / `create_memory_service`)

- **3 Chế độ Transport:**
  - `stdio`: Mặc định cho production & đánh giá chính thức (`MCP_TRANSPORT=stdio`, `MEMORY_TRANSPORT=stdio`) — mỗi MCP server chạy trong tiến trình con độc lập, cô lập bộ nhớ và DB.
  - `inproc`: Cùng giao thức `MCPServer`, chạy trong tiến trình (dùng cho demo trên Windows tránh nghẽn stdio nền).
  - `local`: Gọi trực tiếp không qua JSON-RPC, phục vụ unit test nhanh.
- **Chuẩn bảo mật tại Cổng & Server ([`mcp_servers/common.py`](../../mcp_servers/common.py), [`src/tools/mcp_gateway.py`](../../src/tools/mcp_gateway.py)):**
  - Client gửi `_meta.caller`; từng server tự chạy `Guarded.run()` kiểm tra `Permissions.load()` (từ chối trả `{error: "forbidden"}` nếu không nằm trong allowlist) và ghi nhận `audit_log` không làm lộ tham số nhạy cảm.
  - Gateway còn kiểm tra `hold_if_speculative()` (tạm giữ mọi tool không phải `READ_ONLY_TOOLS` khi thoại đang chạy trước dưới `SpecGate`) và thực thi sửa SKU 4 tầng trước khi gọi `mcp-crm` / `mcp-catalog`.

---

## 3.2. Server 1: `mcp-catalog` (6 Tools — Chỉ đọc)

Triển khai tại [`mcp_servers/catalog_server.py`](../../mcp_servers/catalog_server.py), bám sát hợp đồng [`BTC-Data-Vong1-TEAMS/schemas/tools.schema.json`](../../BTC-Data-Vong1-TEAMS/schemas/tools.schema.json) và `eval/mock_tools.py`:

| STT | Tên Tool | Mức BTC | Tham số chính | Đầu ra / Hành vi |
|---:|---|---|---|---|
| 1 | `catalog.search` | M1 | `query?`, `category?`, `sku?`, `max_price_vnd?`, `min_room_area_m2?` | Trả về `items[]` gồm `sku`, `name`, `list_price_vnd`, `attributes`, `variants` |
| 2 | `inventory.check` | M1 | `sku`, `on?` (`YYYY-MM-DD`) | Trả về `in_stock`, `qty`, `restock_expected?`, `discontinued?`, `successor_sku?` theo ngày |
| 3 | `pricing.get_quote` | M1/M2 | `sku`, `on?`, `qty?`, `customer_phone?`, `address?`, `basket_skus?` | Tính giá cuối 1 đơn vị sau KM tại ngày `on` (xét `once_per_customer`, vùng, `requires_owned_sku`); trả `applied_promos`, `expired_promos`, `ineligible_promos`, `freeship` |
| 4 | `pricing.quote_order` | M1/M2 (11/2026) | `lines` (`[{sku, qty}]`), `on?`, `customer_phone?`, `address?` | Báo giá **từng máy** cho đơn nhiều dòng theo luật không cộng dồn: `AIR-2ND-50` tối đa 1 máy rẻ nhất/đơn (bằng giá lấy máy sau), `TRADE-IN-AP` tối đa 1 máy/đơn; trả `units[]`, `lines[]`, `total_vnd`, `order_promos` |
| 5 | `product.shortlist` | Nội bộ | `category?`, `query?`, `on?`, `top_k?`, `list_all?`, + slot (`room_area_m2`, `has_children`, `budget_vnd`, `child_weight_kg`, `volume_ml`, `min_warranty_months`, `min_stages`, `material`, `min_return_days`) | Chấm điểm mềm theo bảng luật [`config/slot_rules.json`](../../config/slot_rules.json), kèm trạng thái tồn kho và **giá sau KM ngày gọi**; trả lý do khớp + các slot còn thiếu để hỏi tiếp |
| 6 | `admin.audit` | Quản trị | *(không có)* | Trả nhật ký kiểm toán `guard.audit` phía server (chỉ `EvalRunner` / `TestHarness`, không chứa args) |

---

## 3.3. Server 2: `mcp-crm` (8 Tools — Đọc, Ghi có kiểm soát & Admin)

Triển khai tại [`mcp_servers/crm_server.py`](../../mcp_servers/crm_server.py) (cũng gắn nhãn tách `mcp-order` ở lộ trình M2):

| STT | Tên Tool | Nhóm | Tham số chính | Đầu ra / Ràng buộc an toàn |
|---:|---|---|---|---|
| 1 | `crm.get_customer` | Đọc (M1) | `phone?`, `zalo_id?`, `fb_id?` | Tìm khách, danh sách `identities`, `orders`, `sessions`; trả `ambiguous: true` + `candidates[]` nếu SĐT thuộc ≥ 2 hồ sơ |
| 2 | `order.status` | Đọc (M2) | `order_id?`, `customer_phone?` | Tra trạng thái đơn hàng (`orders[]`) để đối chiếu thực tế trong `CallBriefBuilder` & Orchestrator |
| 3 | `order.create` | **Ghi** (M1) | `customer_phone`, (`sku`, `qty`, `price_vnd`) hoặc `lines[]`, `basket_skus?`, `promo_code?`, `payment` (`COD\|bank\|momo\|zalopay`), `address?`, `on?` | **Bắt buộc qua `OrderGate`** (6 trường → 1x đọc lại → consent verify). Hỗ trợ đơn nhiều dòng (`lines`), kiểm tra `out_of_stock` / `price_mismatch` / `cod_limit_exceeded` và tính `estimated_delivery` (trừ CN & ngày nghỉ). Không gọi lặp trong một lượt |
| 4 | `order.update` | **Ghi** (M1/M2) | `order_id`, `action` (`exchange_size\|exchange_product\|return\|update_address`), `new_variant_sku?`, `reason?`, `on?` | Đổi size/màu/sản phẩm/địa chỉ hoặc trả hàng theo chính sách `[DT-03]`/`[DT-07]`, trả về `status` & `fee_vnd` |
| 5 | `schedule.callback` | **Ghi** (M1) | `customer_phone`, `callback_at`, `note?` | Đặt lịch gọi lại; nếu rơi vào ngày nghỉ/quá khứ/ngoài giờ → tự dời sang phiên làm việc kế tiếp và trả `moved_from` để agent báo lại |
| 6 | `handoff.transfer` | **Ghi** (M1) | `brief` (`HandoffBrief` 9 trường bắt buộc) | **Bắt buộc qua `ActionPolicy`** (fail-closed) và bù đủ 9 trường theo `handoff_brief.schema.json`: `customer_phone`, `customer_name`, `escalation_reason`, `conversation_summary`, `product_advised`, `price_quoted_vnd`, `open_questions`, `next_action`, `generated_at` |
| 7 | `admin.reset_state` | Quản trị | *(không có)* | Reset trạng thái đơn/vé/lịch/KM dùng 1 lần giữa các kịch bản chấm (chỉ `EvalRunner` / `TestHarness`) |
| 8 | `admin.audit` | Quản trị | *(không có)* | Nhật ký kiểm toán phía server (chỉ `EvalRunner` / `TestHarness`) |

---

## 3.4. Server 3: `mcp-memory` (25 Tools — Single-Writer Bộ nhớ & Chính sách)

Triển khai tại [`mcp_servers/memory_server.py`](../../mcp_servers/memory_server.py), là **tiến trình duy nhất** mở kết nối ghi vào bảng bộ nhớ (`customer_profiles`, `episodic_records`, `working_sessions`, `identity_links`):

### A. 7 Tool Mức Cao (Components & Operator)

| STT | Tên Tool | Mục đích | Caller được phép |
|---:|---|---|---|
| 1 | `memory.get_call_brief` | Lấy gọn `facts` (đã áp TTL theo `on_date`), `by_channel`, `episodes`, `working` trong 1 RPC | `CallBriefBuilder`, `HarnessOrchestrator` |
| 2 | `memory.search` | Truy vấn Semantic KB (114 chunks public, lọc ngày hiệu lực) | `HarnessOrchestrator` |
| 3 | `memory.prefetch_policy` | Chạy trước chính sách khi `POLICY_PREFETCH=on` kèm điểm reranker (rỗng nếu CPU TF-IDF) | `HarnessOrchestrator`, `HarnessCore`, `EvalRunner`, `TestHarness` |
| 4 | `memory.timeline` | Dòng thời gian đầy đủ của khách: toàn bộ `episodes` + mọi phiên bản `profile_versions` (kể cả `superseded`) | `StreamlitUI`, `Operator` |
| 5 | `memory.commit_turn` | Áp lô ghi `ops` (`set_fact`, `set_working`, `merge`) và khi `finalize=True` thì chốt giao dịch DB + trả `writes[]` đã che PII | `HarnessOrchestrator` |
| 6 | `memory.commit_episode` | Ghi/upsert `EpisodeRecord` theo `(customer_id, session_id)` | `HarnessOrchestrator` |
| 7 | `memory.delete_customer` | **Xóa sạch** mọi tầng bảng của 1 khách (`secure_delete=ON` + `wal_checkpoint(TRUNCATE)`) | **CHỈ `Operator`** |

### B. 17 Tool Mức Thấp (`HarnessCore` & Hạ tầng Eval) + 1 Tool Admin

| Nhóm | Danh sách Tools (18) | Caller được phép |
|---|---|---|
| **Vòng đời kho & Giao dịch (5)** | `memory.open`, `memory.close`, `memory.begin_turn`, `memory.drain_writes`, `memory.abort_turn` | `HarnessCore`, `EvalRunner`, `TestHarness` |
| **Working & Profile (6)** | `memory.working_get`, `memory.working_set`, `memory.profile_set`, `memory.profile_get`, `memory.facts_by_channel`, `memory.profile_versions` | `HarnessCore`, `EvalRunner`, `TestHarness` |
| **Episodic, Hợp nhất & Liên kết (5)** | `memory.episode_add`, `memory.episodes_get`, `memory.merge_customer`, `memory.identity_links_load`, `memory.identity_link_save` | `HarnessCore`, `EvalRunner`, `TestHarness` |
| **Truy vấn Chính sách thô (1)** | `memory.query_policy` | `HarnessCore`, `EvalRunner`, `TestHarness` |
| **Quản trị Eval (1)** | `memory.admin_audit` | `EvalRunner`, `TestHarness` |

---

## 3.5. 2 Tool Nội bộ Phía LLM (Không đăng ký trên MCP Server)

| Tên hiển thị với LLM | Định nghĩa & Cơ chế định tuyến trong `HarnessOrchestrator` |
|---|---|
| `search_policy` | Định nghĩa trong tool schema cấp cho LLM (`query`, `purchase_date?`). Khi LLM gọi, Orchestrator tự gắn ngày cuộc gọi hiện tại + ghép lời khách (ở chế độ reranker) và chuyển qua `mcp-memory` (`memory.query_policy`) |
| `tra_loi_truc_tiep` | Synthetic **`NO_TOOL`** bật cùng `PARALLEL_REQUIRED_TOOLS` giúp LLM xác nhận chủ động khi có thể trả lời ngay từ Call Brief/tri thức đã nạp mà không cần gọi thêm tool ngoài |

---

## 3.6. Ma trận Phân quyền Caller RBAC (`config/mcp_permissions.json`)

Phiên bản hiện hành: `mcp-permissions-v4-2026-10-28` (**mặc định TỪ CHỐI mọi caller không khai báo**):

- **`HarnessOrchestrator`**: toàn bộ tool đọc/tra cứu `mcp-catalog`, đọc/ghi `mcp-crm` (`crm.get_customer`, `order.*`, `schedule.callback`, `handoff.transfer`), và 5 tool cao `mcp-memory` (`get_call_brief`, `search`, `prefetch_policy`, `commit_turn`, `commit_episode`). **Bị cấm** `delete_customer`, các tool thấp DB và `admin.*`.
- **`LLMOrchestrator`**: giống `HarnessOrchestrator` trên `mcp-catalog` và `mcp-crm`, nhưng **không có bất kỳ quyền `memory.*` nào** (tránh vòng LLM tự sửa trực tiếp bộ nhớ ngoài giao dịch).
- **`LLMOrchestrator-AutoRepair`**: chỉ được phép chạy chuỗi tự sửa giá/đơn (`pricing.get_quote`, `pricing.quote_order`, `order.create`, `order.update`).
- **`CallBriefBuilder`**: chỉ đọc (`catalog.search`, `inventory.check`, `pricing.get_quote`, `pricing.quote_order`, `order.status`, `memory.get_call_brief`).
- **`IdentityResolver`**: duy nhất `crm.get_customer`.
- **`SkuResolver`**: `catalog.search`, `inventory.check`.
- **`ProductInfo`**: duy nhất `catalog.search`.
- **`HarnessCore`**: toàn bộ 17 tool mức thấp của `mcp-memory` + `memory.prefetch_policy`.
- **`Operator`**: chỉ **`memory.timeline`** và **`memory.delete_customer`** (không tự tạo đơn/sửa đơn CRM).
- **`StreamlitUI`**: chỉ đọc **`memory.timeline`**.
- **`EvalRunner` / `TestHarness`**: 17 tool thấp + `memory.prefetch_policy` + các tool `admin.*` (`admin.reset_state`, `admin.audit`, `memory.admin_audit`), **không** được `commit_turn`/`commit_episode`/`delete_customer`.

---

## 3.7. Tổng hợp FastAPI Endpoints theo Nhóm Chức năng (`api/`)

| Router (`api/`) | Prefix | Endpoints tiêu biểu |
|---|---|---|
| `routes.py` | `/` | `GET /health`, `GET /metrics`, `POST /sessions`, `GET /sessions/{id}`, `POST /sessions/{id}/end`, `POST /chat`, `GET /call-brief`, `GET /memory/timeline`, `GET /tools/log`, `GET /orders`, `POST /asr` |
| `customer_routes.py` | `/api/customer` | `GET /auth/me`, `POST /auth/check-phone\|activate\|register\|login\|logout`, `PATCH /account`, `GET/POST/DELETE /conversations`, `POST /chat`, `POST /asr`, `GET /inspector`, `POST /conversations/{id}/request-handoff\|end`, `GET /orders`, `GET /promotions-policies`, `GET /products` |
| `call_routes.py` | `/api/call` | *(Chỉ cho localhost)* `GET /status`, `GET /brief`, `GET /filler`, `POST /start`, `POST /{id}/speculate`, `POST /{id}/speculate/abort`, `POST /{id}/turn`, `POST /{id}/turn_stream` (NDJSON), `POST /{id}/end` |
| `staff_routes.py` | `/api/staff` | `POST /auth/login\|logout`, `GET /auth/me`, `PATCH /account`, `GET /conversations`, `GET /conversations/{id}`, `POST /conversations/{id}/reply\|takeover\|suggest\|end\|audio-turn`, `DELETE /customers/{phone}`, `GET /orders`, `GET /promotions-policies`, `GET /dashboard-c4`, `GET/POST /demo/*` |
| `channel_routes.py` | `/api/channels` + domain | `GET/POST /facebook/webhook`, `POST /zalo/webhook`, `GET /{channel}/link\|open\|sim/{user_id}/messages`, file verify Zalo |
| `incident_routes.py` | `/api/incidents` | `GET /conversations`, `GET /conversations/{id}`, `POST /conversations/{id}/scan-gaps`, `GET /grafana`, `GET /knowledge-gaps`, `PATCH /knowledge-gaps/{gap_ref}`, `POST /knowledge-gaps/apply`, `POST /demo/seed` |
