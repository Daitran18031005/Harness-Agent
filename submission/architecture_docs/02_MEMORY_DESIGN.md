# 2. Thiết kế Bộ nhớ 4 Tầng, RAG & Database Hợp nhất

Hệ thống bộ nhớ dài hạn và truy hồi tri thức được thiết kế theo **kiến trúc 4 tầng**, kiểm soát chặt chẽ nguồn gốc dữ liệu (provenance), vòng đời theo **ngày nghiệp vụ của cuộc gọi**, phân tách nghiêm ngặt giữa bảng Portal và bảng Bộ nhớ AI thông qua **cổng ghi duy nhất Single-Writer (`mcp-memory`)** trên cơ sở dữ liệu hợp nhất `data/team4shop.db` (tạo bằng `scripts/seed_demo_db.py`, không nằm trong git).

![Thiết kế Bộ nhớ 4 tầng, RAG và Cơ sở dữ liệu hợp nhất](./diagrams/03_memory_and_database.jpeg)

---

## 2.1. Chi tiết Kiến trúc Bộ nhớ 4 Tầng (`src/memory/`)

| Tầng | Bảng / Nguồn | Dữ liệu lưu trữ | Cơ chế vòng đời, TTL & Truy hồi |
|---|---|---|---|
| **1. Working Memory** ([`working.py`](../../src/memory/working.py)) | `working_sessions` | Trạng thái phiên đang diễn ra (`state_json`): sản phẩm đang bàn, bước `OrderGate`, biến thể đã kiểm, lượt hoạt động cuối | Cập nhật theo từng lượt; đóng/dọn khi kết thúc cuộc gọi; chính sách giữ phiên bỏ dở **`WORKING_RETENTION_DAYS = 30` ngày** trước khi tự xóa |
| **2. Profile Memory** ([`profile.py`](../../src/memory/profile.py)) | `customer_profiles` | Sự thật bền về khách hàng: tên, xưng hô, diện tích phòng (`room_area_m2`), có trẻ nhỏ, ngân sách (`budget_vnd`), `size`, `color`, rào cản (`blocker`), giá đối thủ (`competitor_price_vnd`), phản đối (`objection`), `callback_at` | Chỉ duy nhất **1 bản active** mỗi `(customer_id, key)` nhờ `UNIQUE INDEX uq_active_fact WHERE superseded=0`; bản cũ được giữ nguyên với `superseded=1`, `superseded_by` để soi lại trên Timeline; áp **TTL khi ĐỌC** dựa vào `observed_on` vs ngày gọi (`call_date`); mọi fact gắn `source_call`, `source_turn`, `source_channel` |
| **3. Episodic Memory** ([`episodic.py`](../../src/memory/episodic.py)) | `episodic_records` | Tóm tắt cấp cuộc gọi (`EpisodeRecord`): `call_index`, `call_date`, `channel`, `customer_goal`, `product_advised`, `price_quoted_vnd`, `promo_code`, `promo_expiry`, `blocker`, `outcome`, `summary` | Duy nhất **1 bản / cuộc gọi** qua `UNIQUE INDEX uq_episode(customer_id, session_id)`; ghi theo chế độ upsert để chống trùng giữa lượt transfer giữa cuộc và lượt đóng cuối cuộc `#n`; đọc sắp theo `call_date` |
| **4. Semantic KB & RAG** ([`policy_loader.py`](../../src/memory/policy_loader.py), [`vector_rag.py`](../../src/memory/vector_rag.py), [`policy_router.py`](../../src/memory/policy_router.py)) | `BTC-Data-Vong1-TEAMS/policy/*.md` + `data/kb_supplement/bo-sung-tri-thuc.md` | **114 chunks** chính sách & tri thức bổ sung (`99` chunk gốc trong 14 file BTC + `15` chunk `[BS-01..BS-15]` được người duyệt từ Knowledge Gap Loop) | Lọc cứng trước khi xếp hạng: chỉ nhận chunk có `access == "public"` và còn hiệu lực tại ngày mua (`effective_from .. effective_to` theo `changelog.md`); định tuyến tự động GPU (`Qwen3-Reranker-0.6B`) hoặc CPU (`PolicyRouter LLM → TF-IDF`) |

### Cơ chế Supersede & Gia hạn trên Profile Memory (Ví dụ thực tế)
- **Đổi ý giữa các cuộc gọi:**
  - Cuộc 1 (`call_1#1`): Khách nói *"phòng chị 25 m²"* → ghi `key="room_area_m2", value=25, superseded=0, observed_on="2026-10-15", ttl_days=180`.
  - Cuộc 2 (`call_2#2`): Khách nói *"à chị mới chuyển sang phòng 35 m² rồi"* → bản ghi `25` tự động đánh dấu `superseded=1, superseded_by="2026-10-20..."`, bản ghi mới `35` trở thành `active` (`superseded=0`, `source_call="call_2"`).
  - Cuộc 3: `CallBriefBuilder` chỉ nạp `room_area_m2 = 35 m²` vào context LLM, trong khi UI Staff/Operator xem `memory.timeline` vẫn thấy đầy đủ lịch sử `25 m² → 35 m²`.
