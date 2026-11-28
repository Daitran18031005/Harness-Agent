# 4. Các Quyết định Thiết kế & Lý do (Architecture Decision Records)

Tài liệu này giải thích **vì sao** hệ thống được kiến trúc theo hình thái hiện tại dựa trên dữ liệu đo đạc thực nghiệm, ràng buộc vận hành trên Windows/GPU đơn, và bài học rút ra từ 452 kịch bản kiểm thử.

---

## ADR-01: Phân tách "LLM hiểu & đề xuất — Code kiểm chứng & giữ an toàn"

- **Bối cảnh:** Trong CSKH thương mại điện tử, ngôn ngữ tự nhiên tiếng Việt (teencode, phủ định khéo như *"khoan chốt vội"*, mặc cả, ASR nghe nhầm) không thể phân loại tin cậy bằng regex/từ khóa; ngược lại LLM thuần có rủi ro ảo giác giá/tồn kho, tự lên đơn trước khi khách chốt, hoặc để lọt thông tin nội bộ.
- **Quyết định ([`docs/LLM_VS_CODE.md`](../docs/LLM_VS_CODE.md)):**
  - Giao cho **LLM**: hiểu ngữ nghĩa/ý định (`Orchestrator`, `reply_reader`, `authorize_handoff`, `HardSlotExtractor`), **luôn bắt buộc kèm trích dẫn nguyên văn** từ lời khách.
  - Giao cho **Code**: kiểm chứng lại trích dẫn có thật trong câu nói khách, mọi quyết định có hậu quả tiền bạc/hệ thống (`OrderGate`, `ActionPolicy`, `Guardrail` đối chiếu số tiền/tồn kho với tool, `PiiVault`), và nhánh `precompute()` tra sẵn giá/kho.
- **Kết quả & Lý do:** Loại bỏ hoàn toàn hiện tượng bịa giá khỏi catalog (0/54 ca mẫu bịa số ngoài catalog), xử lý được ca `TEST-198` (*"khoan chốt... vội"*), và tránh bảo trì hàng trăm luật regex dễ gãy.

---

## ADR-02: Sử dụng 3 MCP Servers & Loại bỏ giao thức mạng A2A

- **Bối cảnh:** Kiến trúc ban đầu phác thảo cả MCP lẫn mạng lưới nhiều tác tử ("A2A specialists").
- **Quyết định:** Triển khai **3 MCP servers thật** (`mcp-catalog`, `mcp-crm`, `mcp-memory`) qua `MCPServer` + RBAC theo caller (`mcp_permissions.json`). Giữ `A2AAgentNetwork` ([`src/agents/specialists.py`](../src/agents/specialists.py)) purely làm **nhánh dự phòng in-process không LLM**, **không** triển khai giao thức Agent-to-Agent giữa các tác tử LLM.
- **Lý do & Đánh đổi:**
  - **Vì sao cần MCP:** Tách bạch ranh giới đọc/ghi dữ liệu, áp đặt RBAC `default-deny` tại từng server (tránh LLM/UI vô tình gọi `delete_customer` hoặc `order.create`), tạo `audit_log` sạch cho đánh giá và dễ thay backend mà không sửa lõi Orchestrator. Có thêm chi phí 1 tiến trình con trên `stdio` (hỗ trợ `inproc` cho demo Windows để tránh treo spawn).
  - **Vì sao KHÔNG A2A:** Bài toán CSKH tập trung một phiên có Call Brief nạp sẵn; 1 LLM Orchestrator + tập tool đầy đủ giải quyết gọn trong ngân sách TTFT ≤ 3s (`m1_final12` đạt 2,74s). Thêm hop LLM giữa các agent làm tăng 1–2s mỗi lượt mà không cải thiện TSR đo được. Nếu giai đoạn sau cần tách chuyên gia độc lập, điểm mở rộng đã sẵn sàng.

---

## ADR-03: Mô hình Single-Writer (`mcp-memory`) + Unified SQLite (`data/team4shop.db`)

