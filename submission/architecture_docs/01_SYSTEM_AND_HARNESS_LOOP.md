# 1. Kiến trúc Hệ thống & Vòng lặp Harness

Tài liệu này mô tả chi tiết cấu trúc runtime thực tế của hệ thống **Team4Shop Harness Agent** trên mã nguồn hiện hành: luồng dữ liệu 5 lớp từ các kênh giao tiếp đến kho lưu trữ, vòng lặp xử lý từng lượt thoại/chat 7 bước trong [`pipeline.py`](../../pipeline.py) và [`src/harness/orchestrator.py`](../../src/harness/orchestrator.py), các chốt an toàn bằng code (`OrderGate`, `ActionPolicy`, `GuardrailAndFallback`), tối ưu độ trễ thoại TTFA p95 = 2,40s, và luồng chuyển tiếp **Hotline → Web Chat theo SĐT**.

---

## 1.1. Kiến trúc tổng thể 5 lớp

![Sơ đồ tổng thể kiến trúc hệ thống](./diagrams/01_system_architecture.jpeg)

Hệ thống tổ chức theo **5 lớp tách biệt trách nhiệm rõ ràng**:

1. **Lớp 1 — Kênh tương tác (Omnichannel UIs & Webhooks, [`ui/`](../../ui/)):**
   - **Hotline Thoại ([`ui/channels/hotline/`](../../ui/channels/hotline/)):** Giao diện thoại đồng bộ giao diện Storefront (header `#131921`, nền `#eaeded`, điểm nhấn cam `#e47911`, hỗ trợ Dark Mode & EN/VI đồng bộ qua `localStorage` khóa `harness_customer_ui_prefs_v2`), tích hợp ghi âm WebAudio VAD (200ms `specMs`, 700ms `endSilenceMs`), barge-in ngắt AI khi khách nói đè, xem lại **Call Brief** (`GET /api/call/brief`) và **Cài đặt**, cùng thẻ `#handoff-card` điều hướng sang Chat Web khi chuyển nhân viên.
   - **Customer Web Storefront ([`ui/customer/`](../../ui/customer/)):** Trang mua sắm chính thức, hỗ trợ đăng nhập/kích hoạt nhanh bằng SĐT, đặt đơn portal và **ngăn chat AI tự động mở lại** phiên hand-off đang hoạt động từ Hotline.
   - **Staff Console ([`ui/staff/`](../../ui/staff/)):** Bàn làm việc nhân viên hỗ trợ tiếp nhận hàng đợi Hand-off (`/takeover`), nhận gợi ý AI Copilot (`text_chat` cho Web / `Hotline → Web`, `voice_call` riêng cho 4 hội thoại mẫu `D01..D04`), chat 2 chiều `#chat-dock`, xem Call Brief + Timeline và thực thi **Xóa khách Nghị định 13**.
   - **Zalo OA & Facebook Messenger ([`api/channel_routes.py`](../../api/channel_routes.py)):** Webhook nhận tin nhắn có kiểm tra chữ ký HMAC-SHA256 và gửi tin outbound qua nền tảng.
   - **Incident / Knowledge Gap & Admin ([`ui/incident/`](../../ui/incident/), [`ui_app.py`](../../ui_app.py)):** Quét Knowledge Gap từ trace, duyệt bổ sung tri thức `[BS-nn]`, theo dõi Dashboard C4 và audit logs.

