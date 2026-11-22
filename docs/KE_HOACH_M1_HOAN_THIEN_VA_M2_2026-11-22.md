# Kiểm kê toàn hệ thống + kế hoạch hoàn thiện M1 và chuyển sang M2 (2026-11-22)

Nguồn đối chiếu: đề PDF (mục C, G, Phụ lục A), `BTC-Data-Vong1-TEAMS/DIEU-CHINH-DE.md`, mã trên nhánh `ci-tests`, `runs/m1_final12` (số nộp), `runs/m1_final13` (452 kịch bản, 1 lượt, 20/11), `docs/M1_CHECKLIST_2026-11-20.md`, `CHECKING.md`.
Ký hiệu: ✅ xong · 🟡 có nhưng chưa đủ · ❌ chưa có · ❓ chưa kiểm được.
Hạn nộp **28/11/2026** (còn 6 ngày).

---

## 1. Chỗ cần đính chính trước: cái gì thật sự thuộc M1

| Hạng mục bạn nêu | Theo đề | Hiện trạng |
|---|---|---|
| Guardrail | **M1** (tiêu chí 2, 22 %: "guardrail chống bịa giá, fallback khi lỗi"; BTC còn trừ điểm thẳng mỗi `guardrail_violation`) | 🟡 có, nhưng chưa sạch |
| RAG (Recall@k, mcp-knowledge, Semantic/KB) | **M2** (bảng tầng bộ nhớ ghi Semantic/KB = M2; Recall@k và mcp-knowledge = M2). M1 chỉ cần giá/chính sách lấy từ tool, không bịa | ✅ vượt yêu cầu M1 |
| Database | M1 chỉ đòi bộ nhớ 3 tầng + xử lý đổi ý. Không đòi DB production | ✅ M1 · 🟡 nếu tính "chạy thật" |
| Chạy trên ứng dụng thật | M1 = "web đơn giản", chat text + file ghi âm offline, 1 phiên. Voice real-time, ≥ 2 phiên đồng thời = M2 | ✅ M1 · ❌ M2 |

Phần thật sự thiếu của M1 nằm ở **dữ liệu/ASR, vòng cải tiến, guardrail, hồ sơ nộp** (mục 3), không nằm ở RAG hay DB.

---

## 2. Những gì đã làm được (đối chiếu từng mảng)

### 2.1 Guardrail (`src/harness/guardrail.py` 265 dòng + 17 test + `test_handoff_guard`, `test_stock_claim_guard`, `test_structural_guards`, `test_pii_vault`)
- ✅ Đối chiếu số tiền/phí/tồn kho trong lời agent với kết quả tool của cuộc gọi; chặn giá vốn (khi kèm con số); chặn nhận là người thật; chặn khẳng định đã lên đơn khi chưa gọi tool; PII vault che SĐT/CCCD/địa chỉ khi log và khi gửi LLM; câu AI-disclosure.
- ✅ Fallback: tool lỗi, handoff kèm brief theo `handoff_brief.schema.json`.
- 🟡 **Chưa sạch:** `m1_final12` có 8–12 vi phạm/lượt (ngưỡng 0). Báo cáo ghi nguyên nhân (bản cũ `m1_final2`): chuyển máy thừa + lộ mẫu cấm nội bộ. `m1_final13` thêm 34 `over_escalation` (đa số ở nhóm OOD/HOS).
- 🟡 Quy tắc giá vốn chỉ chặn khi **có chữ số** trong câu; tài liệu nội bộ `ghi-chu-nhap-hang-NOI-BO.md` lộ ở dạng chữ (nhà cung cấp, ngày nhập) thì regex không bắt. Chưa có Policy & Compliance agent riêng (M2).

