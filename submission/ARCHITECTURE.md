# Kiến trúc hệ thống

Nguyên tắc chung: **LLM hiểu lời khách và đề xuất, code kiểm chứng và quyết định.** Mọi hành động có hệ quả (tạo đơn, chuyển máy, nói số tiền) đều đi qua một chốt bằng code.

## 1. Sơ đồ hệ thống

![Kiến trúc hệ thống](diagrams/01_system_architecture.jpeg)

```mermaid
flowchart LR
  K[Khách: hotline / Zalo / Fanpage] --> UI[FastAPI + giao diện web]
  UI --> P[pipeline.py]
  P --> O[HarnessOrchestrator<br/>LLM function-calling]
  O <-->|MCP| CAT[mcp-catalog<br/>catalog, kho, giá/KM]
  O <-->|MCP| CRM[mcp-crm<br/>khách, đơn, hẹn, chuyển máy]
  O <-->|MCP| MEM[mcp-memory<br/>nơi ghi bộ nhớ duy nhất]
  MEM --- DB[(SQLite: hồ sơ có TTL,<br/>episode, liên kết định danh)]
  MEM --- KB[Chính sách 114 chunk<br/>BM25 + Qwen3 reranker / TF-IDF]
```

## 2. Vòng lặp harness của một lượt

![Vòng lặp một lượt](diagrams/02_harness_turn_loop.jpeg)

1. **Chuẩn hóa + che PII** — sửa lỗi nghe nhầm, đổi số nói bằng chữ (tiền, SĐT, ngày), che SĐT/địa chỉ/CCCD thành token. Chỉ text đã che mới vào LLM và trace.
2. **Nhận diện** — SĐT / Zalo ID / FB ID → một mã khách qua `mcp-crm`. Khách đưa SĐT giữa chừng thì nối định danh các kênh và gộp bộ nhớ; SĐT dùng chung thì hỏi xác nhận tên trước khi nạp thông tin.
3. **Call Brief** (code, không LLM, p95 24 ms) — hồ sơ còn hạn + episode cũ → danh sách *không được hỏi lại*, *phải mang sang*, câu mở đầu tiếp nối ("hôm 15/10 bên em có tư vấn…"); tra sẵn giá/tồn kho/KM hôm nay của sản phẩm đã tư vấn.
4. **Điều phối** — LLM nhận prompt tĩnh (đặt trước để dùng prompt cache) + Call Brief + lịch sử phiên (cắt từ tin cũ khi quá 12.000 ký tự), gọi tool qua MCP, tối đa 6 vòng. Tool chỉ đọc chạy song song. Mỗi nhận định của LLM về ý định/đồng ý phải kèm **trích dẫn nguyên văn** lời khách; code kiểm trích dẫn đó có thật.
5. **Kiểm chứng bản nháp** — code sửa SKU sai; nếu sản phẩm định báo vi phạm luật an toàn với điều khách đã nói (vd có trẻ nhỏ mà máy không có khóa trẻ em) thì chạy lại `product.shortlist` (kiểu CRITIC); nếu agent tự nhân đơn giá × số lượng thì code gọi `pricing.quote_order` lấy tổng thật (kiểu PAL).
6. **Order gate** (luôn bật) — trước `order.create`: đủ checklist (sản phẩm/biến thể, số lượng, tên, SĐT, địa chỉ, thanh toán) → đọc lại đơn đúng một lần → chỉ tạo khi khách đồng ý rõ ở lượt sau.
7. **Action policy** — `handoff.transfer` và các tool ghi khác đi qua bảng luật `config/action_policy.json` (mục 5).
8. **Guardrail** — số tiền/phí/tồn kho trong lời agent phải có trong kết quả tool; chặn "đã lên đơn" khi chưa gọi tool; chặn nhận là người thật.
9. **Trace + ghi nhớ** — trace theo schema BTC (latency đo thật, `claims`, `questions`, `facts_used`); `memory.commit_turn` chốt. Hết cuộc (kết thúc, chuyển máy, timeout) → ghi episode + một lần LLM trích slot khó (rào cản, ngân sách gián tiếp, giá đối thủ).