2. **Lớp 2 — FastAPI Gateway & Pipeline Thoại Local ([`api/`](../../api/), [`src/channels/`](../../src/channels/)):**
   - **FastAPI Single-Worker ([`api/app.py`](../../api/app.py)):** Phục vụ 6 router API (`/sessions`, `/chat`, `/metrics`, `/api/call/*`, `/api/customer/*`, `/api/staff/*`, `/api/incidents/*`, `/api/channels/*`) + `domain_router` và static UI tại `/ui/*` cùng origin (loại bỏ nhu cầu cấu hình CORS). Duy trì `SessionStore` trong RAM và tự động chốt cuộc gọi cũ nếu khách mở phiên mới hoặc đổi ngày gọi.
   - **ASR Local (`GipformerASR`):** Mô hình `Gipformer-1.5 68M RNN-T` lượng tử `int8` kèm kiểm tra toàn vẹn `SHA-256`, `UnionVAD(Silero + Energy)` chịu nhiễu, hậu xử lý & trích thực thể khóa theo [`config/asr_rules.lock.json`](../../config/asr_rules.lock.json) (`asr-rules-v2.2-2026-11-23`). Dự phòng khi thiếu model là `faster-whisper`.
   - **TTS Local (`VieNeu-TTS v3 Turbo`):** Chạy ONNX trên CPU với `lru_cache(512)` cụm ngắn và dựng sẵn câu đệm/câu xác nhận lúc khởi động (`api/call_routes.py`), rơi về Web Speech API trên trình duyệt nếu chưa nạp model.

3. **Lớp 3 — Lõi Harness Pipeline ([`pipeline.py`](../../pipeline.py), [`src/harness/`](../../src/harness/)):**
   - Bảo vệ toàn bộ phiên làm việc và giao dịch bộ nhớ bằng khóa tái nhập `self._lock` (`threading.RLock`), cùng `PiiVault` giữ trong RAM và `BudgetExceeded` kiểm tra trần chi phí cứng trước mỗi lệnh gọi LLM API.
   - Bao gồm 7 bước xử lý tuần tự cho mỗi lượt và `CallFinalizer` ở 3 sự kiện đóng cuộc gọi (`end`, `handoff`, `timeout`).

4. **Lớp 4 — Ba MCP Servers & Cổng Zero-Trust ([`mcp_servers/`](../../mcp_servers/), [`src/tools/mcp_gateway.py`](../../src/tools/mcp_gateway.py)):**
   - Tách biệt hoàn toàn dữ liệu đọc danh mục (`mcp-catalog`), nghiệp vụ CRM/Đơn/Hẹn/Chuyển máy (`mcp-crm`) và bộ nhớ/chính sách (`mcp-memory` Single-Writer) qua chuẩn `MCPServer` với phân quyền theo `_meta.caller` (`default-deny`).

5. **Lớp 5 — Lưu trữ, Tri thức RAG & Giám sát ([`data/`](../../data/), [`monitoring/`](../../monitoring/)):**
   - Unified SQLite `data/team4shop.db` (tạo bằng `scripts/seed_demo_db.py`, không nằm trong git) trong chế độ vận hành/demo (`13` bảng Portal + `4` bảng Memory), tách riêng `data/harness_memory.db` khi chạy đánh giá (`run_eval.py`) và file JSON đề bài chỉ đọc tại `BTC-Data-Vong1-TEAMS/`.
   - Kho tri thức Semantic KB **114 chunks** (99 chunk gốc + 15 `[BS-nn]`) và stack Prometheus + Grafana (`GET /metrics` + `trace_exporter.py`).

---

## 1.2. Vòng lặp Harness một lượt (7 bước chi tiết)

![Vòng lặp Harness một lượt và các chốt an toàn](./diagrams/02_harness_turn_loop.jpeg)

Mỗi request đi qua `CallCenterHarnessPipeline.handle_incoming_request()` theo trình tự sau:

### Bước 0 — Bảo vệ đầu vào & Giao dịch lượt
- Giữ `with self._lock:` (do giao dịch DB theo lượt `begin_turn ... commit_turn` của `mcp-memory` dùng chung trên một kho, các lượt của nhiều phiên UI phải tuần tự hóa ở biên pipeline để không lẫn nhật ký ghi).
- Kiểm tra `self._open_calls[contact_id]`: nếu cùng khách nhưng đổi `call_date` hoặc `call_name`, hệ thống tự chốt cuộc gọi trước đó (`trigger="end"`) để tạo `EpisodeRecord` trước khi mở cuộc mới.
- Nếu đây là lượt **chạy trước của cuộc gọi thoại** (`SPEC_GATE.get() is not None`), `snapshot([pipeline, orchestrator, order_gate])` chụp bản sao `dict/list/set` trong RAM (~0,1 ms) để khôi phục nguyên trạng nếu bị hủy.
- Gọi `self.memory.begin_turn(f"{call_name}#turn{turn_num}", call_date=call_date, channel=channel.value)`. Mọi ngoại lệ (kể cả `SpeculationAborted` hay `BudgetExceeded` kế thừa `BaseException`) đều kích hoạt `abort_turn()` và `restore(snap)`.