### 2.2 RAG / chính sách (`src/memory/{policy_loader,policy_router,vector_rag,semantic_rag}.py`, `scripts/eval_rag_all.py`)
- ✅ 14 tài liệu `policy/`, phân quyền public/internal, chọn phiên bản theo ngày (bản hết hiệu lực không lọt top-3), router LLM hoặc Qwen3-reranker.
- ✅ Số đo trên 60 câu `rag/qa_labeled.json` (`runs/rag_all_rerank.txt`): Recall@3/@5 **89,8 / 93,2 %** (câu gốc), 81,4 / 81,4 % (teencode); multi-hop đủ @5 83,3 %.
- 🟡 **Từ chối đúng (abstain): unanswerable 0 %, restricted 0 %** với qwen_rerank (router cũ: 0 % và 60 %). Đây là lỗ hổng thật: câu hỏi không có trong tài liệu / tài liệu nội bộ. Chống bịa hiện dựa vào prompt + guardrail, không dựa vào ngưỡng điểm của retriever.
- 🟡 Trên 94 lời gọi `search_policy` thật: chỉ trúng 62–72 %.
- 🟡 Reranker cần GPU + model Qwen3 trong cache HF; máy khác tự rơi về router + TF-IDF (số khác).
- ❌ Chưa có `mcp-knowledge` (M2).

### 2.3 Database / bộ nhớ (`src/memory/sqlite_store.py` 437 dòng, `mcp_servers/memory_server.py`)
- ✅ SQLite WAL, 1 tiến trình ghi duy nhất (mcp-memory), nạp theo khách, giữ phiên 30 ngày, xóa khách trọn vẹn, đường dẫn tuyệt đối, tách demo/thật (D1, D2, D4–D10, D12–D15 xong).
- 🟡 **D3**: 1 ô/khách cho `product_advised`, `order_id`, `price_quoted_vnd` → khách hỏi nhiều sản phẩm/nhiều đơn chỉ giữ cái gần nhất.
- 🟡 **D11**: chưa có khóa ngoại, chưa có migration. **D16**: tên/SĐT lưu rõ, không mã hóa at-rest.
- ❌ M2: TTL theo ngày nghiệp vụ, provenance (cuộc/lượt nào), chống đầu độc bộ nhớ.

### 2.4 Chạy trên ứng dụng (`api/`, `ui/`, `monitoring/`, `.github/workflows/tests.yml`)
- ✅ FastAPI 11 endpoint (`/chat`, `/call-brief`, `/memory/timeline`, `/tools/log`, `/orders`, `/asr`, `/metrics`…), UI dựng tay + bản OpenUI, Prometheus/Grafana, trần chi phí cứng, CI chạy unittest.
- 🟡 **Không có Dockerfile/compose cho app**; chạy cần conda `nlp_env`, GPU tùy chọn, model ASR tải riêng, `.env`.
- 🟡 Chạy **1 worker, các lượt tuần tự bằng khóa pipeline** (`pipeline.py` RLock): đủ cho M1 (1 phiên), **chặn M2** (≥ 2 phiên).
- ❓ Chưa thử cài sạch theo README trên máy khác; chưa chạy lại demo 2 cuộc trên commit hiện tại.
- ❌ Không có kết nối kênh thật (Zalo/FB/hotline): kênh chỉ mô phỏng bằng `channel` + `channel_identity`. Đề M1 không đòi, nhưng nếu "ứng dụng thật" của bạn là kênh thật thì đây là việc riêng.

### 2.5 Phần còn lại đã xong
Session Continuity + Call Brief (17 ms), RQR 0,7 % (giảm ~76–87 %), TSR 87,7 %, TTFT p95 2,74 s, Total p95 3,8 s, 3 MCP server + phân quyền, order gate, ITN số tiền/SĐT/ngày, 7 tool đúng schema, script 1 lệnh + baseline 3 lượt, 277 kịch bản (211 đa phiên), Knowledge Gap Loop có mã.

---

## 3. Những gì chưa hoàn thành của M1 (xếp theo trọng số tiêu chí G)