- **Xác nhận lại thông tin cũ:** Nếu cùng giá trị ở ngày mới hơn, [`profile.py`](../../src/memory/profile.py) gọi `renew_profile_fact()` gia hạn `observed_on` và `ttl_days` mà không sinh phiên bản trùng thừa.

### Bảng TTL theo loại Fact (`SLOT_TTL` trong [`src/memory/memory_extractor.py`](../../src/memory/memory_extractor.py))

| Key bộ nhớ | TTL (ngày nghiệp vụ) | Lý do |
|---|---:|---|
| `room_area_m2`, `size`, `color` | **180 ngày** | Không gian ở và kích cỡ/màu yêu thích ổn định theo quý/nửa năm |
| `budget_vnd` | **90 ngày** | Ngân sách mua sắm biến động theo quý |
| `blocker`, `objection` | **60 ngày** | Lý do chần chừ / rào cản mua hàng cần giữ trong 2 tháng |
| `competitor_price_vnd` | **30 ngày** | Giá đối thủ biến động nhanh theo đợt khuyến mãi tháng |
| `callback_at` | **14 ngày** | Lịch hẹn gọi lại hết giá trị sau 2 tuần |

---

## 2.2. Hệ thống Truy hồi Chính sách (Hybrid RAG — 114 chunks)

1. **Chuẩn bị tri thức & Phân quyền tài liệu ([`policy_loader.py`](../../src/memory/policy_loader.py)):**
   - Parse các header `## [XX-nn] Tiêu đề` trong 14 file chính sách BTC (`99` chunks) và nạp thêm `data/kb_supplement/bo-sung-tri-thuc.md` (`15` chunks `[BS-01..BS-15]`) trừ khi `KB_SUPPLEMENT=off`.
   - Kiểm tra nhãn thời gian từ `changelog.md` (ví dụ tài liệu cũ `chinh-sach-doi-tra-v2026-06-HET-HIEU-LUC.md` tự động bị loại khi truy vấn ngày ≥ `2026-10-01`) và ẩn toàn bộ tài liệu nội bộ (`access != "public"`).

2. **Hai nhánh truy hồi theo phần cứng (`VECTOR_BACKEND`):**
   - **Nhánh Mặc định trên GPU (`qwen_rerank`, cấu hình số nộp `m1_final12`):** Chạy `BM25` (chuẩn hóa bỏ dấu + cặp từ) **hợp với** `Qwen3-Embedding-0.6B` để gom ứng viên top-k, sau đó dùng **`Qwen3-Reranker-0.6B`** chấm điểm lại cặp *(truy vấn mở rộng lời khách + nội dung chunk)*. Nạp sẵn model lúc khởi động server. Kết quả đo trên 60 câu `rag/qa_labeled.json`: **Recall@3 = 89,8% · Recall@5 = 93,2% · Multi-hop@5 = 83,3%** (319ms p50 / 608ms p95 trên RTX).
   - **Nhánh Dự phòng trên CPU (`tfidf` / `PolicyRouter`):** Khi máy không có GPU (hoặc đặt `VECTOR_BACKEND=tfidf` trong demo), `PolicyRouter` LLM chọn danh mục file + ngày mua kèm trích dẫn nguyên văn (hỗ trợ từ chối 60% câu hỏi dò thông tin nội bộ), sau đó `TfidfBackend` xếp hạng trong các file đã chọn. Nếu router lỗi, tự fallback về TF-IDF toàn bộ kho public (33ms p50).

---

## 2.3. Bộ trích Bộ nhớ 2 Tầng (`src/memory/memory_extractor.py`)

| Tầng | Thành phần | Tần suất chạy | Cách thức hoạt động & Kiểm chứng |
|---|---|---|---|
| **Tầng 1 — Slot Dễ** | `extract_easy_slots` | Mỗi lượt khách nhắn/nói | Chạy thuần Regex/từ điển (0 chi phí LLM, 0ms latency): bắt diện tích phòng, có trẻ nhỏ, `size`, `color`, ngân sách kèm từ khóa (`ngân sách / tầm giá / dưới / tối đa`), và thời điểm hẹn gọi lại |
| **Tầng 2 — Slot Khó** | `CallFinalizer` + `HardSlotExtractor` | Chỉ **3 thời điểm đóng**: `end` · `handoff` · `timeout` | Gọi LLM **tối đa 1 lần / thời điểm kích hoạt** (nếu đã trích khi `handoff`, lúc `end` chỉ trích phần hội thoại phát sinh thêm). Trích: `blocker`, ngân sách nêu gián tiếp, giá đối thủ, phản đối (`objection`), mục tiêu cuộc gọi. **Grounding cứng:** mọi con số LLM trả về phải tồn tại trong lời khách, che PII và kiểm kiểu dữ liệu trước khi lưu |