**Xử lý lỗi:** tool lỗi / không thấy SKU → không nói số, câu an toàn "em kiểm tra lại rồi phản hồi mình ngay"; LLM đứng → timeout 20 s theo khoảng lặng rồi thử lại; mất LLM → nhánh rule-based, chưa rõ sản phẩm thì hỏi lại; bộ đọc lời khách lỗi → không tạo đơn; chạm trần chi phí → dừng trước lần gọi API.

**Chuyển người thật:** khi được phép chuyển, code điền đủ `HandoffBrief` theo `schemas/handoff_brief.schema.json` (SĐT đã che, tên, lý do, tóm tắt, sản phẩm, giá đã báo, câu hỏi còn mở, việc tiếp theo).

## 3. Thiết kế bộ nhớ

![Bộ nhớ và CSDL](diagrams/03_memory_and_database.jpeg)

| Tầng | Lưu gì | Cơ chế |
|---|---|---|
| Working | trạng thái phiên: sản phẩm đang bàn, bước order gate | theo lượt; dọn khi hết cuộc |
| Profile | sự thật khách **tự nói**: tên, xưng hô, diện tích phòng, có trẻ nhỏ, ngân sách, size/màu, rào cản, giá đối thủ, hẹn gọi lại | mỗi khóa một bản *active*; đổi ý → bản cũ *superseded* (vẫn xem được trong dòng thời gian); nguồn `source_call/turn/channel`; TTL tính theo **ngày cuộc gọi**: phòng/size/màu 180 ngày, ngân sách 90, rào cản 60, giá đối thủ 30, hẹn gọi lại 14 |
| Episodic | tóm tắt mỗi cuộc: mục tiêu, sản phẩm, giá/KM đã báo, rào cản, kết quả | một bản / cuộc |
| Semantic | 99 chunk chính sách BTC + 15 chunk bổ sung đã duyệt | lọc theo ngày hiệu lực, ẩn tài liệu nội bộ; GPU: BM25 + Qwen3-Embedding → Qwen3-Reranker; CPU: router LLM chọn file → TF-IDF |

Ví dụ đổi ý: cuộc 1 "phòng 25 m²" → `room_area_m2=25`; cuộc 2 "chuyển sang phòng 35 m² rồi" → 25 thành *superseded*, 35 *active*; Call Brief cuộc 3 chỉ mang 35.

**Không ghi:** SĐT/địa chỉ/CCCD thô (chỉ token), suy đoán của LLM không có trích dẫn, điều chưa xác nhận.

**Một nơi ghi:** chỉ tiến trình `mcp-memory` mở bảng bộ nhớ (`customer_profiles`, `episodic_records`, `working_sessions`, `identity_links`), nên không có hai nơi cùng ghi một khách. Bảng portal (tài khoản, hội thoại, đơn portal) do API ghi riêng.

## 4. Danh sách tool

> **Danh mục đầy đủ 39 tool** (tham số, server, quyền gọi theo caller, REST API): [TOOLS.md](TOOLS.md).

![MCP và phân quyền](diagrams/04_mcp_tools_rbac.jpeg)

| Server | Tool LLM dùng | Ghi? |
|---|---|---|
| `mcp-catalog` | `catalog.search`, `inventory.check`, `pricing.get_quote`, `pricing.quote_order` (đơn nhiều dòng, luật KM không cộng dồn), `product.shortlist` (xếp hạng theo nhu cầu theo `config/slot_rules.json`, kèm giá sau KM) | không |
| `mcp-crm` | `crm.get_customer`, `order.status` | không |
| `mcp-crm` | `order.create` (qua order gate), `order.update`, `schedule.callback` (tự dời khỏi ngày nghỉ/quá khứ), `handoff.transfer` (qua action policy) | có |
| `mcp-memory` | `memory.get_call_brief`, `memory.search`, `memory.timeline`, `memory.query_policy` (`search_policy`), `memory.commit_turn`, `memory.commit_episode`, `memory.merge_customer`, `memory.delete_customer` (chỉ `Operator`) | có |