| # | Việc | Tiêu chí (hệ số) | Ghi chú |
|---|---|---|---|
| 1 | Audio ≥ 40 cuộc / ≥ 1 giờ, 2 giọng miền (Bắc + Nam) | 1 (12 %) | Mới 4 file BTC. Dùng edge-tts, không tốn LLM |
| 2 | WER/CER/Entity Accuracy trên ≥ 20 file của nhóm + bộ ASR BTC (12 hội thoại ở `asr/`) | 1 (12 %), 4 (15 %) | Thiếu chỉ số bắt buộc số 5. Đề điều chỉnh yêu cầu đo cả bộ BTC 12 hội thoại, không chỉ 4 file |
| 3 | ≥ 120 transcript hai phía (hiện 45) | 1 | Xuất từ trace `m1_final12`, không tốn LLM |
| 4 | Đếm chính xác ≥ 10 khách đa kênh, ghi vào DATASET.md | 1 | Ước ~88 kịch bản nhắc kênh chat |
| 5 | **Vòng 1 của cơ chế cải tiến**: duyệt 9 mục KG (đều `pending`), áp dụng, đo lại trên cùng bộ test | 5 (13 %) | Lỗ hổng lớn nhất. Có thể đo trên tập con |
| 6 | Guardrail về 0 (hoặc giải thích từng ca) + sửa HOS/OOD/SEC | 2 (22 %), 4 | Xem mục 2.1, 4.1 |
| 7 | HR giá & KM 13,9 % so với ≤ 5 % | 4 | Phần lớn là "giá đúng của SP khác đáp án"; cần BTC trả lời thư hoặc nêu rõ cách tính khác |
| 8 | Đồng bộ báo cáo: mục 1–8 vẫn số `m1_final2`; làm lại 12 ca sai trên `m1_final12`; thêm bảng 452 kịch bản | 4 | Giám khảo không được thấy hai bộ số mâu thuẫn |
| 9 | ARCHITECTURE/DATASET/slides cập nhật (đang bản 11/11); nêu đủ 4 ý "prompt/tool/lỗi/chuyển người"; lý do MCP không A2A | 2, 3, 8 | |
| 10 | Chạy `reference_eval.py` trên trace `m1_final12` để chắc định dạng đúng cho bộ ẩn 41 kịch bản | 4 | Không tốn LLM |
| 11 | Video 5–8 phút (có kịch bản 2 cuộc gọi) | 6 (13 %) | Chưa quay |
| 12 | Cài sạch theo README, gộp nhánh vào `main`, track 10 file `SAMPLE-H*` | F | |
| 13 | Sửa 1 test fail (`test_unknown_product_returns_nothing_instead_of_unrelated_models`, nghi do hàm khớp gần đúng mới trong `textmatch.py` — chưa kiểm chứng) và commit 3 file đang dở | — | |
| 14 | Exemplar Bank | 5 | **Không có mã** (grep không thấy). M1 chỉ cần 1 cơ chế nên có thể bỏ, nhưng ghi rõ trong báo cáo |

---

## 4. Kế hoạch 6 ngày (22 → 28/11)

Nguyên tắc: việc không tốn LLM làm trước; mọi lần gọi LLM thật phải xin duyệt kèm ước tính VND (quy ước của dự án). Mốc tham chiếu chi phí: 452 kịch bản × 1 lượt ≈ 115.000 VND; 277 × 3 lượt ≈ 178.000 VND.

### 4.1 Ngày 22/11 (hôm nay) — dọn nền
- Sửa test fail, chạy lại bộ test liên quan (không chạy cả 1.136 test, mất ~86 phút trên máy), commit 3 file + `docs/`.
- Phân loại ca trượt của `m1_final13` thành **3 nhóm**: (a) lỗi hệ thống thật, (b) kịch bản chấm quá chặt theo chuỗi chữ (`must_say_any`, "hỏi > 1 câu" mà bộ chấm BTC chưa hỗ trợ), (c) đáp án sai. Đây là quyết định của bạn: bộ HOS/OOD/SEC do nhóm viết, không phải bộ ẩn của BTC.
- **Bạn quyết:** gửi thư HR cho BTC chưa; duyệt 9 mục KG.

