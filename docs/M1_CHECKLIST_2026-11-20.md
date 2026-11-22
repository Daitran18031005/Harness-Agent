# Mục lục kiểm tra M1 — đối chiếu đề bài (2026-11-20, hạn nộp 28/11)

Ký hiệu: ✅ xong · 🟡 có nhưng chưa đủ / chưa cập nhật · ❌ chưa làm · ❓ cần tự kiểm lại.
Nguồn: đề PDF + `BTC-Data-Vong1-TEAMS/DIEU-CHINH-DE.md`, code trên nhánh `dialogs-va-do-tre` (3187cdb).

## C.1 Dữ liệu & xử lý tiếng Việt

| Hạng mục M1 | Trạng thái | Bằng chứng / còn thiếu |
|---|---|---|
| ≥ 120 hội thoại transcript | 🟡 | `dialogs/ground_truth.json` 45 transcript + `dataset/asr` 29 cuộc + 277 kịch bản test (≈ 740 cuộc, chỉ lời khách). Thiếu một bộ ≥ 120 transcript đầy đủ hai phía. Cách rẻ: xuất trace `runs/m1_final12/cmp/r1/full.jsonl` thành transcript (không tốn LLM). |
| ≥ 40 cuộc audio / ≥ 1 giờ | ❌ | Chỉ 4 file mp3 BTC (`BTC-Data-Vong1-TEAMS/asr/audio/D01–D04`, ≈ 2,5 phút). Cần TTS (edge-tts) ≥ 40 cuộc. |
| ≥ 30 khách đa phiên | ✅ | 211 kịch bản ≥ 2 cuộc trong `test_set/`. |
| ≥ 10 khách gọi + chat (đa kênh) | ❓ | Đếm thô ~88 kịch bản có nhắc kênh chat/Zalo/FB; cần đếm chính xác theo trường `channel` và ghi vào `submission/DATASET.md`. |
| 1 ngành · 2 miền giọng | 🟡 | 1 ngành có. Audio chỉ giọng Bắc → cần thêm giọng Nam (edge-tts `vi-VN-NamMinhNeural`/`HoaiMyNeural` + văn phong Nam). |
| Catalog ≥ 30 SKU + chính sách | ✅ | BTC `catalog/products.json` 40 SKU + `policy/` 14 tài liệu. |
| Persona ≥ 3 (do dự hỏi người nhà · so giá · đã mua gọi đổi/khiếu nại) | ✅ | `khach_do_du_hoi_nguoi_nha` 38, `khach_so_gia` 57, `khach_gay_gat_khieu_nai` 25 … |
| ASR local (gipformer/Whisper) | ✅ | `model_ASR/` gipformer + VAD, `eval_asr.py`, whisper dự phòng. |
| WER/CER trên ≥ 20 file + BTC audio | ❌ | `runs/asr_report.json` chỉ trên bộ nhỏ; README ghi rõ "WER chưa đo trên ≥ 20 file". Phụ thuộc mục audio ở trên. |
| Entity accuracy số tiền + SĐT | 🟡 | Có code (`eval_asr.py`, `rescore_asr.py`); số trên ≥ 20 file chưa có. |
| Chuẩn hóa số (ITN): tiền, "249k", SĐT, ngày hẹn | ✅ | `src/common/` (`extract_amounts`, `normalize_call_date`). |
| Text: teencode / không dấu / Việt–Anh | ✅ | `scripts/check_teencode_info.py`, bộ đọc LLM-first. |
| Trích xuất có cấu trúc (intent, SP, size/màu, giá đã báo, hẹn gọi lại, người quyết định, kết quả) | ✅ | profile/episode trong `src/memory/`. |
| PII: che SĐT/CCCD/địa chỉ khi log + gửi model | ✅ | `api/` `scrub`, guardrail PII. |
| Bộ nhớ Working / Episodic / Profile | ✅ | `src/memory/` (`WorkingMemoryState`, `EpisodeRecord`, `ProfileFact`). |
| Ghi gì / không ghi gì + khách đổi ý vô hiệu giá trị cũ | ✅ | Có test; nên dẫn 1 ví dụ trong ARCHITECTURE.md. |

## C.2 Harness Agent

| Hạng mục M1 | Trạng thái | Bằng chứng / còn thiếu |
|---|---|---|
| Nhận diện khách gọi lại qua SĐT | ✅ | `crm.get_customer` + memory. |
| Call Brief trước khi bắt máy | ✅ | Nạp p95 17 ms (≤ 5 s). |
| Mở đầu bằng xác nhận tiếp nối | ✅ | Có trong demo/UI. |
| Không hỏi lại (RQR) | ✅ | RQR 0,7 % vs baseline 2,9 % (giảm ~76 %). |
| ≥ 3 tool, giá lấy từ tool | ✅ | Đủ 7 tool theo `schemas/tools.schema.json`. |
| Trình bày: cắt prompt, khi nào gọi tool, xử lý lỗi, chuyển người thật + handoff brief | 🟡 | Có trong code; cần kiểm `submission/ARCHITECTURE.md` (bản 11/11) đã nêu đủ 4 ý + câu nói với khách khi lỗi. |
| TTFT p95 ≤ 3 s · Total p95 ≤ 8 s | ✅ | 2,74 s / 3,8 s (`m1_final12`, 3×277). |
| Không giả vờ là người thật | ✅ | Có trong guardrail; kịch bản BTC kiểm. |

## C.3 MCP

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| ≥ 2 MCP server, có `mcp-memory` | ✅ | `mcp_servers/memory_server.py` + catalog/crm, phân quyền `config/mcp_permissions.json`. |
| Giải thích lý do chọn MCP | 🟡 | Kiểm ARCHITECTURE.md có đoạn "vì sao MCP không A2A". |
| Rủi ro mở | ❓ | `mcp-memory` stdio treo > 60 s ở baseline lượt 3, chưa rõ nguyên nhân — nên ghi vào hạn chế. |