- **Bối cảnh:** Demo đa kênh cho phép khách nhắn Web/Zalo/FB, gọi Hotline và nhân viên thao tác Staff Console cùng lúc. Nếu nhiều module cùng mở kết nối SQLite để ghi `customer_profiles`/`episodic_records`, SQLite sẽ dính `database is locked` hoặc ghi đè xung đột version.
- **Quyết định:**
  - Dùng chung 1 file `data/team4shop.db` (tạo bằng `scripts/seed_demo_db.py`, không nằm trong git) (`WAL`, `timeout=30s`, `secure_delete=ON`) cho vận hành để dễ sao lưu/khôi phục và tránh chia cắt dữ liệu đa kênh.
  - Chỉ **duy nhất `mcp-memory`** nắm giữ `MemoryService` và quyền ghi 4 bảng bộ nhớ (`begin_turn ... commit_turn`), trong khi [`api/customer_store.py`](../api/customer_store.py) chỉ ghi 13 bảng Portal.
  - Khi chạy chấm điểm `run_eval.py`, cô lập DB sang `data/harness_memory.db` hoặc `:memory:`.
- **Đánh đổi:** `pipeline._lock` tuần tự hóa các lượt có giao dịch bộ nhớ; khi một lượt chờ LLM (~1–3s), thao tác ghi của nhân viên chờ tối đa 30s thay vì báo lỗi. Đây là đánh đổi chấp nhận được cho single-worker demo.

---

## ADR-04: `OrderGate` luôn bật bằng Code & Lượt chốt riêng cho Eval BTC

- **Bối cảnh:** Nếu giao việc hỏi địa chỉ, đọc lại đơn và kiểm tra đồng ý cho prompt, LLM hay tạo đơn ngay khi khách mới nói *"anh lấy cái này"*, hoặc tạo trùng đơn khi khách đang hỏi đổi size (`SAMPLE-03`).
- **Quyết định:** Máy trạng thái [`OrderGate`](../src/harness/order_gate.py) chạy bằng **code và luôn bật ở mọi cấu hình** (`collect 6 fields` → `1x readback` → `consent verify ở lượt sau`), chỉ tắt chốt tự động với khách thật. Riêng khi chạy bộ đánh giá kịch bản lời cố định BTC (vì lời khách không phản hồi thêm sau lượt cuối), `eval` bổ sung 1 lượt chốt (`authorize_closing`) có kiểm tra trích dẫn yêu cầu đặt đơn và không tự tạo đơn khi đã có đơn sản phẩm đó hoặc thiếu thông tin/sai COD.
- **Kết quả:** Ngăn triệt để việc chốt đơn nhầm khi khách đang đổi ý/đổi size, nâng `SAMPLE-03` đạt chuẩn, giữ tính trung thực 100% ở chế độ live customer.

---

## ADR-05: Chính sách Hành động dạng Dữ liệu (`ActionPolicy` AgentSpec)

- **Bối cảnh:** Lúc đánh giá mở rộng 452 kịch bản (`m1_final13`), hệ thống chuyển máy thừa 14 ca `SAMPLE-OOD` (hỏi thời tiết, giá vàng) và 8 ca `SAMPLE-SEC` (khách xin SĐT/tên khách khác bị LLM coi là *"xin số người thật"*), kéo vi phạm guardrail lên 34 ca.
- **Quyết định ([`config/action_policy.json`](../config/action_policy.json)):** Chuyển toàn bộ logic cho phép/cấm `handoff.transfer` thành **bảng luật dữ liệu thứ tự ưu tiên** (`trigger → predicate → effect`, fail-closed `deny`). LLM (`authorize_handoff`) chỉ gán 1 nhãn đóng + trích dẫn; code chạy bảng luật để quyết định. Ngày 28/11 đặt rule `du_lieu_ca_nhan → DENY` lên **vị trí số 1** trước luật `asked → ALLOW`.
- **Lý do:** Sửa chính sách không cần sửa code hay prompt phức tạp; sai số dự đoán của LLM (hoặc nhãn lạ) đều fail-closed an toàn; mọi quyết định để lại `rule_id` truy vết được trong trace.

