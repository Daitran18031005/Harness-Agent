# Mục lục kiểm tra M1 — đối chiếu đề bài (2026-11-20, hạn nộp 28/11)

Ký hiệu: ✅ xong · 🟡 có nhưng chưa đủ / chưa cập nhật · ❌ chưa làm · ❓ cần tự kiểm lại.
Nguồn: đề PDF + `BTC-Data-Vong1-TEAMS/DIEU-CHINH-DE.md`, code trên nhánh `dialogs-va-do-tre` (3187cdb).

## C.1 Dữ liệu & xử lý tiếng Việt

| Hạng mục M1 | Trạng thái | Bằng chứng / còn thiếu |
|---|---|---|
| ≥ 120 hội thoại transcript | ✅ | `BTC-Data-Vong1-TEAMS/asr/ground_truth_team_transcripts.json`: **174 transcript hai phía, 991 lượt, 43.160 từ** (xuất từ trace `runs/m1_final12/cmp/r1` ngày 22/11, không tốn LLM; chỉ giữ cuộc bộ chấm cho ĐẠT và không vi phạm guardrail) + 45 transcript có audio ở `ground_truth_team.json` + 29 cuộc `dataset/asr`. 26 cuộc bị loại để riêng ở `dialogs/ca_that_bai_m1_final12.json` cho phân tích lỗi. Phân bố: `dialogs/README_transcripts.md`. |
| ≥ 40 cuộc audio / ≥ 1 giờ | ✅ | **244 file / 197 hội thoại / 4,9 giờ** sinh bằng VieNeu-TTS-v3-Turbo, bản sạch 196 file ≈ 3,9 giờ, 45 file nhiễu mô phỏng (3 miền: 113 Bắc · 70 Nam · 60 Trung). 241 file vào bảng WER (23/11). Danh sách: `BTC-Data-Vong1-TEAMS/asr/manifest.json`. |
| ≥ 30 khách đa phiên | ✅ | 211 kịch bản ≥ 2 cuộc trong `test_set/`. |
| ≥ 10 khách gọi + chat (đa kênh) | ✅ | Đếm theo trường `channel` của từng cuộc (22/11): **35 kịch bản = 34 khách** trong bộ nộp 277 (18 hotline+Fanpage, 17 hotline+Zalo OA); cả 452 kịch bản thì 39 = 38 khách. Không có kịch bản nào chỉ toàn kênh chat. Kiểm lại: `python scripts/validate_scenarios.py --no-existing --scenarios BTC-Data-Vong1-TEAMS/test_set/team_eval --scenarios BTC-Data-Vong1-TEAMS/test_set/public_sample --report` (dòng "Khách đa kênh"). Đã ghi vào `submission/DATASET.md`. |
| 1 ngành · 2 miền giọng | ✅ | 3 ngành (gia dụng, mẹ & bé, thời trang); audio 3 miền: 113 Bắc · 70 Nam · 60 Trung. |
| Catalog ≥ 30 SKU + chính sách | ✅ | BTC `catalog/products.json` 40 SKU + `policy/` 14 tài liệu. |
| Persona ≥ 3 (do dự hỏi người nhà · so giá · đã mua gọi đổi/khiếu nại) | ✅ | `khach_do_du_hoi_nguoi_nha` 38, `khach_so_gia` 57, `khach_gay_gat_khieu_nai` 25 … |
| ASR local (gipformer/Whisper) | ✅ | `model_ASR/` gipformer + VAD, `eval_asr.py`, whisper dự phòng. |
| WER/CER trên ≥ 20 file + BTC audio | ✅ | **241 file / 196 hội thoại ≈ 4 giờ 49 phút** (gồm D01–D04 dựng theo ground truth BTC), 4 backend: gipformer `auto` WER 9,6 % · CER 4,4 % · entity số tiền 97,4 % (n=427) · entity SĐT 81,1 %, RTF 0,025 CPU. Báo cáo: `docs/ASR_WER_2026-11-22.md`, số thô `runs/asr_full241_2026-11-22/`. Còn thiếu: 12 hội thoại audio BTC phát ngày chấm (`DIEU-CHINH-DE.md` mục 8). |
| Entity accuracy số tiền + SĐT | ✅ | 97,4 % (n=427) và 81,1 % (n=37) trên 241 file; nhãn của 147 hội thoại SAMPLE bù bằng `scripts/fill_entities.py` (chỉ gắn khi số được đọc thật, có test). Điểm yếu: SĐT giọng Trung 16,7 % (n=6). |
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
| Đủ 5 chỉ số | ✅ | RQR/CCR/TSR/HR + WER/CER/Entity; mục 10 của `EVALUATION_REPORT.md` đã mang số bộ 241 file (23/11). |
| Baseline không-bộ-nhớ cùng bộ test | ✅ | `runs/m1_final8_baseline/` 3 lượt. Lưu ý: baseline trên commit a31204e, không phải 84cb3f7 (đã ghi giới hạn). |
| Ngưỡng: RQR giảm ≥ 40 % | ✅ | ~76 %. |
| Ngưỡng: TSR ≥ 70 % | ✅ | 87,7 %. |
| Ngưỡng: HR giá ≤ 5 % | ❌ | 13,9 % theo script (giải thích "giá đúng của SP khác đáp án" ở §4; thư hỏi BTC `docs/BAO_CAO_HR_GUI_BTC.md` — đã gửi/có trả lời chưa?). |
| Trace theo `schemas/trace_log.schema.json` + chấm bằng `reference_eval.py` | ✅ | Chạy lại 23/11 trên `runs/m1_final12/cmp/r1/full.jsonl` + `scen_all`: chạy sạch, ra đúng số nộp (TSR 87,4 · RQR 0,4 · CCR 69,1 · TTFT p95 2.742 ms) → định dạng hợp lệ cho bộ test ẩn. |
| Phân tích ≥ 10 ca sai | ✅ | §5 là 27 ca trượt ổn định của `m1_final12`; §11 (23/11) phân loại xong ba nhóm HOS/OOD/SEC bằng `scripts/classify_hard_groups.py`. |
| Mục 1–8 báo cáo | ✅ | Đồng bộ 23/11: §1 bảng A.6 + TSR theo nhóm, §3 độ trễ, §4 HR, §5 ca sai, §6 chi phí, §7 tác động, §8 giới hạn đều là số `m1_final12`; §10 ASR (241 file + phụ lục kênh điện thoại), §11 bộ 452. Số `m1_final2` chỉ còn ở §2 (lịch sử). |