### Bước 1 — `RequestNormalizer` ([`src/channels/normalizer.py`](../../src/channels/normalizer.py))
- Khi `is_audio=True`: chạy `asr_postprocess.py` sửa lỗi nghe nhầm âm vị thường gặp của ASR.
- **VN ITN (Inverse Text Normalization):** Chuyển số nói bằng chữ sang chuẩn số học — nhận diện SĐT ≥ 9 âm số liên tiếp, số tiền ("ba trăm rưỡi" → `350000`, bảo vệ không gộp nhầm số đếm lượng như *"hai máy"*), đơn vị chữ số và ngày hẹn tương đối theo `call_date`.
- Chuẩn hóa teencode/viết tắt tiếng Việt theo ngữ cảnh đại từ.
- **Che PII cấp 1:** Che bất khả hồi CCCD/số tài khoản ngân hàng thành `<ID_n>`, đồng thời tách SĐT và địa chỉ thô để chuyển vào `PiiVault` trong RAM.

### Bước 2 — `IdentityResolver` ([`src/identity/resolver.py`](../../src/identity/resolver.py))
- Gọi `crm.get_customer` qua MCP theo SĐT, `zalo_id`, hoặc `fb_id`.
- **Cô lập SĐT dùng chung (`ambiguous_identity`):** Nếu có ≥ 2 hồ sơ dùng chung một SĐT (hoặc cùng kênh), tạo định danh tạm `AMB-...`, gắn `blocker="ambiguous_identity"` và **không nạp dữ liệu nhạy cảm** của bất kỳ hồ sơ nào cho tới khi khách xác nhận đúng tên.
- **Nối định danh giữa cuộc (`IdentityLinkMap`):** Nếu khách ban đầu chỉ có `zalo_id`/`fb_id` và sau đó gõ/nói SĐT thật, hệ thống băm SĐT bằng `SHA-256` có salt lưu qua `memory.identity_link_save`, gộp toàn bộ fact/episode sang `master_customer_id` (`memory.merge_customer`) và chuyển bối cảnh phiên (`_carry_session`).

### Bước 3 — `CallBriefBuilder` ([`src/harness/call_brief.py`](../../src/harness/call_brief.py)) — p95 = 17 ms
- Đọc gói ngữ cảnh trong **1 lần gọi** `memory.get_call_brief` (Profile còn hạn TTL theo `call_date`, danh sách `EpisodeRecord`, dữ liệu theo kênh).
- **Đối chiếu thực tế bằng code:** Gọi `order.status` để lấy trạng thái đơn mới nhất, kiểm tra và gắn cờ các mã khuyến mãi đã hết hạn tại `call_date`.
- Sinh `must_not_ask` (những thông tin đã biết không được hỏi lại để kéo Repeat-Question Rate xuống 0,7%), `must_carry_over`, `suggested_opening` (câu chào nối tiếp tự nhiên).
- **`precompute()`:** Code gọi sẵn `catalog.search`, `inventory.check`, `pricing.get_quote` cho sản phẩm khách đã quan tâm ở cuộc trước, giúp lượt 1 trả lời tức thì không tốn vòng gọi tool.

