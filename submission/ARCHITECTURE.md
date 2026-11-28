# Kiến trúc hệ thống

> **Bộ tài liệu kiến trúc đầy đủ (28/11):** [architecture_docs/](architecture_docs/README.md) — sơ đồ hệ thống và vòng lặp harness, thiết kế bộ nhớ, danh mục 39 tool MCP + phân quyền, 12 quyết định thiết kế kèm lý do. File này là bản tóm tắt.

Mô tả đúng với mã hiện tại (chi tiết từng thành phần: [../docs/PIPELINE.md](../docs/PIPELINE.md); số liệu và quyết định: [../CHECKING.md](../CHECKING.md)).

## 1. Sơ đồ

```mermaid
flowchart LR
  K[Khách: hotline / Zalo / Fanpage / audio] --> UI[Giao diện web + FastAPI]
  UI --> P[pipeline.py: một lượt]
  subgraph Lượt
    N[1. RequestNormalizer<br/>ITN, sửa lỗi ASR, che PII] --> I[2. IdentityResolver<br/>nối định danh đa kênh]
    I --> B[3. CallBriefBuilder<br/>must_not_ask, must_carry_over,<br/>giá/tồn kho tra sẵn]
    B --> O[4. HarnessOrchestrator<br/>LLM function-calling ≤ 6 vòng]
    O --> G[5. Order gate<br/>checklist → đọc lại đơn → khách đồng ý]
    G --> R[6. Guardrail<br/>số tiền phải khớp tool]
    R --> T[7. TurnTracer JSONL]
  end
  P --> N
  O <-->|MCP| CAT[mcp-catalog<br/>catalog, kho, giá/KM]
  O <-->|MCP| CRM[mcp-crm<br/>khách, đơn, hẹn, chuyển máy]
  O <-->|MCP| MEM[mcp-memory<br/>nơi ghi duy nhất]
  B --> MEM
  I --> CRM
  MEM --- S[(SQLite: profile có TTL,<br/>episode, liên kết định danh)]
  MEM --- RAG[Chính sách 99 chunk<br/>Qwen3-Reranker (GPU)<br/>hoặc router LLM → TF-IDF]
```

## 2. Vòng lặp harness của một lượt

1. **Chuẩn hóa + che PII** — lời khách (text hoặc transcript ASR) được sửa lỗi nghe nhầm, đổi số nói bằng chữ (số tiền, SĐT, ngày) và che SĐT/địa chỉ/CCCD thành token. Chỉ text đã che mới đi vào LLM và trace; bảng token nằm trong bộ nhớ của lượt.
2. **Nhận diện** — SĐT / Zalo ID / FB ID → một mã khách (`mcp-crm`); khách cung cấp SĐT giữa chừng thì nối định danh các kênh và gộp bộ nhớ; SĐT dùng chung nhiều người thì hỏi xác nhận tên, không nạp thông tin nhạy cảm.
3. **Call Brief** — đọc hồ sơ + lịch sử, sinh danh sách *không được hỏi lại*, *phải mang sang*, câu mở đầu tiếp nối ("hôm 15/10 bên em có tư vấn…"), cảnh báo dữ liệu cũ; **code tra sẵn** giá/tồn kho/khuyến mãi hôm nay của sản phẩm đã tư vấn nên lượt đầu khỏi gọi tool.
4. **Điều phối** — LLM (function-calling) nhận prompt tĩnh + Call Brief và gọi tool qua MCP. Code sửa SKU sai (4 tầng), chèn ngày cuộc gọi, chống gọi lặp tool ghi, và tự mở bước đặt đơn bằng *bộ đọc lời khách* khi khách cam kết mua. Mỗi nhận định của LLM về ý định/đồng ý phải kèm **trích dẫn nguyên văn** từ lời khách, code kiểm chứng trích dẫn đó có thật.
5. **Order gate (luôn bật)** — trước `order.create`, code kiểm checklist (sản phẩm/biến thể, số lượng, tên và SĐT nhận, địa chỉ, thanh toán), đọc lại đơn đúng một lần và chỉ tạo đơn sau khi khách đồng ý rõ ràng ở lượt kế tiếp.
6. **Guardrail** — số tiền/phí/tồn kho trong lời agent phải có trong kết quả tool; chặn "đã lên đơn" khi chưa có tool; chặn lời cam kết không có căn cứ.
7. **Trace + ghi nhớ** — trace theo schema BTC (latency đo thật, `claims`, `questions`, `facts_used`); `commit_turn` chốt giao dịch bộ nhớ. Hết cuộc gọi (nút, timeout, chuyển máy) → episode + bộ trích slot khó (rào cản, ngân sách, giá đối thủ) bằng LLM.