### 4.2 Ngày 23/11 — dữ liệu + ASR (không tốn LLM)
- Sinh audio TTS ≥ 40 cuộc ≥ 1 giờ, giọng Bắc + Nam; chạy WER/CER/Entity Accuracy ≥ 20 file + 12 hội thoại BTC; áp luật quay lại whisper nếu gipformer kém.
- Xuất ≥ 120 transcript từ trace; đếm đa kênh; cập nhật DATASET.md.

### 4.3 Ngày 24/11 — guardrail + vòng cải tiến
- Guardrail: (1) handoff khi khách đòi người thật/nghi bot; (2) không handoff khi chỉ hỏi ngoài phạm vi (từ chối lịch sự); (3) chặn lộ tài liệu nội bộ cả dạng chữ; (4) ngưỡng từ chối khi retriever không có đoạn đạt điểm (sửa abstain 0 %). Viết test cho từng ca.
- KG vòng 1: áp 9 mục đã duyệt vào tài liệu + thêm vào bộ test; đo **tập con** câu liên quan (xin trần ~10–20k VND) để có số vòng 0 → vòng 1.

### 4.4 Ngày 25/11 — đo lại và báo cáo
- Đo lại nhóm HOS/OOD/SEC + các kịch bản đã sửa guardrail (xin duyệt trần; không cần chạy lại cả bộ).
- Nếu mã lõi đổi: 3×277 chốt số nộp mới (~178k, cần duyệt). Nếu không: giữ `m1_final12`.
- `reference_eval.py` kiểm định dạng trace; làm lại 12 ca sai; đồng bộ EVALUATION_REPORT 1–8.

### 4.5 Ngày 26/11 — hồ sơ
- ARCHITECTURE (4 ý + lý do MCP + sơ đồ), DATASET, slides ≤ 15 theo số cuối.
- Cài sạch theo README trên máy/thư mục mới; gộp `main`; gắn tag `m1-nop-2026-11-28`.

### 4.6 Ngày 27/11 — video + dự phòng
- Chạy demo 2 cuộc trên commit tag, quay 5–8 phút kèm chạy script đánh giá + bảng baseline.

### 4.7 Ngày 28/11 — nộp, chỉ sửa lỗi nghiêm trọng

**Cắt nếu thiếu thời gian (theo thứ tự cắt):** Exemplar Bank (không làm) → 3×277 chạy lại (giữ `m1_final12`) → đo 452 đầy đủ (chỉ đo tập con) → Dockerfile.

---

## 5. Bước chuyển sang M2

Đề: "Chỉ làm M2 khi M1 đã chạy ổn định", và cảnh báo lỗi số 1 là dồn thời gian vào voice. Vì vậy:

### 5.1 Cổng chuyển (làm xong mới mở nhánh M2)
1. Tag `m1-nop-2026-11-28` + gói `submission/` đã nộp, không sửa tiếp.
2. Golden set cố định = 277 kịch bản + 175 `SAMPLE-*`; mọi thay đổi M2 phải đo hồi quy trên bộ này (luật cũ của dự án: không so với commit liền trước, so với mốc tốt).
3. Nhánh `m2` cắt từ tag; cấu hình M1 vẫn là mặc định, M2 bật bằng cờ.
4. Bảng "chỉ số M1 không được tụt": TSR ≥ 87 %, RQR ≤ 1 %, TTFT p95 ≤ 3 s, guardrail không tăng.

### 5.2 Thứ tự M2 (theo giá trị / rủi ro, voice để cuối)