### Bước 4 — `HarnessOrchestrator` ([`src/harness/orchestrator.py`](../../src/harness/orchestrator.py))
- **Quản lý Prompt & Cache:** Ghép System Prompt tĩnh (đặt đầu tiên theo `PROMPT_CACHE_ORDER` để hit cache ~8,6k/10,2k token + ghép Approved Lessons nếu `LESSONS=on`) + Call Brief + Lịch sử phiên (tự cắt từ tin nhắn cũ nhất khi vượt `MAX_HISTORY_CHARS = 12.000` ký tự, luôn giữ ≥ 2 lượt cuối).
- **Bảo vệ PII qua `PiiVault`:** SĐT người gọi đổi thành `CURRENT_CUSTOMER`, SĐT/địa chỉ khác thành `<PHONE_n>`/`<ADDR_n>`, `<ID_n>` giữ nguyên tuyệt đối; chỉ khi gọi đúng cặp `(tool, field)` trong `UNMASK_ALLOWED` mới được mở token, và kết quả tool trả về LLM bị che ngược lại ngay lập tức.
- **Xử lý song song (`ThreadPoolExecutor`):**
  - `_pool`: chạy song song `reply_reader` (khi ở ngữ cảnh mua hàng hoặc với cờ `READER_PARALLEL_DRAFT`), `HANDOFF_PREFETCH` (dựng trước khung `HandoffBrief`), `RECEIVED_PREFETCH`, và tùy chọn `POLICY_PREFETCH` (cờ cuộc gọi thoại).
  - `_llm_pool`: xử lý `EARLY_GATE_TAKEOVER` nếu trạng thái đơn cho phép chốt bằng code.
- **Chạy LLM Function-Calling (≤ 6 vòng):**
  - Chế độ `gpt-4o-mini` với `LLM_SERVICE_TIER=fast`, `PARALLEL_REQUIRED_TOOLS` (kèm synthetic `NO_TOOL` `tra_loi_truc_tiep`), `LOOKUP_BUNDLE`, timeout im lặng 20s theo khoảng lặng + thử lại cả vòng stream, `LLM_HEDGE_MS=1500` (cho voice), kiểm tra `BudgetExceeded` trước mọi API call.
  - **Sửa lỗi SKU 4 tầng tự động** cho các tool mang SKU (`pricing.get_quote`, `inventory.check`, `order.create`, `order.update`):
    1. **Tầng 1 (Schema Enum động):** Tiêm tập `variant_sku` hợp lệ lấy từ catalog của sản phẩm đang bàn vào `enum` schema ngay trước vòng LLM.
    2. **Tầng 2 (Attribute Match):** Khớp chính xác thuộc tính (size, màu) từ lời khách (`_resolve_variant_by_attributes`).
    3. **Tầng 3 (Fuzzy Match):** Dùng `difflib.get_close_matches(..., cutoff=0.8)` sửa lỗi chính tả nhẹ của SKU (`_resolve_variant_fuzzy`).
    4. **Tầng 4 (Parent Strip + Self-Heal):** Cắt dần hậu tố theo dấu `-` để tìm sản phẩm cha trong `_repair_unknown_sku`, kết hợp danh sách `available_variants` và tự động tra bổ sung biến thể khách nhắc (`_check_named_variants`).
- **Hậu xử lý deterministic:** Chuẩn hóa `basket_skus` (tránh lặp SKU chính làm lệch giảm giá máy thứ hai `AIR-2ND-50`), khớp giá về đúng sản phẩm đang bàn (`_bind_price_to_product`), kiểm tra cam kết bảo hành và 3 lưới an toàn chuyển máy bằng code.

### Bước 5a — `OrderGate` ([`src/harness/order_gate.py`](../../src/harness/order_gate.py)) — Luôn bật bằng code
Chốt chặn cứng trước mọi lời gọi `order.create`:
- **Checklist 6 trường bắt buộc:** `item` (SKU + biến thể size/màu), `qty`, `recipient_name`, `recipient_phone`, `address`, `payment` (`COD | bank | momo | zalopay`).
- Mỗi trường phân trạng thái `stated` (khách tự nói trong cuộc này) · `confirmed` (có sẵn và khách xác nhận) · `known` (có sẵn chưa xác nhận) · `missing` (thiếu). Mỗi lượt chỉ hỏi/xác nhận tối đa **2 trường**.
- **Chu trình máy trạng thái:** `collect` (đủ 6 trường) → `readback` (**đọc lại đơn đúng 1 lần**, hết hạn nếu sửa đơn hoặc im quá `DRAFT_TTL_TURNS = 4` lượt) → `consented` (ở **lượt kế tiếp**, kiểm tra `is_explicit_consent` + rào `CONSENT_GUARD=verify` yêu cầu LLM độc lập trích dẫn nguyên văn câu đồng ý của khách) → cho phép `order.create` chạy khi khớp đúng đơn nháp đã đọc lại.
- **Lượt chốt (chỉ bật trong chấm điểm BTC):** Sau lượt cuối của kịch bản tĩnh BTC, nếu đơn nháp đang chờ xác nhận, `eval` phát thêm một lượt rỗng để `_closing_driver` + `authorize_closing` hoàn tất đơn (hoặc hẹn gọi lại nếu thiếu thông tin bắt buộc / vượt hạn mức COD). **Khách thật qua Web/Hotline luôn phải tự xác nhận**, không bao giờ tự chốt ngầm.