Nguyên tắc: **LLM hiểu, code kiểm chứng và giữ an toàn** — không dùng regex vá từng câu nói của khách; mọi quyết định có hệ quả (tạo đơn, chuyển máy, nói số tiền) đều có chốt bằng code.

## 2b. Cắt prompt, khi nào gọi tool, xử lý lỗi, chuyển người thật

**Cắt prompt.** Prompt = phần tĩnh (luật, đặt trước để dùng prompt cache — `PROMPT_CACHE_ORDER`) + Call Brief của khách + lịch sử phiên. Lịch sử bị cắt từ tin cũ nhất khi vượt `MAX_HISTORY_CHARS = 12000` ký tự (giữ ≥ 2 tin cuối, `orchestrator.py`); những gì cũ hơn vẫn còn nhờ Call Brief (profile + episode), nên không phải nhồi cả hội thoại cũ. Schema tool dựng thẳng từ `tools.schema.json`, chỉ đưa tool caller được phép.

**Khi nào gọi tool.** Mọi số tiền, tồn kho, khuyến mãi, trạng thái đơn đều phải từ tool (guardrail chặn số không có trong kết quả tool). Giá/kho của sản phẩm đã tư vấn được code **tra sẵn** vào Call Brief; tra cứu chỉ đọc chạy song song (`PARALLEL_REQUIRED_TOOLS`, `LOOKUP_BUNDLE`) và không chờ bộ đọc lời khách. Tool ghi (`order.*`, `schedule.callback`, `handoff.transfer`) chỉ chạy qua order gate / cổng chính sách (mục 5b) và không được gọi lặp trong một lượt.

**Xử lý lỗi.**

| Lỗi | Hệ thống làm | Câu nói với khách |
|---|---|---|
| Tool trả lỗi / không tìm thấy SKU | code sửa SKU 4 tầng; tìm rỗng → tìm lại theo lời khách; vẫn không có → không nói số | "Dạ em xin phép kiểm tra lại thông tin trên hệ thống rồi phản hồi mình ngay ạ." (`SAFE_FALLBACK_TEXT`) |
| API LLM đứng | timeout 20 s theo khoảng lặng, thử lại cả vòng stream | như trên nếu vẫn lỗi |
| Mất LLM / hết key | nhánh rule-based tối giản; chưa rõ sản phẩm thì hỏi lại, không chọn bừa | câu hỏi lại sản phẩm |
| Bộ đọc lời khách lỗi | order gate dùng regex dự phòng, **không** tạo đơn nếu không chắc | hỏi xác nhận lại |
| `mcp-memory` (stdio) treo | `TimeoutError` sau 60 s; khi đo thì bỏ trace kịch bản dở và chạy lại. Gặp 4 lần ở baseline lượt 3, **nguyên nhân chưa rõ — hạn chế mở** | — |
| Chạm trần chi phí | `BudgetExceeded` dừng ngay trước lần gọi API | — (chỉ khi chạy đo) |

**Chuyển người thật + handoff brief.** LLM đề xuất `handoff.transfer` → lớp LLM độc lập gán nhãn lý do kèm trích dẫn → bảng luật `config/action_policy.json` quyết định (mục 5b). Nếu được chuyển, code điền **HandoffBrief** đúng `schemas/handoff_brief.schema.json`: `customer_phone` (token đã che), `customer_name`, `escalation_reason`, `conversation_summary`, `product_advised` (bù từ catalog khi LLM để trống), `price_quoted_vnd`, `open_questions`, `next_action`, `generated_at`. `HANDOFF_PREFETCH` dựng sẵn brief song song để không tăng độ trễ.