## C.4 Đánh giá

| Hạng mục M1 | Trạng thái | Bằng chứng / còn thiếu |
|---|---|---|
| Script 1 lệnh in bảng chỉ số | ✅ | `run_eval.py`, `scripts/m1_final_report.py`. |
| ≥ 20 kịch bản đa phiên + ≥ 5 ca khó | ✅ | 277 kịch bản, TSR ca khó 86,2 %. |
| Đủ 5 chỉ số | 🟡 | RQR/CCR/TSR/HR có; **WER/CER thiếu** (xem C.1). |
| Baseline không-bộ-nhớ cùng bộ test | ✅ | `runs/m1_final8_baseline/` 3 lượt. Lưu ý: baseline trên commit a31204e, không phải 84cb3f7 (đã ghi giới hạn). |
| Ngưỡng: RQR giảm ≥ 40 % | ✅ | ~76 %. |
| Ngưỡng: TSR ≥ 70 % | ✅ | 87,7 %. |
| Ngưỡng: HR giá ≤ 5 % | ❌ | 13,9 % theo script (giải thích "giá đúng của SP khác đáp án" ở §4; thư hỏi BTC `docs/BAO_CAO_HR_GUI_BTC.md` — đã gửi/có trả lời chưa?). |
| Trace theo `schemas/trace_log.schema.json` + chấm bằng `reference_eval.py` | ❓ | Chạy lại `reference_eval.py` trên trace m1_final12 để chắc định dạng hợp lệ cho bộ test ẩn 41 kịch bản. |
| Phân tích ≥ 10 ca sai | 🟡 | §5 có 12 ca nhưng lấy từ `m1_final2` (cũ) — nên làm lại trên m1_final12. |
| Mục 1–8 báo cáo | 🟡 | Vẫn số `m1_final2`; chỉ §0 là số nộp. Đồng bộ lại để giám khảo không thấy hai bộ số mâu thuẫn. |

## C.5 Cải tiến

| Hạng mục M1 | Trạng thái | Bằng chứng / còn thiếu |
|---|---|---|
| ≥ 2 nguồn feedback | ✅ | Kết quả cuộc gọi + điểm chấm tự động (+ khách nhắc lại). |
| ≥ 1 cơ chế (Knowledge Gap Loop) có code | ✅ | `scripts/knowledge_gap.py`. |
| Người duyệt trước khi áp dụng | 🟡 | 9 mục trong `data/knowledge_gaps.json` đều `pending` — **bạn cần duyệt**. |
| Vòng 0 → vòng 1 trên cùng bộ test, có số chênh lệch | ❌ | Báo cáo §2(d): "chưa đo vòng 1". Đây là lỗ hổng lớn nhất của tiêu chí 5 (13 %). Có thể đo trên tập con có câu hỏi thiếu tài liệu để tiết kiệm. |

## C.6 Sản phẩm & demo

| Hạng mục M1 | Trạng thái | Bằng chứng / còn thiếu |
|---|---|---|
| Web: khung hội thoại + Call Brief + timeline bộ nhớ | ✅ | `ui/index.html`, `ui/openui/`, `api/`. |
| Demo 2 cuộc (hẹn hỏi người nhà → gọi lại, chốt) | 🟡 | Kịch bản `submission/DEMO_SCRIPT.md`, `scripts/run_demo.py`; cần chạy thử lại trên commit hiện tại. |
| Chạy script đánh giá trực tiếp trong demo | 🟡 | Chuẩn bị lệnh chấm lại không tốn LLM (`m1_final_report.py`). |

## F. Hồ sơ nộp

| Hạng mục | Trạng thái | Còn thiếu |
|---|---|---|
| Repo + README + script khởi tạo dữ liệu | 🟡 | Có README/`seed_demo_db.py`; nhánh `dialogs-va-do-tre` chưa gộp `main`; 10 file `SAMPLE-H01–H10.json` chưa track. Thử cài sạch theo README. |
| Dataset + mô tả | 🟡 | `submission/DATASET.md` (11/11) — cập nhật số liệu sau khi có audio/transcript. |
| Tài liệu kiến trúc | 🟡 | `submission/ARCHITECTURE.md` (11/11) — cập nhật các thay đổi TTFT 13–20/11. |
| Báo cáo đánh giá | 🟡 | Xem C.4 (WER, KG vòng 1, đồng bộ số, ca sai). |
| Video demo 5–8 phút | ❌ | Chưa có file video. |
| Slide ≤ 15 | 🟡 | `submission/slides.html` 15 slide nhưng số liệu từ 11/11 — cập nhật. |
| Website đủ tính năng bắt buộc | ✅ | Như C.6. |

## Thứ tự đề xuất (8 ngày còn lại)

1. Duyệt 9 mục Knowledge Gap → đo vòng 1 (tốn LLM, xin trần).
2. Sinh audio TTS ≥ 40 cuộc / ≥ 1 giờ, 2 giọng miền → đo WER/CER/entity trên ≥ 20 file + 4 file BTC (không tốn LLM).
3. Xuất trace thành ≥ 120 transcript; đếm đa kênh chính xác.
4. Đồng bộ EVALUATION_REPORT §1–8, làm lại 12 ca sai trên m1_final12; chạy `reference_eval.py` kiểm định dạng trace.
5. Cập nhật ARCHITECTURE/DATASET/slides; gộp nhánh, track file mới, thử README trên máy sạch.
6. Quay video 5–8 phút.