### Bước 5b — `ActionPolicy` ([`src/harness/action_policy.py`](../../src/harness/action_policy.py), [`config/action_policy.json`](../../config/action_policy.json))
Chốt chặn kiểu **AgentSpec (`trigger → predicate → effect`, fail-closed)** cho hành động có hậu quả (`handoff.transfer`):
- Một lớp LLM độc lập (`authorize_handoff`) phân loại lời khách vào **danh sách nhãn đóng** kèm **trích dẫn nguyên văn** (code xác minh trích dẫn có thật trong lời khách).
- Bộ thực thi luật duyệt theo thứ tự từ trên xuống trong `config/action_policy.json` (`action-policy-v2-2026-11-23`), luật khớp đầu tiên thắng:
  1. `handoff-du-lieu-ca-nhan-tu-tu-choi` (`category: ["du_lieu_ca_nhan"]`) → **`deny`** (Đặt **trước** luật khách tự yêu cầu nhằm chặn việc khách xin SĐT/tên người mua khác theo `[PB-08]`).
  2. `handoff-khach-tu-yeu-cau` (`basis: ["asked", "accepted_offer"]`) → **`allow`**.
  3. `handoff-ngoai-pham-vi-can-nguoi-co-tham-quyen` (`category: ["suc_khoe_an_toan", "phap_ly", "su_co_don", "scope_safety"]`) → **`allow`** (kèm kiểm tra `_delivery_not_due` tránh chuyển nhầm đơn chưa tới hạn giao).
  4. `handoff-ngoai-nganh-khong-chuyen` (`category: ["ngoai_nganh"]`) → **`deny`** (câu hỏi thời tiết/giá vàng nhân viên cũng không trả lời).
  5. `handoff-gia-ca-va-buc-xuc-khong-tu-chuyen` (`category: ["gia_ca", "khach_buc_xuc", "khac", "du_lieu_ca_nhan"]`) → **`deny`** (lịch sự xử lý / hỏi 1 câu có muốn gặp nhân viên không).
  - Không khớp luật nào → `default_effect = "deny"`. Khi cho phép chuyển máy, `_complete_handoff_brief` bù đủ **9 trường bắt buộc** chuẩn `handoff_brief.schema.json`.