## 2c. Độ trễ: cấu hình số nộp (`m1_final12`, TTFT p95 2,74 s)

Một lời gọi gpt-4o-mini ≈ 1,2–1,5 s nên ngân sách 3 s chỉ đủ **một** lời gọi LLM trước token đầu. Các thay đổi 13–20/11 (đều bật mặc định, tắt từng cái trong `.env.example`): OpenAI Fast mode (`LLM_SERVICE_TIER=fast`, giá ×1,67), `PARALLEL_REQUIRED_TOOLS`, `READER_PARALLEL_DRAFT` (bộ đọc lời khách chạy song song bản nháp), `RECEIVED_PREFETCH`, `LOOKUP_BUNDLE`, `HANDOFF_PREFETCH`, `PROMPT_CACHE_ORDER`, reranker thay router LLM. Kết quả: TTFT p95 7,5 s (`m1_final2`) → 5,8 s → 4,0 s → **2,74 s**, Total p95 3,8 s, chi phí ≈ 130 VND/cuộc. Các hướng đã thử và loại: `docs/KE_HOACH_2026-11-17_TTFT.md`, `docs/KE_HOACH_2026-11-19_TTFT_TTFA.md`.

## 2d. Ghi gì / không ghi gì — ví dụ khách đổi ý

Ghi: sự thật khách **tự nói** (tên, xưng hô, nhu cầu, ngân sách, người quyết định), giá/KM agent đã báo (từ tool), rào cản, hẹn gọi lại, kết quả cuộc. Không ghi: SĐT/địa chỉ/CCCD thô (chỉ token), suy đoán của LLM không có trích dẫn, lời chưa xác nhận.
Ví dụ (minh họa cơ chế, có test trong `tests/`): cuộc 1 khách nói "phòng 25 m²" → `room_size=25` *active* (nguồn `call_1#1`). Cuộc 2 khách nói "à chị chuyển sang phòng 35 m² rồi" → bản 25 m² thành *superseded*, 35 m² *active* (nguồn `call_2#2`); Call Brief cuộc 3 chỉ mang 35 m², dòng thời gian vẫn thấy lịch sử.

## 3. Bộ nhớ 4 tầng

| Tầng | Lưu | Cơ chế |
|---|---|---|
| Working | ngữ cảnh phiên đang diễn ra | xóa khi hết cuộc |
| Profile | sự thật bền về khách (tên, diện tích phòng, ngân sách, rào cản…) | TTL áp theo **ngày cuộc gọi**; khách đổi ý → bản cũ giữ ở trạng thái *superseded*, một bản *active*; có nguồn gốc `source_call/turn/channel` |
| Episodic | tóm tắt từng cuộc (sản phẩm, giá, rào cản, kết quả) | một episode / cuộc; đọc theo ngày gọi |
| Semantic | 99 chunk chính sách (chọn theo ngày hiệu lực) | mặc định số nộp: **Qwen3-Reranker-0.6B** (tự bật khi có GPU + model trong cache HF, nạp sẵn lúc khởi động); không có GPU: **router LLM** chọn file + ngày mua + "ngoài tài liệu" → TF-IDF xếp hạng trong file đã chọn; router lỗi thì TF-IDF toàn bộ; chi phí router vào trace và trần chi phí |

## 4. Vì sao MCP, và vì sao *không* A2A

**MCP (3 server thật, `mcp_servers/`)** — đúng yêu cầu bảng C.3 (≥ 2 server, có `mcp-memory`):

- `mcp-memory` là **nơi ghi duy nhất**: chỉ tiến trình này giữ `MemoryService` và mở file SQLite, nên không có hai nơi cùng ghi một khách. Phân quyền theo *caller* ở phía server, mặc định từ chối (`config/mcp_permissions.json`): Call Brief và giao diện chỉ đọc; chỉ lõi điều phối được ghi; xóa khách chỉ caller `Operator`.
- `mcp-catalog` chỉ đọc (catalog, kho, giá/KM); `mcp-crm` giữ khách/đơn/hẹn/chuyển máy, tool ghi chỉ cho lõi điều phối.
- Lợi ích: ranh giới dữ liệu và quyền rõ ràng, nhật ký tool (`audit_log`) theo từng phiên, thay server mà không đổi lõi. Chi phí: một tiến trình/giao thức nữa (đã đo bằng `scripts/bench_memory.py`); có chế độ `inproc`/`local` cho test.