| Đợt | Việc M2 | Tận dụng cái đã có | Ghi chú |
|---|---|---|---|
| **A. Nền (1 tuần)** | Bỏ khóa tuần tự → ≥ 2 phiên đồng thời (khóa theo khách thay vì toàn pipeline; kiểm `MemoryService` an toàn đa luồng) | API + mcp-memory 1 ghi | Chặn nhiều mục M2; làm đầu |
| | LLM-judge 12 tiêu chí + customer simulator 8 quy tắc, 3 seed + kappa ≥ 20 mẫu | `scripts/llm_judge.py`, `manual_20.csv` (đang chờ bạn chấm tay), `simulator/` BTC | Rubric BTC có sẵn `llm_judge_rubric.json` |
| | `mcp-knowledge` (RAG chính sách) + `mcp-order`; phân quyền theo tool | `config/mcp_permissions.json` | Recall@3/@5 đã có số |
| | Policy & Compliance agent: tách guardrail thành tác tử có trạng thái chung | `guardrail.py` | Đề đòi chỉ ra 1 tình huống tách agent tốt hơn: dùng ca lộ nội bộ |
| **B. Cải tiến (1 tuần)** | Reflection có kiểm tra trước khi ghi; A/B kịch bản phản đối; ≥ 3 vòng; phân tích ca cải tiến gây hại; chống "hứa đại"; quay lui khi tụt | KG loop + `HumanReviewGate` | Cần ≥ 2 cơ chế |
| | Bộ nhớ: TTL theo ngày nghiệp vụ, provenance, chống đầu độc (SĐT dùng chung đã có xác minh tên) | D3/D6/D7 trong CHECKING | Làm cùng D3 (bảng `product_interests`, `order_refs`) |
| **C. Dữ liệu (song song A/B)** | 250 transcript, 100 audio / 3 giờ, ≥ 20 % nhiễu, 60 khách đa phiên (≥ 3 phiên), 30 khách đa kênh, 3 ngành / 3 miền, ≥ 100 SKU | `scripts/generate_*`, edge-tts, `audio_sim.py` | Tốn nhiều nhất, sinh theo lô có duyệt |
| **D. Voice (cuối)** | Diarization (Silero VAD/pyannote), sửa ASR bằng từ điển sản phẩm, streaming, barge-in, TTFA p95 ≤ 2,5 s, Call Brief ≤ 3 s | gipformer + VAD, `asr_postprocess.py`, TTFT 2,74 s | Chỉ bắt đầu khi A–B xong |
| **E. Sản phẩm** | Copilot cho nhân viên, cảnh báo cam kết sai, dashboard 5+ chỉ số | Grafana, `/metrics` | Dashboard đã có nền |

### 5.3 Việc hạ tầng nên làm đầu M2 (vì "chạy thật")
- Dockerfile + compose (api + prometheus + grafana), cấu hình qua `.env`, model ASR/reranker tải bằng script.
- Chuyển SQLite → Postgres chỉ khi cần > 1 máy; với demo M2 SQLite + lock theo khách là đủ. Ghi rõ quyết định này trong ARCHITECTURE (tiêu chí 7: mở rộng theo số khách, chi phí/cuộc).
- Nếu muốn kênh thật (Zalo OA/FB): làm adapter ở `src/channels/` phát vào `/chat`, không đổi lõi.

---

## 6. Rủi ro và điều chưa kiểm
- Tôi chưa chạy lại test, demo, hay LLM trong lần kiểm này; số liệu lấy từ file đã lưu.
- Chưa đọc `submission/ARCHITECTURE.md` để xác nhận đủ 4 ý đề yêu cầu.
- Nguyên nhân test fail ở mục 3 (#13) là suy đoán.
- Bộ test 1.136 test chạy ~86 phút trên máy nhưng CI đặt timeout 30 phút; chưa rõ CI có xanh không (phần lớn test cần model được bỏ qua).
- `m1_final13` chỉ 1 lượt, 452 kịch bản; sai số 1 seed ≈ ±5 điểm TSR.