## C.5 Cải tiến

| Hạng mục M1 | Trạng thái | Bằng chứng / còn thiếu |
|---|---|---|
| ≥ 2 nguồn feedback | ✅ | Kết quả cuộc gọi + điểm chấm tự động (+ khách nhắc lại). |
| ≥ 1 cơ chế (Knowledge Gap Loop) có code | ✅ | `scripts/knowledge_gap.py`. |
| Người duyệt trước khi áp dụng | 🟡 | 9 mục trong `data/knowledge_gaps.json` đều `pending` — **bạn cần duyệt**. |
| Vòng 0 → vòng 1 trên cùng bộ test, có số chênh lệch | 🟡 | Đã đo 23/11 trên **tập con 14 kịch bản thật** chứa các lượt thiếu sót: TSR 64,3 % → **92,9 %**, 4 cuộc sửa được, 0 cuộc hỏng thêm, chi 8.234 VND (báo cáo §2(d)). Còn: chạy vòng 0 trên **cả bộ 277** (một lượt tắt `kb_supplement`, ≈ 60.000 VND) để đúng chữ "cùng bộ test". |

## C.6 Sản phẩm & demo

| Hạng mục M1 | Trạng thái | Bằng chứng / còn thiếu |
|---|---|---|
| Web: khung hội thoại + Call Brief + timeline bộ nhớ | ✅ | `ui/index.html`, `ui/openui/`, `api/`. |
| Demo 2 cuộc (hẹn hỏi người nhà → gọi lại, chốt) | 🟡 | Kịch bản `submission/DEMO_SCRIPT.md`, `scripts/run_demo.py`; cần chạy thử lại trên commit hiện tại. |
| Chạy script đánh giá trực tiếp trong demo | 🟡 | Lệnh chấm lại không tốn LLM đã chốt trong DEMO_SCRIPT: `reference_eval.py --scenarios runs/m1_final12/scen_all --trace runs/m1_final12/cmp/r1/full.jsonl` (chỉ đọc). `m1_final_report.py` chỉ dùng cho thư mục chạy chia luồng, nay thoát mã 2 nếu không có shard. |

## F. Hồ sơ nộp

| Hạng mục | Trạng thái | Còn thiếu |
|---|---|---|
| Repo + README + script khởi tạo dữ liệu | 🟡 | Có README/`seed_demo_db.py`; nhánh `ci-tests` đi trước `main` **136 commit** (main không đi trước), 14 commit chưa push; 115 file `SAMPLE-H*` đã track. Thử cài sạch theo README. |
| Dataset + mô tả | ✅ | `submission/DATASET.md` cập nhật 22/11: audio, transcript hai phía, bảng hạn chế. |
| Tài liệu kiến trúc | 🟡 | `submission/ARCHITECTURE.md` (11/11) — cập nhật các thay đổi TTFT 13–20/11. |
| Báo cáo đánh giá | 🟡 | Đồng bộ 23/11: mục 1–8 nay là số `m1_final12`, mục 5 dựng lại từ 27 ca trượt ổn định, thêm mục 10 (WER) và 11 (bảng 452). Còn: KG vòng 1. (Phân loại ba nhóm HOS/OOD/SEC: xong 23/11, §11.) |
| Video demo 5–8 phút | ❌ | Chưa có file video. |
| Slide ≤ 15 | 🟡 | `submission/slides.html` 15 slide nhưng số liệu từ 11/11 — cập nhật. |
| Website đủ tính năng bắt buộc | ✅ | Như C.6. |

## Thứ tự đề xuất (8 ngày còn lại)

1. Duyệt 9 mục Knowledge Gap → đo vòng 1 (tốn LLM, xin trần).
2. ~~Sinh audio TTS, đo WER/CER/entity~~ — **xong 23/11**: 241 file / 196 hội thoại, gipformer `auto` WER 9,6 %. Còn: 12 hội thoại audio BTC phát ngày chấm.
3. ~~Xuất trace thành ≥ 120 transcript; đếm đa kênh~~ — **xong 22–23/11**: 174 transcript hai phía, 35 kịch bản / 34 khách đa kênh.
4. ~~Đồng bộ EVALUATION_REPORT §1–8, làm lại ca sai trên m1_final12; chạy `reference_eval.py` kiểm định dạng trace~~ — **xong 23/11** (thêm phân loại HOS/OOD/SEC ở §11).
5. Cập nhật ARCHITECTURE/DATASET/slides; gộp nhánh, track file mới, thử README trên máy sạch.
6. Quay video 5–8 phút.