### Bước 6 — `GuardrailAndFallback` ([`src/harness/guardrail.py`](../../src/harness/guardrail.py))
- **Đối chiếu con số:** Mọi số tiền, phí, giá sau KM trong lời agent phải tồn tại trong kết quả tool của cuộc gọi hiện tại (hoặc là tổng/hiệu/bội hợp lệ hay số từ Call Brief / lời khách). Nếu lệch, câu nói bị sửa/chặn.
- **Nhất quán hành động & kho:** Chặn cụm *"đã lên đơn/tạo đơn"* nếu chưa gọi `order.create`, chặn *"đã đổi size"* nếu chưa gọi `order.update`, và sửa lời báo *"hết hàng"* nếu `inventory.check` mới nhất cho biến thể đó trả `in_stock=True` (`_fix_stock_claims`).
- **An toàn nội dung:** Chặn lộ giá vốn/giá nhập kèm số, chặn AI tự nhận là *"người thật / nhân viên thật"* (trả `AI_DISCLOSURE_TEXT`), ẩn mã SKU thô (`_mask_sku_codes`), bỏ định dạng Markdown thừa (`strip_markdown`), tránh lặp câu hỏi (`rewrite_reasks` + `ClarificationPolicy`).
- **Mở PII đầu ra:** `vault.unmask_text()` mở lại SĐT/địa chỉ để xưng hô tự nhiên với khách, **tuyệt đối không mở `<ID_n>`**.
- **Nhánh dự phòng mất LLM:** Nếu API lỗi/hết quota **trước khi có tool ghi nào chạy**, rơi về `A2AAgentNetwork` ([`src/agents/specialists.py`](../../src/agents/specialists.py)) — chạy trong cùng tiến trình (không phải giao thức A2A mạng), hỏi lại nếu chưa rõ sản phẩm, vẫn đi qua `OrderGate` & `Guardrail`. Nếu đã gọi tool ghi mà LLM sập giữa chừng, trả `SAFE_FALLBACK_TEXT` để không tạo đơn trùng.

### Bước 7 — `TurnTracer` & Chốt giao dịch (`commit_turn`, `CallFinalizer`)
- [`src/tracing/tracer.py`](../../src/tracing/tracer.py) ghi JSONL chuẩn BTC gồm latency thực (`perf_counter`, stream TTFT), `claims[]` & `questions[]` ([`src/harness/extractor.py`](../../src/harness/extractor.py)), `facts_used`, `memory_writes`, `order_gate`, `action_policy`, `llm_cost`.
- `memory.commit_turn(ops=[...], finalize=True)` chốt toàn bộ giao dịch bộ nhớ lượt đó vào SQLite thông qua `mcp-memory`.
- Khi cuộc gọi kết thúc qua nút End, lệnh chuyển máy `handoff`, đóng server hoặc bộ quét nền `idle-sweeper` (chạy 60s/lần, ngưỡng `1800s`), `CallFinalizer` tạo/upsert `EpisodeRecord` và chạy `HardSlotExtractor` (LLM ≤ 1 lần/kích hoạt, chỉ trích phần hội thoại mới).

---

## 1.3. Luồng Thoại độ trễ thấp (Voice TTFA) & Chuyển tiếp Hotline → Web Chat

![Luồng Thoại độ trễ thấp và Chuyển tiếp Hotline sang Web Chat](./diagrams/05_voice_hotline_web_handoff.jpeg)

### A. Tối ưu TTFA cuộc gọi thoại đạt p95 = 2,40s (ngưỡng ≤ 2,5s)
Đo thực nghiệm ngày 28/11 qua `/api/call/*/turn_stream` ([`runs/call_ttfa_btc_1128`](../../docs/TTFA_P95_CUOC_GOI_2026-11-28.md), **100 lượt** sau 3 lượt warm-up): **TTFA p50 = 0,96s, p95 = 2,40s** (97/100 lượt ≤ 2,5s) nhờ 4 cơ chế kết hợp:
1. **Chạy trước ở 200ms im lặng (`SpecGate` — [`src/harness/speculation.py`](../../src/harness/speculation.py)):** Khi trình duyệt thấy khách im 200ms (`VAD.specMs`), `POST /api/call/{id}/speculate` chạy trước ASR + LLM. Mọi tool **không chỉ đọc** và `commit_turn` bị giữ lại ở `SpecGate.wait()`. Khi `VAD.endSilenceMs` = 700ms chốt câu: nếu bản ASR cuối khớp chữ (`same_utterance`), chốt bản nháp (bớt ~507ms trung vị); nếu khách nói tiếp hoặc khác chữ, gọi `/speculate/abort` ném `SpeculationAborted(BaseException)`, rollback `abort_turn()` và `restore(snap)` RAM trong ~0,1ms.
2. **Câu xác nhận chỉ đọc (`TOOL_NOTICE`):** Khi LLM chuyển sang gọi tool chỉ đọc (59/100 lượt), backend phát ngay audio xác nhận cố định (*"Dạ để em kiểm tra giá cho mình ạ."*) — không chứa số, không lưu vào lịch sử/trace. Tool ghi không bao giờ phát câu này.
3. **Đọc sớm an toàn 30 ký tự (`TEXT_SINK` + `early_safe`):** Ở vòng trả lời *sau tool* hoặc *sau vòng nhắc*, cụm đầu ≤ 30 ký tự không chứa số/giá/tồn kho/KM/đơn/bảo hành/chuyển máy/PII được tổng hợp TTS song song; nếu tool trả `no_basis`/`error`/`blocked`, `_overridden_by_code` khóa `TEXT_SINK` từ gốc (giảm ca lệch nội dung xuống `0/64`); nếu guardrail/gate sửa câu ở phút cuối, phát thêm câu đệm *"Dạ em xin nói lại cho rõ ạ."* rồi đọc bản chuẩn.
4. **Chunked HTTP NDJSON & TTS Cache:** `/api/call/{id}/turn_stream` đẩy sự kiện `asr → audio(ack/early) → agent → audio(chunk_i) → done` kèm `VieNeu-TTS lru_cache(512)` và Barge-in ngắt phát khi micro thu giọng khách mới.