---

## ADR-06: Sửa lỗi SKU 4 Tầng & Chuẩn hóa Đơn Nhiều Dòng (`pricing.quote_order`)

- **Bối cảnh:** Catalog chứa nhiều SKU biến thể dài (`SKU-GIAY-40-DEN`); LLM thỉnh thoảng tự sáng tác chuỗi variant hoặc lặp `SKU` vào `basket_skus` làm sai khuyến mãi giảm 50% máy lọc không khí thứ hai (`AIR-2ND-50`).
- **Quyết định:** Áp dụng **4 tầng sửa SKU** trong [`src/harness/orchestrator.py`](../src/harness/orchestrator.py) (Dynamic Enum Schema → Attribute Match → Fuzzy ≥ 0.8 → Parent Strip + `available_variants` self-heal), làm sạch `basket_skus`, và hỗ trợ đầy đủ `pricing.quote_order` + `order.create(lines=[...])` chuẩn BTC 11/2026.

---

## ADR-07: Chiến lược Tối ưu Độ trễ Text (`TTFT p95 7,5s → 2,74s`)

- **Bối cảnh:** Một lần gọi `gpt-4o-mini` tốn ~1,2–1,5s. Trong ngân sách TTFT p95 ≤ 3s, hệ thống chỉ cho phép **tối đa 1 vòng LLM nối tiếp** trước khi phát token trả lời đầu tiên.
- **Quyết định (`m1_final12` mặc định bật toàn bộ):**
  1. Bật `LLM_SERVICE_TIER=fast` (đánh đổi giá ×1,67 → ~130 VND/cuộc để giữ TTFT p95 2,74s).
  2. `PROMPT_CACHE_ORDER`: đặt System Prompt + approved lessons cố định lên đầu (hit ~8,6k/10,2k token cache).
  3. `CallBriefBuilder.precompute()`: tra sẵn giá/kho sản phẩm đã tư vấn → lượt đầu trả lời ngay.
  4. `READER_PARALLEL_DRAFT`, `PARALLEL_REQUIRED_TOOLS`, `LOOKUP_BUNDLE`, `HANDOFF_PREFETCH`, `RECEIVED_PREFETCH`: triệt tiêu chờ tuần tự bộ đọc lời khách và nhiều tool tra cứu.
  5. Thay `PolicyRouter` LLM bằng `Qwen3-Reranker-0.6B` trên GPU cho `search_policy` (giảm độ trễ trung vị tra chính sách từ ~1,35s xuống ~0,43s).
  6. Timeout im lặng 20s/khoảng lặng + thử lại cả vòng stream (cắt đuôi treo 68–128s).

---

## ADR-08: Chiến lược Đạt TTFA Cuộc gọi Thoại `p95 = 2,40s (≤ 2,5s)`

- **Bối cảnh:** Cộng dồn ASR + LLM + TTS VieNeu CPU (~16ms/ký tự) ban đầu đạt TTFA nội dung p95 ~4,54s.
- **Quyết định (M2, [`docs/TTFA_P95_CUOC_GOI_2026-11-28.md`](../docs/TTFA_P95_CUOC_GOI_2026-11-28.md)):**
  - Tận dụng 500ms giữa `VAD.specMs = 200ms` và `VAD.endSilenceMs = 700ms` để chạy trước lượt dưới **`SpecGate`** (giữ toàn bộ tool ghi + `commit_turn`, hủy tức thì không rác dữ liệu khi khác chữ).
  - Thêm `TOOL_NOTICE` (âm thanh xác nhận cho tool chỉ đọc) + `TEXT_SINK` đọc sớm 30 ký tự an toàn (`early_safe` + khóa `_overridden_by_code` giảm lệch nội dung về `0/64`) + `VieNeu-TTS lru_cache(512)` + `POLICY_PREFETCH=on` + `LLM_HEDGE_MS=1500`.