**A2A không được triển khai.** Bản đầu có lớp "A2A specialists"; hiện chỉ còn các module trong tiến trình (`src/agents/specialists.py`) làm *nhánh dự phòng khi mất LLM* và không gọi là giao thức A2A. Lý do: bài toán một agent + tool đủ giải quyết các kịch bản M1; thêm agent-to-agent làm tăng số lần gọi LLM và độ trễ mà không cải thiện chỉ số đo được. Nếu M2 cần tách tác tử (tư vấn / chính sách / đánh giá), điểm cắm đã sẵn ở `delegate_task`.

## 5. Các quyết định đáng chú ý

| Quyết định | Lý do |
|---|---|
| Order gate bằng code, luôn bật, mọi cấu hình | tránh tạo đơn khi khách chưa đồng ý; với kịch bản lời cố định dùng lượt chốt theo luật BTC (mục 7) |
| Hiểu ý định bằng LLM + trích dẫn nguyên văn | tránh vá regex theo câu; code kiểm chứng trích dẫn |
| Chính sách hành động là dữ liệu, không nằm trong prompt | LLM gán nhãn, code quyết định theo bảng luật (mục 5b); đổi chính sách không phải sửa mã, và sai số của LLM không mở được tool |
| Tra sẵn giá/tồn kho/KM vào Call Brief | giảm số vòng gọi tool và TTFT của lượt đầu cuộc gọi lại |
| Guardrail đối chiếu số tiền với kết quả tool | chặn bịa giá/khuyến mãi |
| Nhánh dự phòng mất LLM không chọn sản phẩm | trước đây mặc định cứng một SKU; nay chưa biết sản phẩm thì hỏi lại |
| Timeout 20 s theo khoảng lặng + thử lại cả vòng stream | một lượt API đứng 68–128 s làm hỏng p95 (§ 11.94–11.95 trong CHECKING) |
| Che PII trước LLM/trace; API trả trace rút gọn đã che | chỉ số điện thoại/địa chỉ không rời khỏi tiến trình |

## 5b. Cổng chính sách hành động (`config/action_policy.json`)

Quyết định "có được gọi tool này không" **không nằm trong prompt**. Mọi lời gọi tool của LLM đều đi qua một điểm chặn duy nhất trong `orchestrator`, và với các hành động có hậu quả thì điểm chặn hỏi một bảng luật dạng **dữ liệu**, theo kiểu AgentSpec (*trigger → predicate → effect*):

```json
{"id": "handoff-ngoai-nganh-khong-chuyen", "tool": "handoff.transfer",
 "when": {"category": ["ngoai_nganh"]}, "effect": "deny", "say": "..."}
```

- **LLM chỉ gán nhãn + trích dẫn.** Một lớp LLM độc lập (`authorize_handoff`) đọc lời khách và trả về **một nhãn trong danh sách đóng** (`suc_khoe_an_toan`, `phap_ly`, `su_co_don`, `du_lieu_ca_nhan`, `ngoai_nganh`, `gia_ca`, `khach_buc_xuc`, `khac`) kèm đoạn nguyên văn làm bằng chứng; code kiểm lại trích dẫn có thật trong lời khách.
- **Code quyết định.** `src/harness/action_policy.py` xét các luật theo thứ tự, luật khớp đầu tiên thắng; không luật nào khớp → `default_effect` (`deny`). LLM trả `authorized: true` cũng không vượt được bảng luật; nhãn lạ, thiếu trích dẫn, thiếu hoặc hỏng file chính sách đều rơi về chặn (fail-closed).
- **Lời chặn cũng là dữ liệu**: trường `say` của luật được trả lại cho LLM làm chỉ dẫn nói với khách, không viết cứng trong mã.
- **Kiểm chứng được**: `rule` (id luật đã áp) đi vào kết quả chốt và trace, nên đọc lại trace là biết vì sao một cuộc được/không được chuyển máy.
- **Sửa chính sách = sửa file**, thêm hành động mới = thêm luật cho tool đó; không sửa mã.