---

## 2.4. Mô hình Single-Writer (`mcp-memory`) & Cơ sở dữ liệu Hợp nhất

Toàn bộ chế độ chạy ứng dụng/demo lưu chung trong **1 file SQLite duy nhất**: `data/team4shop.db` (tạo bằng `scripts/seed_demo_db.py`, không nằm trong git) (`WAL` mode, `PRAGMA foreign_keys = ON`, `PRAGMA secure_delete = ON`, `timeout = 30s`), trong khi bộ chấm điểm `run_eval.py` luôn cô lập sang DB riêng (`data/harness_memory.db` hoặc `:memory:`):

### Phân chia quyền ghi trên `data/team4shop.db` (Tổng 17 bảng)

1. **Nhóm Portal Writer — [`api/customer_store.py`](../../api/customer_store.py) (13 bảng):**
   - *Khách & Định danh:* `customers` (`phone` khóa chính, `customer_id`, tên, xưng hô), `customer_identities` (`kind = web_account | zalo | facebook`, `value`, cờ `verified`).
   - *Tài khoản & Phiên:* `customer_accounts`, `auth_sessions`, `staff_accounts`, `staff_sessions`.
   - *Hội thoại, Hand-off & Giám sát:* `conversations` (kênh, `external_ref = zalo:<id> | fb:<psid>`, `handoff_status`, `handoff_brief` JSON chứa `handoff_via_web` và `call_ended`), `messages`, `conversation_tool_logs`, `conversation_turn_traces` (trace đã che PII), `conversation_knowledge_gaps`.
   - *Đơn hàng Portal & Schema:* `portal_orders`, `schema_version` (`PORTAL_MIGRATIONS`).

2. **Nhóm Agent Memory Writer — CHỈ `mcp-memory` ([`src/memory/sqlite_store.py`](../../src/memory/sqlite_store.py), 4 bảng):**
   - `customer_profiles` (`customer_id, key, value, confidence, source_session, observed_at, ttl_days, superseded, superseded_by, source_call, source_turn, source_channel, observed_on`).
   - `episodic_records` (`customer_id, session_id, call_index, call_date, channel, customer_goal, product_advised, price_quoted_vnd, promo_code, promo_expiry, blocker, outcome, summary, created_at`).
   - `working_sessions` (`session_id, state_json, updated_at`).
   - `identity_links` (`contact_hash` băm `SHA-256` có salt → `master_customer_id`, `created_at`).

---

## 2.5. Bảo vệ PII (`PiiVault`) & Quyền Xóa Dữ Liệu (Nghị định 13)

- **Che PII tại tiến trình biên ([`src/privacy/pii_vault.py`](../../src/privacy/pii_vault.py)):**
  - SĐT người gọi chuyển thành `CURRENT_CUSTOMER`, SĐT khác thành `<PHONE_n>`, địa chỉ thành `<ADDR_n>`, CCCD/TK ngân hàng thành `<ID_n>`.
  - Đối tượng `PiiVault` chặn `pickle`/`copy`, hàm `__repr__` không in giá trị thật → SĐT/địa chỉ thô không bao giờ đi vào prompt LLM, DB `customer_profiles`, hay file trace JSONL.
  - Chỉ mở token có chọn lọc khi gọi đúng `(tool, field)` trong danh sách `UNMASK_ALLOWED` (ví dụ `order.create` chỉ được mở `customer_phone`, `address`), còn `<ID_n>` không bao giờ mở kể cả khi trả lời khách.
- **Xóa trọn vẹn khách hàng (`DELETE /api/staff/customers/{phone}`):**
  - Portal xóa sạch dữ liệu khách ở 13 bảng (`customer_store.py`).
  - Backend sử dụng view quyền đặc biệt **`Operator`** gọi `memory.delete_customer(customer_id)` → xóa sạch toàn bộ các phiên bản fact (kể cả đã `superseded`), episodes, working sessions, identity links trên `mcp-memory`, thực thi `PRAGMA secure_delete = ON` + `PRAGMA wal_checkpoint(TRUNCATE)` để xóa dấu vết trên trang bộ nhớ đĩa WAL, và thông báo các listener RAM (`_open_stores`) giải phóng cache.
