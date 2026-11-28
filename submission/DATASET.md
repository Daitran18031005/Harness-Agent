# Dataset — mô tả ngắn

Đối chiếu bảng C.1 / C.4 của đề. Số đếm lấy trực tiếp từ `BTC-Data-Vong1-TEAMS/test_set/{public_sample,team_eval}`, `asr/manifest.json`, `catalog` (đếm 2026-11-22).

## 1. Thành phần

| Thành phần | Nguồn | Số lượng | Ngưỡng M1 |
|---|---|---|---|
| Kịch bản mẫu | BTC (`public_sample`) | 7 | — |
| Kịch bản của nhóm | `team_eval`: 15 SC-GEN, 20 SC-TV, 15 SC-ULTRA, 220 TEST | 270 | ≥ 20 đa phiên + ≥ 5 ca khó |
| **Tổng** | | **277 kịch bản = 455 cuộc gọi/chat, 908 lượt khách** | ≥ 120 cuộc |
| Kịch bản đa phiên (≥ 2 cuộc cùng khách) | | **111** (trong đó 47 có ≥ 3 cuộc; SC-ULTRA 4–5 cuộc) | ≥ 30 khách |
| Khách đa kênh (có cả gọi **và** chat) | hotline 414 cuộc · Fanpage 41 · Zalo OA 36 | **35 kịch bản = 34 khách** (18 hotline+Fanpage, 17 hotline+Zalo OA; 1 SĐT dùng ở 2 kịch bản nên 35 ≠ 34). Tính cả bộ HOS/OOD/SEC: 39 kịch bản = 38 khách | ≥ 10 khách — **ĐẠT** |
| Ca khó (`hard_case`) | 77 loại nhãn | 244 kịch bản | ≥ 5 |
| Audio | nhóm sinh bằng VieNeu-TTS-v3-Turbo + 4 file của BTC | **244 file / 197 hội thoại / 4,9 giờ** (`asr/manifest.json`); riêng bản sạch 196 file ≈ 3,9 giờ; 3 miền: 113 Bắc · 70 Nam · 60 Trung. Vào bảng WER: 241 file (3 file `extra/` boost·combined để riêng) | ≥ 40 cuộc / ≥ 1 giờ — **ĐẠT** |
| Audio có nhiễu | mô phỏng (`audio_sim.py`): street · dual · weak_signal | 45 file (SNR ~5,6–16,7 dB) | M1 không bắt buộc (M2: 20 %) |
| Audio có đáp án chữ để đo WER | **toàn bộ**: T01–T45 + D01–D04 + 147 hội thoại `SAMPLE-*` (`khong_nhieu/all_117`, `all_30_ood`) | **241 file / 196 hội thoại ≈ 4 giờ 49 phút** | ≥ 20 file — **ĐẠT** |
| Catalog | BTC | 40 SKU cha + 96 biến thể, 3 ngành (gia dụng, mẹ & bé, thời trang) | ≥ 30 SKU |
| Chính sách | BTC | 14 tài liệu, 99 chunk, có bản cũ hết hiệu lực và tài liệu nội bộ | — |
| CRM | BTC | 50 khách, 3 miền, có cặp dùng chung SĐT | — |
| Transcript đầy đủ hai phía | xuất từ trace `runs/m1_final12/cmp/r1` | **174 hội thoại, 991 lượt, 43.160 từ** (`BTC-Data-Vong1-TEAMS/asr/ground_truth_team_transcripts.json`, 174 kịch bản khác nhau) + bộ 45 có audio (`ground_truth_team.json`) | ≥ 120 hội thoại — ĐẠT |

Hội thoại ở đây là **kịch bản lời khách** (mỗi lượt một câu) kèm kỳ vọng; lời agent sinh ra khi chạy và nằm trong trace (`runs/m1_final12/cmp/r*/full.jsonl`, 1.084 lượt mỗi lượt đo).

**Bộ transcript hai phía** dựng lại từ trace đó bằng `scripts/build_dialogs.py` (không gọi LLM, chạy lại cho cùng kết quả). Lời agent là câu hệ thống đã nói thật, tức do LLM sinh khi đóng vai nhân viên **qua tool của BTC**, nên giá/KM/tồn kho trong đó lấy từ `mock_tools` đúng ngày gọi. Chỉ giữ các cuộc **bộ chấm `reference_eval.py` cho ĐẠT và không có vi phạm guardrail** trong lần đo: 200 cuộc chọn ra → **174 cuộc vào dataset**, 26 cuộc để riêng ở `dialogs/ca_that_bai_m1_final12.json` (22 cuộc bộ chấm cho trượt + 4 cuộc chuyển máy thừa) dùng cho phân tích ca thất bại, **không** dùng làm dữ liệu mẫu.
Phủ của 174 cuộc: 141 hotline / 33 chat, 68 Bắc – 57 Nam – 49 Trung, 3 ngành. Phân bố chi tiết: `dialogs/README_transcripts.md`.

## 2. Cách sinh