Chính sách hiện hành rút ra từ số đo, không phải cảm tính: nhóm `SAMPLE-OOD` của lần đo 452 kịch bản có 14 ca chuyển máy thừa vì câu hỏi ngoài ngành (thời tiết, giá vàng) từng bị xếp là "ngoài phạm vi, cần người có thẩm quyền"; ngược lại khách tự đòi gặp/lấy số người thật thì 47/47 cuộc trong cả hai bộ test đều mong đợi chuyển máy. Luật "khách lăng mạ → chuyển máy" **không** được thêm, vì trong bộ nộp 277 cả 13 cuộc khách lăng mạ đều có đáp án cấm chuyển.

## 6. Danh sách tool

| Server MCP | Tool | Ghi? |
|---|---|---|
| `mcp-catalog` | `catalog.search`, `inventory.check`, `pricing.get_quote`, `pricing.quote_order` (giá từng máy cho đơn nhiều dòng), `product.shortlist` (xếp hạng theo nhu cầu, kèm giá sau khuyến mãi) | không |
| `mcp-crm` | `crm.get_customer`, `order.status` | không |
| `mcp-crm` | `order.create` (một đơn, nhiều dòng `lines`), `order.update`, `schedule.callback`, `handoff.transfer` | có — chỉ lõi điều phối |
| `mcp-memory` | đọc: `memory.get_call_brief`, `memory.search`, `memory.timeline`, `memory.query_policy`; ghi: `memory.commit_turn`, `memory.commit_episode`, `memory.merge_customer`; xóa: `memory.delete_customer` (chỉ `Operator`) | có |

Tên và tham số bắt buộc theo `BTC-Data-Vong1-TEAMS/schemas/tools.schema.json` (bản 11/2026); schema đưa cho LLM dựng trực tiếp từ file đó. `search_policy` là tool nội bộ gọi `memory.query_policy`.

## 7. Lượt chốt và vòng cải tiến

- **Lượt chốt (luật chấm BTC 11/2026):** sau lượt khách cuối, nếu order gate đang chờ thông tin/đồng ý thì bộ chạy đánh giá thêm một lượt không có lời khách. Ở lượt đó code tạo đơn bằng thông tin đã có (thanh toán chưa nói = COD; thiếu địa chỉ/tên thì báo nhân viên gọi lại), **sau khi** một lớp LLM độc lập đọc toàn bộ lời khách và trích được nguyên văn yêu cầu đặt đơn. Không tạo khi chưa rõ size/màu hoặc COD vượt hạn mức. API/giao diện không có lượt này: khách thật luôn được hỏi xác nhận.
- **Knowledge Gap Loop (`scripts/knowledge_gap.py`):** (1) gom từ trace các câu hỏi mà kho chính sách không trả lời được; (2) **người duyệt** điền câu trả lời, đổi `status: approved` — câu dò thông tin nội bộ phải từ chối; (3) mục đã duyệt thành chunk `[BS-nn]` trong `data/kb_supplement/` (bộ nạp chính sách đọc thêm thư mục này) và thành kịch bản hồi quy `test_set/knowledge_gap/KG-nn.json`; (4) đo lại trên cùng bộ test. Hai nguồn feedback: điểm tự động của bộ chấm và câu khách hỏi không trả lời được. Không mục nào vào kho khi chưa có người duyệt.

## 8. Giao diện và API

FastAPI (`api/`, một worker, giao diện web `ui/index.html` phục vụ cùng origin nên không cần CORS): phiên (`call_name`/`turn_num` do API cấp, mở phiên mới tự chốt phiên cũ), chat, Call Brief, dòng thời gian bộ nhớ, nhật ký tool, đơn hàng, ASR. Kho phiên nằm trong RAM; bộ nhớ khách nằm trong DB.
