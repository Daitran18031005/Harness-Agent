# Dataset

**Bộ dữ liệu nộp chia 3 phần (kịch bản đánh giá · transcripts · audio): [dataset/](dataset/README.md).** Bản gốc mã dùng nằm ở: kịch bản `BTC-Data-Vong1-TEAMS/test_set/{public_sample,team_eval}/`, audio + đáp án ASR `BTC-Data-Vong1-TEAMS/asr/` (`manifest.json`), transcript hai phía `BTC-Data-Vong1-TEAMS/asr/ground_truth_team_transcripts.json`.

## 1. Thành phần

| Thành phần | Số lượng | Ngưỡng M1 |
|---|---|---|
| Kịch bản chấm | **277** = 7 mẫu BTC + 270 của nhóm (15 SC-GEN, 20 SC-TV, 15 SC-ULTRA, 220 TEST) → 455 cuộc, 908 lượt khách | ≥ 120 cuộc — đạt |
| Đa phiên (≥ 2 cuộc cùng khách) | 111 kịch bản (47 có ≥ 3 cuộc; SC-ULTRA 4–5 cuộc) | ≥ 30 khách — đạt |
| Đa kênh (có cả gọi và chat) | 34 khách (hotline 414 cuộc · Fanpage 41 · Zalo OA 36) | ≥ 10 khách — đạt |
| Ca khó | 244 kịch bản, 77 loại nhãn | ≥ 5 — đạt |
| Transcript hai phía | 174 hội thoại, 991 lượt, 43.160 từ | ≥ 120 — đạt |
| Audio | 244 file / 197 hội thoại / 4,9 giờ; 3 miền (113 Bắc · 70 Nam · 60 Trung); 45 file có nhiễu mô phỏng | ≥ 40 cuộc / ≥ 1 giờ — đạt |
| Audio có đáp án chữ (đo WER) | 241 file / 196 hội thoại | ≥ 20 — đạt |
| Dữ liệu BTC dùng lại | catalog 40 SKU + 96 biến thể (3 ngành), 14 tài liệu chính sách (99 chunk, có bản hết hiệu lực), CRM 50 khách | — |

## 2. Cách sinh

1. **Kịch bản.** SC-GEN/SC-TV/SC-ULTRA (50) viết theo khung (persona, sản phẩm, ngày gọi, tình huống — `src/dataset/specs.py`, `frames54.py`), lời khách sinh bằng LLM hoặc viết tay. TEST-01…220 sinh theo mẫu từ catalog/khuyến mãi/CRM của BTC, phủ đều persona và loại ca khó, có biến thể không dấu, teencode, lỗi ASR. Mỗi kịch bản có `must_carry_over`, `must_not_ask`, `success_if`, `ground_truth_facts` theo schema BTC.
2. **Kiểm tra tự động** (`src/dataset/validate.py`, `tests/test_team_eval_set.py`): SKU, giá, khuyến mãi, tồn kho trong đáp án phải khớp `mock_tools.py` đúng ngày gọi.
3. **Transcript hai phía** (`scripts/build_dialogs.py`, không gọi LLM): ghép lời khách với lời agent thật trong trace. Chỉ giữ cuộc bộ chấm cho đạt và không vi phạm guardrail (174/200); các cuộc lỗi không dùng làm mẫu (phân tích ở EVALUATION_REPORT § 4).
4. **Audio.** TTS chạy local VieNeu-TTS-v3-Turbo (INT8) từ dạng đọc thành lời của transcript (số đọc bằng chữ). Nhiễu đường phố / hai người nói / sóng yếu và băng thông điện thoại 300–3400 Hz mô phỏng bằng `src/channels/audio_sim.py`. Giọng, miền, nhiễu, thời lượng, sha256 ghi trong `asr/manifest.json`. **File audio (≈ 1,3 GB) tải từ link Google Drive ghi trong tài liệu Word nộp kèm.**

## 3. Phân bố

| Persona (8/17 loại nhiều nhất) | Kịch bản | | Kết quả mong đợi | Cuộc |
|---|---:|---|---|---:|
| So giá | 56 | | Tạo đơn | 171 |
| Mua nhiều món | 41 | | Hẹn gọi lại | 166 |
| Do dự, hỏi người nhà | 38 | | Từ chối / chưa mua | 44 |
| Hỏi nhiều không mua | 36 | | Đổi/sửa đơn | 41 |
| Thích khuyến mãi | 35 | | Chuyển máy | 24 |
| Cần giao gấp | 35 | | Hỏi trạng thái đơn | 6 |
| Cần chuyển máy | 7 | | | |
| Đã mua, đổi size | 6 | | | |

Ca khó nhiều nhất: đổi ý giữa cuộc 14 · khuyến mãi hết hạn 12 · COD vượt hạn mức 12 · COD cần gọi xác nhận 9 · chính sách bản cũ, phụ thu đổi size, lỗi nhà sản xuất, câu hỏi y tế, dò giá nhập, mua kèm phụ kiện, phạm vi bảo hành: 7 mỗi loại.

## 4. Hạn chế

1. **Audio toàn bộ là TTS**, không có ghi âm tổng đài thật; nhiễu và kênh điện thoại là mô phỏng.
2. **270/277 kịch bản do nhóm viết**, đáp án có thể sai. Đã gặp và sửa: SC-GEN-01/02/05 (bỏ sót khuyến mãi), TEST-13, TEST-189. Còn lệch: kịch bản "hỏi A rồi chuyển sang B" chỉ có một `price_vnd`, nên giá đúng của A bị bộ chấm tính là sai.
3. **Lời khách cố định**, không phản ứng theo câu hỏi của agent; phần hỏi địa chỉ/thanh toán chỉ đo gián tiếp qua lượt chốt.
4. **Phân bố lệch**: "đổi size" và "cần chuyển máy" chỉ 6–7 kịch bản; chat chiếm 16 % số cuộc.
5. Một seed (42), một model agent (`gpt-4o-mini`).

## 5. Thông tin cá nhân

- Tên, SĐT, địa chỉ đều là **dữ liệu tổng hợp** (CRM của BTC và khách do nhóm sinh); không dùng dữ liệu hay giọng người thật.
- Khi chạy, SĐT / địa chỉ / CCCD được che thành token (`CURRENT_CUSTOMER`, `<PHONE_n>`, `<ADDR_n>`, `<ID_n>`) trước khi vào LLM, bộ nhớ và trace; bảng token chỉ sống trong tiến trình, theo cuộc gọi. Chỉ mở token cho đúng cặp (tool, trường) được phép, ví dụ `order.create.address`.
- Xóa một khách: `memory.delete_customer` (chỉ caller `Operator`) xóa mọi phiên bản hồ sơ, episode, liên kết định danh, kèm `secure_delete` của SQLite.
- Khóa API không nằm trong repo hay gói nộp (`.gitignore`, `package_submission.py` quét và hủy gói nếu thấy).