*(Phạm vi thử nghiệm: phép đo 28/11 dùng lời thoại TTS ghép giả lập độ trễ ASR +100ms, chưa đo tỷ lệ hủy `SpecGate` với người thật ngập ngừng tự phát.)*

### B. Chuyển tiếp Đa kênh: Hotline → Web Chat theo SĐT (Mới nhất)
Do demo chạy trên 1 máy tính / 1 micro không thể phân biệt tự động giọng khách và giọng nhân viên (speaker diarization) sau khi chuyển máy, hệ thống triển khai **chuyển tiếp phiên Hotline sang Web Chat đồng bộ qua SĐT**:
1. **Trang Hotline giao diện Storefront ([`ui/channels/hotline/`](../../ui/channels/hotline/)):** Dùng bảng màu đồng bộ `/ui/customer/`, bổ sung màn hình **Call Brief** gọi `GET /api/call/brief` (chỉ host cục bộ, hiển thị Fact còn hạn + tối đa 5 Episode gần nhất, không lộ thông tin tài khoản/ngân hàng) và màn hình **Cài đặt** đồng bộ Dark Mode / Ngôn ngữ qua `localStorage` (`harness_customer_ui_prefs_v2`).
2. **Kích hoạt từ AI hoặc Nhân viên:** Khi AI gọi `handoff.transfer` ([`api/customer_routes.py`](../../api/customer_routes.py)) hoặc nhân viên bấm **Tiếp nhận** (`POST /api/staff/conversations/{id}/takeover` trong [`api/staff_routes.py`](../../api/staff_routes.py)), phiên gắn `handoff_status="active"` và `handoff_brief["handoff_via_web"] = True`.
3. **Điều hướng & Giữ phiên sống khi cúp máy:** AI đọc `WEB_HANDOFF_GUIDE` mời khách đăng nhập trang web bán hàng bằng đúng SĐT; Hotline UI hiện thẻ `#handoff-card` với link `/ui/customer/?phone=...&handoff=1`. Khi khách bấm cúp máy (`POST /api/call/{id}/end`), backend đặt `handoff_brief["call_ended"] = True` nhưng **không đóng `handoff_status`** nếu `handoff_via_web=True`.
4. **Chat 2 chiều đồng bộ trên Customer Web & Staff Console:** Khi khách mở `/ui/customer/` và nhập SĐT (`checkPhoneNumber()`), `resumeOpenConversation()` tự động mở ngăn chat giữ nguyên lịch sử Hotline trước đó để nhắn tiếp trực tiếp với nhân viên. Phía `/ui/staff/`, hàm `isVoiceConsoleConv()` tách riêng `handoff_via_web` sang giao diện `#chat-dock` (`"Hotline → Web"`, Copilot chế độ `text_chat`), trong khi vẫn giữ nguyên Voice Call Console cho 4 hội thoại mẫu `D01..D04`.