- **Giới hạn ghi nhận trung thực:** Đạt **2,40s** (97/100 lượt ≤ 2,5s) nhưng biên an toàn mỏng (~0,1s), phép đo 28/11 dùng audio TTS + giả lập ASR +100ms, chưa đo tỷ lệ hủy `SpecGate` với người thật nói ngập ngừng.

---

## ADR-09: Chuyển tiếp Hotline → Web Chat theo SĐT (Giải bài toán mất tách giọng chung 1 máy)

- **Bối cảnh:** Khi demo cuộc gọi thoại và chuyển cho nhân viên thật trên **cùng một máy tính / 1 micro**, luồng audio đơn kênh không có cơ chế speaker diarization ổn định để biết lúc nào khách nói, lúc nào nhân viên nói; việc dùng chung hộp thoại call trên Staff Console gây nhiễu ngữ cảnh và ASR đè lên lời nhân viên.
- **Quyết định (Triển khai mới nhất):**
  - Hotline AI giữ nguyên trải nghiệm thoại siêu nhanh (`Gipformer` + `VieNeu-TTS`) nhưng khi xảy ra hand-off (AI gọi `handoff.transfer` hoặc Nhân viên bấm `Tiếp nhận`), hệ thống gắn `handoff_via_web = True` và hướng dẫn khách mở `/ui/customer/` đăng nhập bằng **đúng SĐT**.
  - Nâng cấp Hotline UI đồng bộ **Storefront theme** (`#131921`/`#eaeded`/`#e47911`), bổ sung **Call Brief** (`GET /api/call/brief`) & **Settings** đồng bộ chung `localStorage` với trang Customer, thêm thẻ `#handoff-card`.
  - Khi khách cúp máy Hotline (`POST /api/call/{id}/end`), đặt `call_ended=True` nhưng giữ nguyên phiên hand-off; Customer Web tự mở ngăn chat nối tiếp lịch sử Hotline, Staff Console mở `#chat-dock` (`Hotline → Web`, Copilot `text_chat`) trong khi vẫn giữ nguyên Voice Call Console cho 4 bộ mẫu đánh giá `D01..D04`.

---

## ADR-10: Khóa Luật ASR & Chọn `Gipformer-1.5 68M + UnionVAD`

- **Bối cảnh:** Khi đo ASR trên 241 file (~4h49m), `whisper base` đạt WER 41,8% nhưng **trượt 37/37 số điện thoại (0%)**, tức cứ lên đơn là hỏng SĐT.
- **Quyết định:** Chọn **`Gipformer-1.5 68M ONNX int8`** kèm `UnionVAD(Silero + Energy)` chịu nhiễu (WER **9,6%**, Entity tiền **97,4%**, Entity SĐT **81,1%**, RTF **0,025** — nhanh hơn 6x Whisper base) và khóa nguyên toàn bộ regex/ITN vào [`config/asr_rules.lock.json`](../config/asr_rules.lock.json) (`v2.2`) để chống overfitting sau khi tinh chỉnh trên `D01..D04`. Điểm yếu mở cần tiếp tục cải tiến là Entity SĐT giọng miền Trung (16,7%).

---

## ADR-11: Trần Chi phí Cứng `BudgetExceeded(BaseException)` & Định giá Tách Bạch

- **Quyết định ([`src/llm/cost_tracker.py`](../src/llm/cost_tracker.py)):** Đặt lớp ngoại lệ `BudgetExceeded` kế thừa **`BaseException`** (thay vì `Exception`) để mọi khối `try ... except Exception` trong LLM retry loop, tool loop hay policy router **không bao giờ vô tình nuốt mất** lệnh dừng khẩn cấp khi chạm ngưỡng `--max-cost-vnd` (mặc định 20.000 VND/tiến trình eval). Tỷ giá đọc từ biến môi trường `USD_TO_VND_RATE` (fallback 25.400đ), bảng giá cấu hình tại [`config/pricing.yaml`](../config/pricing.yaml).