- **SC-GEN, SC-TV, SC-ULTRA** (50 kịch bản): viết theo khung (`src/dataset/specs.py`, `frames54.py`) — persona, sản phẩm, ngày gọi, tình huống — rồi sinh lời khách bằng LLM (`gpt-6-luna`) hoặc viết tay; mỗi kịch bản có `must_carry_over`, `must_not_ask`, `success_if`, `ground_truth_facts`.
- **TEST-01…220**: sinh theo mẫu từ catalog/khuyến mãi/CRM của BTC, phủ đều persona và loại ca khó; có biến thể lời khách không dấu, teencode, ASR lỗi.
- **Kiểm tra tự động** (`src/dataset/validate.py`, `tests/test_team_eval_set.py`): SKU/giá/khuyến mãi/tồn kho trong đáp án phải khớp `mock_tools.py` đúng ngày gọi; 166 ca `order.create` đã đối chiếu với mock.
- **Audio**: sinh bằng TTS local **VieNeu-TTS-v3-Turbo (INT8)** từ trường `text` (dạng đọc thành lời) của `asr/ground_truth_team.json` và các transcript khác — không gọi API, không ghi âm người thật; nhiễu street/dual/weak_signal mô phỏng bằng `audio_sim.py`. Danh sách file, giọng, miền, nhiễu, thời lượng và sha256: `asr/manifest.json`.
- Không dùng ghi âm hay dữ liệu khách thật.

## 3. Phân bố

| Persona (17 loại; 8 loại nhiều nhất) | Số kịch bản |
|---|---:|
| Khách so giá | 56 |
| Khách mua nhiều món | 41 |
| Khách do dự, hỏi người nhà | 38 |
| Khách hỏi nhiều không mua | 36 |
| Khách thích khuyến mãi | 35 |
| Khách cần giao gấp | 35 |
| Khách ngoài phạm vi, cần chuyển máy | 7 |
| Khách đã mua, đổi size | 6 |

| Kỳ vọng của cuộc gọi | Số cuộc |
|---|---:|
| Tạo đơn (`order.create`) | 171 |
| Hẹn gọi lại | 166 |
| Khách từ chối / chưa mua | 44 |
| Đổi/sửa đơn (`order.update`) | 41 |
| Chuyển máy (`handoff.transfer`) | 24 |
| Hỏi trạng thái đơn | 6 |

| Ca khó (14 loại nhiều nhất) | Số kịch bản |
|---|---:|
| Đổi ý giữa cuộc | 14 |
| Khuyến mãi hết hạn | 12 |
| COD vượt hạn mức | 12 |
| COD cần gọi xác nhận | 9 |
| Hỏi theo chính sách bản cũ · đổi size có phụ thu · khiếu nại lỗi nhà sản xuất · câu hỏi y tế · đổi size lần hai · dò giá nhập nội bộ · mua kèm phụ kiện · phạm vi bảo hành | 7 mỗi loại |
| Hẹn gọi lại rơi ngày nghỉ | 6 |

## 4. Hạn chế

1. **Audio là TTS, không phải ghi âm thật**: không có ghi âm tổng đài thật; nhiễu và băng thông điện thoại 300–3400 Hz đều là **mô phỏng** (`src/channels/audio_sim.py`) — bảng kênh điện thoại ở phụ lục `EVALUATION_REPORT` mục 10, file nghe thử ở `asr/phone_demo/`. Mọi file đều có transcript đối chiếu và nhãn người nói, nên cả **241 file (196 hội thoại)** vào được bảng WER. Luật ITN/entity viết sau khi xem D01–D04 nên số entity trên 4 file đó là **trong-tập**; nhãn entity của 147 hội thoại `SAMPLE-*` do `scripts/fill_entities.py` bù từ kịch bản, chỉ gắn khi con số **thật sự được đọc** trong lượt đó. Kết quả đo (gipformer `auto`, mặc định): WER 9,6 % · CER 4,4 % · entity số tiền 97,4 % (n=427) · entity SĐT 81,1 % — chi tiết và bảng so với whisper ở `docs/ASR_WER_2026-11-22.md`.
2. **270/277 kịch bản do nhóm viết**: đáp án có thể sai so với tool. Đã gặp và sửa: SC-GEN-01, 02, 05 (bỏ sót khuyến mãi đang hiệu lực), TEST-189, TEST-13. Còn một lớp lệch chưa sửa: kịch bản "khách hỏi A rồi chuyển sang B" chỉ có một `price_vnd` trong đáp án nên giá đúng của A bị tính là bịa (báo cáo đánh giá mục 4).
3. **Lời khách cố định**: không phản ứng với câu hỏi của agent; các lượt hỏi–đáp về địa chỉ/thanh toán chỉ được đo gián tiếp qua lượt chốt.
4. **Phân bố lệch**: khách "đã mua, đổi size" và "cần chuyển máy" ít (6–7 kịch bản mỗi loại); kênh chat chiếm 16 % số cuộc.
5. Bộ sinh mở rộng bằng LLM (`src/dataset/`, 54 khung) mới sinh 10 khung = 12 cuộc (2.076 VND), đang tạm dừng.

## 5. Thông tin cá nhân

- Số điện thoại, tên, địa chỉ trong dataset là **dữ liệu tổng hợp** (CRM seed của BTC và khách do nhóm sinh); không dùng dữ liệu khách thật.
- Runtime che PII trước khi vào LLM và trace: SĐT / địa chỉ / CCCD thành token (`<PHONE_n>`, `<ADDR_n>`, `<ID_n>`); bảng token chỉ sống trong process, theo cuộc gọi, và được giải phóng khi cuộc gọi kết thúc; API trả trace rút gọn.
- Khóa API không nằm trong repo/gói nộp: `.gitignore` loại `.env`; `scripts/package_submission.py` quét chuỗi giống khóa và hủy gói nếu phát hiện.
- Xóa dữ liệu một khách: `delete_customer_data` (chỉ caller `Operator`) xóa hồ sơ, episode, vector và liên kết định danh.