Tổng cộng 39 tool MCP (gồm tool cấp thấp và tool quản trị cho bộ chấm). Tên và tham số theo `BTC-Data-Vong1-TEAMS/schemas/tools.schema.json`; schema đưa cho LLM dựng thẳng từ file đó. Phân quyền theo *caller* ở phía server, mặc định từ chối (`config/mcp_permissions.json`): Call Brief và giao diện chỉ đọc, chỉ lõi điều phối được ghi. Trường nội bộ (bắt đầu bằng `_`, vd giá nhập) bị lọc trước khi trả LLM.

## 5. Quyết định thiết kế và lý do

> **Bản đầy đủ 13 quyết định** (bối cảnh → quyết định → lý do → số đo kiểm chứng): [DESIGN_DECISIONS.md](DESIGN_DECISIONS.md).

| # | Quyết định | Lý do |
|---|---|---|
| 1 | LLM hiểu + trích dẫn nguyên văn, code kiểm chứng; không vá regex theo từng câu | regex vỡ với lời nói tự nhiên/teencode; trích dẫn kiểm được nên LLM không bịa được "khách đã đồng ý" |
| 2 | 3 MCP server thật; **không** dùng A2A | ranh giới dữ liệu và quyền rõ, có nhật ký tool; một agent + tool đủ cho M1, thêm agent-to-agent chỉ tăng số lần gọi LLM và độ trễ |
| 3 | `mcp-memory` là nơi ghi duy nhất | tránh ghi đè chéo hồ sơ khách; xóa khách làm ở một chỗ |
| 4 | Order gate bằng code, luôn bật | không bao giờ tạo đơn khi khách chưa đồng ý, dù LLM muốn |
| 5 | Chính sách hành động là dữ liệu (`config/action_policy.json`) | LLM chỉ gán một nhãn trong danh sách đóng + trích dẫn; code áp luật, luật khớp đầu tiên thắng, không khớp thì chặn; đổi chính sách không phải sửa mã. Luật rút từ số đo: 14 ca chuyển máy thừa vì câu hỏi ngoài ngành → luật "ngoài ngành không chuyển" |
| 6 | Call Brief tra sẵn bằng code | nạp p95 24 ms, lượt đầu cuộc gọi lại khỏi gọi tool |
| 7 | Guardrail đối chiếu số với kết quả tool | chặn bịa giá/KM; số liệu chỉ đến từ tool |
| 8 | TTL theo ngày cuộc gọi, *superseded* thay vì xóa | thông tin cũ không bị nói như mới; vẫn giữ lịch sử để kiểm |
| 9 | Ưu tiên độ trễ: Fast mode, tool đọc song song, tra sẵn, reranker thay router LLM, prompt cache | ngân sách 3 s chỉ đủ **một** lời gọi gpt-4o-mini trước token đầu; TTFT p95 7,5 s → 2,71 s, đổi lại giá ×1,67 |
| 10 | Cuộc gọi thoại: chạy trước lượt khi khách im 200 ms, câu xác nhận cố định khi tra tool, đọc sớm cụm đầu không chứa số | đạt TTFA p95 2,40 s; tool ghi luôn chờ khách nói xong mới chạy |
| 11 | Trần chi phí cứng, kiểm trước mỗi lần gọi API | không thể vượt ngân sách khi đo |
| 12 | Tự cải tiến có người duyệt (Knowledge Gap Loop) | gom câu hỏi kho không trả lời được → người duyệt → chunk `[BS-nn]` + kịch bản hồi quy; không gì vào kho khi chưa duyệt (câu dò thông tin nội bộ bị từ chối) |