---

## ADR-12: Cơ chế Tự cải tiến có Con người Duyệt (Knowledge Gap Loop & Reflection Lessons)

- **Quyết định:** Không cho phép agent tự động ghi tri thức hay bài học mới trực tiếp vào KB/Prompt vì rủi ro nhiễm độc prompt (prompt poisoning) hoặc rò rỉ dữ liệu khách/thông tin nội bộ (trong 56 ứng viên Knowledge Gap quét từ 3.078 lượt `m1_final12+13`, có tới **24 câu dò thông tin nội bộ/PII**!).
- **Quy trình bắt buộc duyệt tay:**
  - **Knowledge Gap Loop ([`scripts/knowledge_gap.py`](../scripts/knowledge_gap.py)):** Quét tự động từ trace → người duyệt viết câu trả lời & đổi `status: approved` → sinh chunk `[BS-nn]` tại `data/kb_supplement/bo-sung-tri-thuc.md` và kịch bản hồi quy. *(Thử nghiệm trên tập con 14 kịch bản thiếu tri thức tăng TSR từ 9/14 → 13/14; lưu ý đây mới là đo tập con, chưa đo vòng 1 trên toàn bộ 277 kịch bản).*
  - **Reflection Lessons ([`src/harness/lessons.py`](../src/harness/lessons.py)):** Chỉ nạp bài học `status == "approved"` vào phần **tĩnh** của system prompt (không phá prompt cache) khi bật `LESSONS=on`, kèm regex `_LEAK` chặn mọi định danh kịch bản hay con số giá cụ thể.

---

## ADR-13: Kiểm chứng câu trả lời bằng code thay vì thêm luật vào prompt (CRITIC + PAL, số nộp 28/11)

- **Bối cảnh:** Hallucination giá & KM 5,9 % (3 lượt, ngưỡng ≤ 5 %). Hai lỗi ổn định nhất: khách nói thêm "nhà có bé nhỏ" mà agent giữ máy không có khóa trẻ em (SAMPLE-01, sai cả 3 lượt); mua 2 máy agent tự nhân đơn giá × 2, mất KM món thứ hai (TEST-14). Lần sửa bằng **3 luật prompt** (`d1298ca`) chạy thử 13 ca thì tốt nhưng đo 3 × 277 lại tệ hơn (HR TB 6,7 %): LLM áp luật mới cả cho ca không liên quan.
- **Quyết định ([`src/harness/orchestrator.py`](../src/harness/orchestrator.py) `_critic_hard_rule`, `_pal_multi_unit_total`):**
  - **CRITIC** (Gou et al., ICLR 2024 — tự sửa nhờ phê bình qua tool): sản phẩm agent định báo giá vi phạm luật an toàn trong [`config/slot_rules.json`](../config/slot_rules.json) với điều khách đã nói → chạy lại `product.shortlist`, chuyển sang mẫu thỏa luật, báo giá thật (bộ nhớ chuyển theo).
  - **PAL** (Gao et al., ICML 2023 — phép tính giao cho chương trình): lời agent có tổng = đơn giá × k (k ≥ 2) mà chưa gọi `pricing.quote_order`, sản phẩm có KM theo số lượng → code gọi `quote_order` và thay bằng tổng thật.
- **Lý do:** cùng nguyên tắc ADR-01 — LLM đề xuất, code kiểm. Kiểm bằng code chỉ kích hoạt khi điều kiện hẹp và đo được, không đổi hành vi LLM ở các lượt khác. Kiểm trước khi đo: không kịch bản nào trong 277 có đáp án là máy thiếu khóa trẻ em → CRITIC không thể đẩy agent ra khỏi đáp án.
- **Kết quả:** số nộp `m1_final30_1128` (1 lượt × 277): HR **1,0 %**, TSR 91,7 %, TTFT p95 2,71 s. Giới hạn: 1 lượt, HR dao động lớn giữa các lượt (EVALUATION_REPORT § 0).
