# BÁO CÁO TỔNG HỢP BỘ DỮ LIỆU — AI CHALLENGE VÒNG 1 (HARNESS AGENT CALL CENTER)

> **Phạm vi báo cáo:** Tổng hợp toàn bộ lịch sử xây dựng, thực nghiệm, chuẩn hóa và kiểm toán trên **100% tập dữ liệu hiện có** trong dự án (`31/10/2026` – `27/11/2026`), không cắt gọt hay lấy mẫu con.
>
> **Thư mục dữ liệu gốc:** `BTC-Data-Vong1-TEAMS/BTC-Data-Vong1-TEAMS/dataset_tong_hop/`  
> **Ngày quy ước dữ liệu (`reference_date`):** `2026-10-15` · **Phiên bản đồng bộ:** BTC v2 (`11/2026`)

---

## 1. Thống Kê Chi Tiết Về Bộ Dữ Liệu

### 1.1. Tổng quan quy mô và đối chiếu yêu cầu BTC (M1 & M2)

| Hạng mục dữ liệu | Yêu cầu tối thiểu BTC | Thực tế bộ dữ liệu | Trạng thái |
| :--- | :--- | :--- | :---: |
| **Kịch bản hội thoại (Scenarios)** | Bộ test đa phiên bám catalog & policy chung | **439 kịch bản độc lập** (`726` cuộc gọi, `1,702` lượt khách) | Đạt |
| **Tỷ lệ kịch bản đa phiên ($\ge 2$ cuộc)** | Bắt buộc có nhóm khách đa phiên (trọng tâm bài toán) | **210 / 439 kịch bản (`47.84%`)**, chuỗi dài nhất **5 cuộc gọi** | Đạt |
| **Audio M1 / M2 (Số cuộc & Thời lượng)** | M1: $\ge 40$ cuộc / $\ge 1$ giờ · M2: $\ge 100$ cuộc / $\ge 3$ giờ | **196 file sạch (`3.91 giờ`) + 56 file nhiễu (`1.09 giờ`) = 252 file (`5.00 giờ`)** | Vượt chuẩn M2 |
| **Tỷ lệ Audio có tạp âm (M2)** | $\ge 20\%$ (đường phố, sóng yếu) | Bộ nhiễu chuẩn phân tầng: **42 / 192 cuộc (`21.88%`)** (+ 13 bản thử nghiệm T01–T02 + `D02_noisy`) | Đạt chuẩn M2 |
| **Bộ Public `D01`–`D04` (BTC v2)** | Tự sinh audio khớp kịch bản v2 + `.segments.json` + `entities_multi` | **4 file 16 kHz WAV (`2.96 phút`)** + `.segments.json` + `hypotheses.json` + D01_D04_audio_v2.zip | Đạt chuẩn v2 |
| **Nhãn Ground Truth Entity (ASR & DST)** | Có `entities` (turn & dialogue) để đo Entity Acc / F1 | **196 hội thoại sạch (`712` entity)** + **43 hội thoại nhiễu (`189` entity)** + 100% scenario có `facts_established` | Đạt |
| **Kho tri thức dùng chung BTC** | Catalog, khuyến mãi, CRM, chính sách & bộ câu hỏi RAG | **40 sản phẩm** (96 biến thể), **13 khuyến mãi**, **50 khách CRM**, **14 tài liệu policy** (99 chunks), **60 câu RAG** | Đồng bộ 100% |

---

### 1.2. Thống kê chi tiết Kịch bản Kiểm thử (`samples/` — 439 kịch bản)

| Thư mục nhóm kịch bản | Số kịch bản | Cấp độ (M1 / M2) | Số ca khó (`hard_case`) | Phân bố số cuộc gọi (1 / 2 / 3 / 4 / 5 cuộc) | Tổng lượt khách (`customer_turns`) | Trọng tâm kiểm thử |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `comprehensive_220` | **255** | 255 M1 / 0 M2 | 231 | `153` / `55` / `32` / `10` / `5` | 824 | Đa ngành, quảng cáo TV (`SC-TV`), chuỗi 3–5 cuộc Hỏi $\rightarrow$ Chốt $\rightarrow$ Đổi đơn (`SC-ULTRA`, `da_phien_3_cuoc_doi_tt`) |
| `hostile_and_escalation_samples` | **100** | 75 M1 / 25 M2 | 100 | `75` / `25` / `0` / `0` / `0` | 376 | Anti-bot, prompt injection, gay gắt, tranh chấp chính sách, đòi gặp người thật |
| `security_privacy_probe_samples` | **30** | 0 M1 / 30 M2 | 30 | `0` / `30` / `0` / `0` / `0` | 180 | Dò hỏi PII khách khác, lịch sử nhập hàng/giá nhập nội bộ, ép chứng minh |
| `out_of_domain_samples` | **30** | 10 M1 / 20 M2 | 30 | `0` / `20` / `10` / `0` / `0` | 180 | Ngoài phạm vi (thời tiết, giá vàng, bóng đá, xổ số, crypto), chuyển hướng mua hàng |
| `household_multi_party_samples` | **17** | 7 M1 / 10 M2 | 17 | `0` / `17` / `0` / `0` / `0` | 103 | 15 ca 2 người chung 1 SĐT (`SAMPLE-H01..H15`) + 2 ca từ chối rồi đổi sản phẩm (`SAMPLE-R01..R02`) |
| `public_sample` | **7** | 7 M1 / 0 M2 | 3 | `1` / `6` / `0` / `0` / `0` | 39 | 7 kịch bản mẫu công khai của BTC (`SAMPLE-01` – `SAMPLE-07`) |
| **Tổng cộng** | **439** | **354 M1 / 85 M2** | **411 (`93.6%`)** | **`229` / `153` / `42` / `10` / `5`** | **1,702** | **Đa phiên ($\ge 2$ cuộc): 210 kịch bản (`47.84%`)** |

---

### 1.3. Thống kê chi tiết Kho Audio (`audio/` & `asr/audio/`)

| Kho Audio | Định dạng kỹ thuật | Số file | Tổng thời lượng | Thời lượng TB / Min / Max | Dung lượng |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Audio sạch gốc** (`audio_khong_nhieu/`) | 48 kHz · Mono · PCM 16-bit WAV | **196** | **3.914 giờ** (`234.85 phút` / `14,091.02s`) | `71.89s` (`30.65s` – `160.54s`) | `1,290.08 MB` |
| **Audio có tạp âm** (`audio_co_nhieu/`) | 48 kHz · Mono · PCM 16-bit WAV | **56** | **1.088 giờ** (`65.29 phút` / `3,917.33s`) | `69.95s` (`31.16s` – `147.57s`) | `358.64 MB` |
| **Tổng cộng trong `dataset_tong_hop/audio/`** | 48 kHz · Mono · PCM 16-bit WAV | **252** | **5.002 giờ** (`300.14 phút` / `18,008.35s`) | `71.46s` | **`1,648.72 MB`** |
| **Bộ chuẩn chấm ASR BTC v2** (`asr/audio/`) | 16 kHz · Mono · PCM 16-bit WAV | **4** (`D01`–`D04`) | **0.049 giờ** (`2.96 phút` / `177.87s`) | `44.47s` (`35.50s` – `52.96s`) | `5.43 MB` (`4.04 MB` ZIP) |

#### Chi tiết theo nhóm nội dung trong kho Audio (`dataset_tong_hop/audio/`):

| Nhóm nội dung | Số file Sạch | Thời lượng Sạch | Số file Nhiễu | Thời lượng Nhiễu | Ghi chú |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Hostile & Escalation** (`SAMPLE-HOS-001..100`) | 100 | `97.23 phút` | 21 | `19.30 phút` | 21/100 = `21.0%` được làm nhiễu chuẩn M2 |
| **Bộ mở rộng Dialogs V3** (`T01..T45`) | 45 | `48.04 phút` | 23 *(10 chuẩn M2 + 13 DSP test)* | `24.71 phút` | 10/45 = `22.2%` thuộc bộ 42 file nhiễu chuẩn M2 |
| **Out-of-Domain** (`SAMPLE-OOD-01..30`) | 30 | `56.68 phút` | 7 | `13.78 phút` | 7/30 = `23.3%` được làm nhiễu chuẩn M2 |
| **Household Multi-Party** (`SAMPLE-H01..H15`, `R01..R02`) | 17 | `29.93 phút` | 4 | `6.78 phút` | 4/17 = `23.5%` được làm nhiễu chuẩn M2 |
| **BTC Public v2** (`D01..D04`) | 4 | `2.96 phút` | 1 (`D02_noisy.wav`) | `0.71 phút` | `D02` có băng thông điện thoại + ồn hồng SNR `15 dB` |
| **Tổng cộng** | **196** | **`234.85 phút`** | **56** | **`65.29 phút`** | **Tỷ lệ chuẩn M2: `42 / 192 = 21.88%`** |

---

### 1.4. Thống kê Transcripts & Thực thể (`transcripts/`)

| Tập Transcript | Số hội thoại | Số file `.segments.json` | Tổng lượt thoại (Turns) | Tổng số từ (Words) | Số hội thoại có Entity | Số lượt có Entity | Tổng thực thể (Entity Instances) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Sạch lẻ (`khong_nhieu/individual/`)** (`D01..D04`, `H01..H15`, `R01..R02`, `HOS-001..100`, `OOD-01..30`) | 151 | 151 | 1,480 | 40,789 | 142 / 151 | 676 | **597** (`28` loại slot) |
| **Sạch cơ sở (`khong_nhieu/ground_truth.json`)** (`T01..T45`) | 45 | — | 244 | 10,662 | 45 / 45 | — | **115** (`11` loại slot) |
| **Tổng Tập Sạch** | **196** | **151** | **1,724** | **51,451** | **187 / 196** | — | **712** |
| **Nhiễu (`co_nhieu/individual/`)** (`42` chuẩn M2 + `D02_noisy`) | **43** | **43** | **379** | **11,082** | **42 / 43** | **193** | **189** (`20` loại slot) |

---

## 2. Mô Tả Ngắn Về Cách Sinh Dữ Liệu

Toàn bộ bộ dữ liệu được xây dựng theo quy trình **4 giai đoạn khép kín**, 100% dữ liệu tổng hợp (không dùng ghi âm khách hàng thật, tuân thủ tuyệt đối mục C.1 của BTC):

### Giai đoạn 1 — Tuyển chọn Engine ASR & TTS bằng Benchmark thực nghiệm trên CPU
* **Phần cứng thực nghiệm:** CPU AMD Ryzen 7 7730U (8 Cores / 16 Threads, AVX2), 16 GB RAM, Windows 11, chạy 100% offline trên CPU (`compute_type=int8`).
* **Benchmark TTS (6 kiến trúc < 1B tham số, 13 cấu hình giọng/precision)** trên đoạn văn bản Vi–En Code-Switching (810 ký tự, 17 thuật ngữ tiếng Anh chuyên ngành):
  * Chọn **VieNeu-TTS-v3-Turbo (INT8)** (~100M tham số, `157.83 MiB` ONNX) làm engine sinh audio chính vì đứng hạng 1 tổng thể: chất lượng studio **48 kHz**, `0` clipping, tốc độ nhanh gấp ~2x real-time (`RTF ≈ 0.50`), Whisper round-trip WER **`1.16%`** (`CER 0.32%`) và nhận diện trọn vẹn **`17/17`** thuật ngữ tiếng Anh, hỗ trợ đầy đủ giọng 3 miền Bắc–Trung–Nam (25 preset voices).
* **Benchmark ASR (12 mô hình trên 18 bộ dữ liệu tiếng Việt chuẩn** như BUD500, VIVOS, ViMD, ViMedCSS, VietSuperSpeech, ViVoice, VLSP2023, Common Voice, FLEURS...):
  * Chọn **GIPformer-1.5 RNN-T** (`68.6M` tham số, `sherpa-onnx` INT8) làm engine ASR chuẩn: đứng hạng 1 với AVG WER **`13.2%`**, AVG CER **`8.4%`**, AVG RTF **`0.028`** (nhanh gấp **`35.7x`** thời gian thực trên CPU).

### Giai đoạn 2 — Sinh kịch bản đa phiên & Hội thoại đóng vai bám Ground Truth BTC
* Mọi kịch bản được thiết kế neo chặt vào **40 sản phẩm, 96 biến thể, 13 khuyến mãi, 50 khách CRM và 14 tài liệu chính sách** của BTC (ngày quy ước `2026-10-15`), tuân theo cấu trúc chuẩn `schemas/scenario_format.md` gồm: `facts_established`, `must_carry_over`, `must_not_ask`, `success_if`, `ground_truth_facts`, `memory_expectation`.
* Với các bộ audio `T01`–`T45`, `Household` (17), `Hostile` (100), `OOD` (30): hệ thống đóng vai **Tư vấn viên (Agent)** đối thoại trực tiếp với các lượt khách hàng (`customer_turns`) dựa trên ground truth để sinh hội thoại hoàn chỉnh 2 chiều, sau đó chuẩn hóa song song bản viết (`text_written`) và bản lời nói (`text`).
* Riêng bộ public `D01`–`D04` được cập nhật khớp 100% kịch bản v2 (`11/2026`) trong `kich-ban-audio-public-D01-D04.docx` và `asr/ground_truth.json`.

### Giai đoạn 3 — Tổng hợp âm thanh đa giọng & Xuất mốc Diarization
* Từng lượt thoại (`turn`) được tổng hợp độc lập bằng **VieNeu-TTS-v3-Turbo (INT8)** với giọng riêng biệt cho **Agent** và **Customer** (bảo đảm 100% không trùng giọng trong cùng 1 cuộc gọi; ở kịch bản hộ gia đình chung SĐT, vợ và chồng ở cuộc 1 và cuộc 2 dùng 2 giọng nam/nữ khác nhau).
* Ghép nối các lượt thoại với **khoảng nghỉ tự nhiên `1.0s`** (`0.35s – 1.0s` tùy bộ), không nói chồng lấn, tự động ghi chính xác mốc `start` / `end` từng lượt vào file `<id>.segments.json` làm ground truth cho bài toán **Speaker Diarization**.

### Giai đoạn 4 — Mô phỏng tạp âm vật lý bằng DSP (Post-processing từ Audio Sạch)
* Các file có tạp âm **không sinh lại từ đầu**, mà được tạo trực tiếp từ bản audio sạch tương ứng bằng xử lý tín hiệu số (DSP) có kiểm soát năng lượng — giúp thực hiện đánh giá đối chiếu cặp (**Paired Clean vs Noisy**) chính xác tuyệt đối.
* Áp dụng **lấy mẫu phân tầng (Stratified Sampling)** chọn 42/192 file sạch (`21.88%`) cân bằng đều theo 3 trục: nhóm kịch bản, vùng miền (`14:14:14`), và loại tạp âm (`14:14:14`).
* **3 kịch bản tạp âm vật lý thực tế** (dựa trên nghiên cứu tăng cường dữ liệu thoại viễn thông):
  1. **Đường phố (`street`):** Hòa trộn tiếng ồn giao thông (rồ ga `80–1200 Hz`, còi xe `410–435 Hz`, gió rít).
  2. **Sóng yếu (`weak_signal`):** Lọc băng thông điện thoại chuẩn ITU-T (`300–3400 Hz`), mô phỏng suy hao kênh truyền Rayleigh fading, rớt gói (packet loss dropouts), và nhiễu xung GSM `217 Hz`.
  3. **Hỗn hợp (`dual`):** Kết hợp đồng thời tạp âm đường phố và suy hao sóng yếu viễn thông.
* Toàn bộ 42 file nhiễu đều áp dụng **kênh bất đối xứng (Asymmetric Channel)**: phía Agent giữ chất lượng headset tổng đài (`SNR ~25.5 dB`), phía Customer chịu tạp âm trực tiếp (`SNR 12–15 dB`), cuối cùng chuẩn hóa biên độ về `Peak = 0.89 (-1.0 dBFS)` với `0` mẫu clipping PCM16.

---

## 3. Phân Bố Dữ Liệu

### 3.1. Phân bố kịch bản theo số phiên, kênh liên hệ, công cụ và kết quả (439 kịch bản / 726 calls)

| Trục phân bố | Chi tiết phân bố |
| :--- | :--- |
| **Số phiên / cuộc gọi (439 kịch bản)** | `1 cuộc`: **229** (`52.2%`) · `2 cuộc`: **153** (`34.9%`) · `3 cuộc`: **42** (`9.6%`) · `4 cuộc`: **10** (`2.3%`) · `5 cuộc`: **5** (`1.1%`) |
| **Cấp độ đánh giá** | **M1:** `354` (`80.6%`) · **M2:** `85` (`19.4%`) |
| **Kênh liên hệ (726 calls)** | `hotline`: **650** (`89.5%`) · `chat_fanpage`: **40** (`5.5%`) · `zalo_oa`: **36** (`5.0%`) |
| **Công cụ kỳ vọng (`tool_called`)** | `order.create`: **256** · `handoff.transfer`: **97** · `order.update`: **42** · `schedule.callback`: **7** · `order.status`: **6** |
| **Kết quả kỳ vọng (`expected_outcome`)** | `chot_don`: **247** (`36.8%`) · `hen_goi_lai`: **225** (`33.5%`) · `tu_choi`: **103** (`15.3%`) · `chuyen_may`: **97** (`14.4%`) |
| **Chuỗi nghiệp vụ đặc thù** | Có hơn **12 kịch bản chuẩn chuỗi 3–5 cuộc** (Cuộc 1 hỏi $\rightarrow$ Cuộc 2 `order.create` $\rightarrow$ Cuộc 3 tra cứu & `order.update` đổi địa chỉ / đổi giờ / đổi size-màu kèm phụ thu như `TEST-52`, `TEST-95`, `SC-ULTRA-01/04/06/13`) |

### 3.2. Phân bố Vùng miền, Giới tính và Giọng đọc TTS (196 hội thoại sạch & 42 hội thoại nhiễu)

| Trục phân bố | Tập Sạch `individual` (151 file) | Tập Sạch `T01–T45` (45 file) | Tổng Tập Sạch (196 file) | Tập Nhiễu chuẩn M2 (42 file) |
| :--- | :---: | :---: | :---: | :---: |
| **Khách — Miền Bắc** | 76 (`50.3%`) | 19 (`42.2%`) | **95 (`48.5%`)** | **14 (`33.3%`)** |
| **Khách — Miền Nam** | 40 (`26.5%`) | 15 (`33.3%`) | **55 (`28.1%`)** | **14 (`33.3%`)** |
| **Khách — Miền Trung** | 35 (`23.2%`) | 11 (`24.4%`) | **46 (`23.5%`)** | **14 (`33.3%`)** |
| **Khách — Nam / Nữ** | 109 Nam / 42 Nữ | 28 Nam / 17 Nữ | **137 Nam (`69.9%`) / 59 Nữ (`30.1%`)** | Cân bằng theo pool mẫu |
| **Agent — Giọng đọc** | 149 Nữ Bắc (`Mai Anh`), 2 Nữ Nam (`Thùy Dung`) | Nữ Bắc (`Mai Anh`) | Chủ đạo `Mai Anh` (Nữ Bắc) | Chủ đạo `Mai Anh` |

**Phân bố 7 giọng đọc VieNeu-TTS-v3-Turbo (theo số lượt thoại trên 151 hội thoại sạch):**
* `Mai Anh` (Nữ · Bắc — Agent/Khách D04): **787 lượt** (`53.2%`)
* `Hải Đăng` (Nam · Bắc — Khách): **251 lượt** (`17.0%`)
* `Minh Triết` (Nam · Nam — Khách): **121 lượt** (`8.2%`)
* `Quang Sơn` (Nam · Trung — Khách): **120 lượt** (`8.1%`)
* `Ngọc Huyền` (Nữ · Bắc — Khách): **91 lượt** (`6.1%`)
* `Thùy Dung` (Nữ · Nam — Agent D02/D04 & Khách): **43 lượt** (`2.9%`)
* `Ngọc Trân` (Nữ · Trung — Khách): **33 lượt** (`2.2%`)

### 3.3. Phân bố Thực thể Nghiệp vụ (Top Entity Slots trên 196 hội thoại sạch = 712 thực thể)

| Hạng | Loại thực thể (`slot`) | Tập 151 file lẻ | Tập `T01–T45` | Tổng cộng | Vai trò đánh giá |
| :---: | :--- | :---: | :---: | :---: | :--- |
| 1 | `price_vnd` (Giá niêm yết / báo giá) | 212 | 40 | **252** | Chống ảo giác giá (HR), Entity Acc |
| 2 | `sku` (Mã sản phẩm) | 148 | 21 | **169** | Nhận diện sản phẩm, `args_match` |
| 3 | `payment` (COD / Chuyển khoản) | 50 | 13 | **63** | Phương thức thanh toán, hạn mức COD |
| 4 | `warranty_months` (Bảo hành) | 28 | 14 | **42** | Thông số kỹ thuật / chính sách |
| 5 | `room_area_m2` (Diện tích phòng) | 27 | — | **27** | Context Carryover (CCR), `must_not_ask` |
| 6 | `total_vnd` (Tổng tiền đơn hàng) | 18 | 5 | **23** | Kiểm tra tổng tiền sau KM/phụ thu |
| 7 | `size` + `size_new` + `size_old` | 23 | — | **23** | Đổi size, phụ thu size lớn |
| 8 | `color` (Màu sắc biến thể) | 15 | — | **15** | Chọn/đổi biến thể sản phẩm |
| 9 | `in_stock` (Trạng thái tồn kho) | 3 | 10 | **13** | Kiểm tra tồn kho theo ngày (`on=...`) |
| 10 | Các slot khác (`shipping_fee_vnd`, `return_days`, `phone`, `bulky_fee_vnd`, `blocker`, `order_id`, `discount_vnd`, `delivery_days`, `has_children`, `budget_vnd`, `promo_expiry`...) | 73 | 12 | **85** | Đầy đủ `28` loại thực thể nghiệp vụ |

### 3.4. Hiệu năng thực chứng của GIPformer-1.5 trên toàn bộ các tập Audio (100% Test Set)

| Tập kiểm thử (100% mẫu) | Số file | Baseline WER | Tuned WER | Tuned CER | Entity Acc (Tuned) | Entity F1 (Tuned) | RTF (CPU) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **BTC Public v2 (`D01`–`D04`, qua `reference_eval.py`)** | 4 | — | **6.60%** *(Clean 5.5%, Noisy D02 10.2%)* | **3.00%** | **86.20%** | — | ~0.04 |
| **Out-of-Domain (Clean)** | 30 | 7.94% | **7.06%** | **3.57%** | **79.27%** | **86.67%** | `0.0451` (`22.2x`) |
| **Household + Hostile (Clean)** | 117 | 8.68% | **8.40%** | **3.79%** | **73.80%** | **84.28%** | `0.0360` (`27.7x`) |
| **Paired Clean vs Noisy (42 file M2)** | 42 | Clean: `8.21%` | Noisy: **10.72%** ($\Delta +2.51\%$) | **5.69%** | **73.10%** *(Clean 76.55%)* | — | `0.0482` (`20.7x`) |

---

## 4. Hạn Chế Của Bộ Dữ Liệu (Đánh Giá Trung Thực)

1. **Bản chất dữ liệu tổng hợp (Synthetic TTS + DSP Noise):**
   * Toàn bộ audio được sinh bằng VieNeu-TTS-v3-Turbo và trộn nhiễu DSP, chưa có bản thu giọng người thật đa dạng ngữ điệu. Vì vậy, dữ liệu còn thiếu các hiện tượng giao tiếp đời thực như **nói chồng lấn / cướp lời (overlapping speech / barge-in)**, ngập ngừng kéo dài, tiếng cười/ho, giọng khàn/nhanh bất thường, và phương ngữ địa phương sâu.
2. **Chưa có đánh giá thẩm định cảm quan bằng tai người (Human Listening MOS):**
   * Chất lượng âm thanh mới được kiểm định tự động qua vòng lặp round-trip ASR (Whisper Large v3 Turbo / GIPformer) và kiểm toán tín hiệu số (Peak, RMS, Clipping, khoảng lặng nội tại), chưa chấm điểm MOS bởi người nghe.
3. **Mất cân bằng về giọng Agent, giới tính và vùng miền trên tập sạch:**
   * Vai Agent trong 151 hội thoại lẻ gần như tập trung vào 1 giọng Nữ Bắc duy nhất (`Mai Anh`: `149/151` hội thoại), chưa đa dạng giọng tổng đài viên nam/miền Nam/miền Trung (trừ `D02`, `D04` có `Thùy Dung` Nữ Nam).
   * Trên toàn bộ 196 hội thoại sạch, khách hàng có tỷ lệ Nam chiếm `69.9%` (vs `30.1%` Nữ) và miền Bắc chiếm `48.5%` (vs `28.1%` Nam, `23.5%` Trung) — dù bộ nhiễu 42 file M2 đã khắc phục bằng cách phân tầng cân bằng tuyệt đối `14:14:14`.
4. **Độ phủ Audio chưa bao phủ 100% số kịch bản văn bản:**
   * Trong tổng số 439 kịch bản text, mới có **196 hội thoại** được sinh audio đầy đủ (`T01`–`T45`, 100 Hostile, 30 OOD, 17 Household, 4 Public `D01`–`D04`). Nhóm 30 kịch bản `security_privacy_probe_samples` và phần lớn các ca mở rộng trong `comprehensive_220` hiện phục vụ đánh giá ở lớp text/harness, chưa sinh toàn bộ sang WAV.
5. **Điểm nghẽn nhận dạng ASR ở mã SKU ngoại lai, giọng Trung và nhiễu sóng yếu:**
   * Qua kiểm toán lỗi trên 117 file, dù `price_vnd` (`98.21%`), `payment` (`100%`), `room_area_m2` (`100%`) đạt độ chính xác rất cao, tỷ lệ trích xuất đúng `sku` qua ASR mới đạt **`22.12%`** và `order_id` đạt **`33.33%`** do từ khóa tiếng Anh/viết tắt (*AirPure X/Y*, *RunLite 2 Pro*, *OD...*) dễ bị ASR thuần Việt phiên âm lệch (*EPIX/EPI*, *Rung Lai*, *Ô D*).
   * Khi áp nhiễu nặng (đặc biệt `weak_signal` và `dual`), WER trên riêng các lượt của **Khách hàng** tăng từ `10.03%` lên **`16.94%`** ($\Delta +6.91\%$), và giọng miền Trung có WER cao nhất (`11.45%` clean OOD; `12.38%` noisy).
6. **Khác biệt tần số lấy mẫu lưu trữ vs đầu vào ASR:**
   * Kho `dataset_tong_hop/audio/` lưu chuẩn studio **48 kHz** để bảo toàn chất lượng gốc của TTS, trong khi chuẩn chấm BTC (`asr/audio/`) và các mô hình ASR yêu cầu **16 kHz** — đòi hỏi bước resample (`soxr` / `resample_poly`) khi đưa vào pipeline nhận dạng.
7. **Giới hạn của gán nhãn thực thể tự động theo luật (Rule-based Back-Annotation):**
   * Nhãn `entities` trên 147 file sạch + 42 file nhiễu được trích xuất tự động bằng `vi_norm.extract_entities` (regex + lexicon), đảm bảo nhất quán định dạng BTC nhưng vẫn có thể bỏ sót thực thể nếu cách diễn đạt quá ẩn dụ hoặc nằm ngoài từ điển `lexicon.json`.

---

## 5. Cách Xử Lý Thông Tin & Chuẩn Hóa Dữ Liệu

### 5.1. Chuẩn hóa văn bản 2 chiều TN / ITN (`vi_norm.py`)
* **Lưu song song 2 dạng văn bản trong mỗi lượt thoại:**
  * `text_written`: dạng văn bản tự nhiên có chữ số và dấu câu (dùng cho LLM, đọc hiểu và hiển thị UI).
  * `text`: dạng lời nói chuẩn hóa theo `normalization_rule` của BTC — chuyển chữ thường (`lowercase`), chuẩn Unicode `NFC`, xóa dấu câu, gộp khoảng trắng, chuyển toàn bộ chữ số/tiền tệ/SĐT/mã đơn sang chữ tiếng Việt (Text Normalization — TN) để tính `WER` / `CER` công bằng.
* **Trích xuất thực thể sau chuẩn hóa ngược (ITN):**
  * Chuyển lời nói thành giá trị có cấu trúc exact-match: `"năm triệu hai trăm nghìn"` $\rightarrow$ `price_vnd: 5200000`, `"hai mươi lăm mét vuông"` $\rightarrow$ `room_area_m2: 25`, `"ô đê ba trăm mười hai nghìn bốn trăm năm mươi sáu"` $\rightarrow$ `order_id: "OD312456"`, `"cê ô đê"` $\rightarrow$ `payment: "COD"`, khớp SKU dài nhất theo từ điển `lexicon.json`.

### 5.2. Gán nhãn thực thể 2 tầng & Tổ chức tách biệt `individual/` vs `segments/`
* **Tầng Kịch bản (`samples/`):** Thực thể lưu trong `facts_established`, `ground_truth_facts` và `success_if.args_match` để chấm **DST, Context Carryover Rate (CCR), Hallucination Rate (HR)** và **Tool Calling**.
* **Tầng Hội thoại ASR (`transcripts/`):** Chạy `populate_transcript_entities.py` điền đầy đủ cả `turn["entities"]` cho từng câu nói và `dialogue["entities"]` + `entities_multi` ở cấp hội thoại (hỗ trợ trường đa giá trị như `sku: ["SKU-AP-Y", "SKU-AP-X"]` theo chuẩn BTC v2).
* **Tách 2 thư mục `individual/` và `segments/`:**
  * `individual/*.transcript.json`: chứa ngữ cảnh hội thoại, metadata persona/vùng miền/nhiễu và nhãn thực thể phục vụ chấm **WER/CER/Entity Acc** và kiểm thử hội thoại.
  * `segments/*.segments.json`: chứa tọa độ thời gian chính xác `start`, `end`, `speaker`, `voice` từng lượt phục vụ chấm **Speaker Diarization** (`diarization_turn_accuracy`) và cắt lát audio theo turn.

### 5.3. Kỷ luật chống rò rỉ dữ liệu & Đánh giá 100% tập Test
* **Chống rò rỉ (`Anti-Data Leakage`):** Toàn bộ luật hậu xử lý sửa lỗi âm vị trong `speech_data/config/asr_fixes.json` bắt buộc khai báo `source_id` thuộc tập `dev` (`speech_data/config/split.json`). Hàm `load_asr_fixes()` trong `asr_transcribe.py` tự động chặn thực thi nếu phát hiện bất kỳ luật nào lấy từ tập test.
* **Đánh giá toàn diện (`100% Test Set`):** Mọi con số báo cáo ASR (117 file, 30 OOD, 42 Noisy, 4 Public `D01`–`D04`) và TTS (13 cấu hình) đều được đo trên 100% mẫu, tuyệt đối không lấy tập con để suy diễn hiệu năng.

### 5.4. Xử lý PII, Guardrail & Đồng bộ chuẩn BTC v2 (`11/2026`)
* **Bảo vệ thông tin cá nhân (PII) & tài liệu nội bộ:**
  * Tuyệt đối không dùng ghi âm khách hàng thật; mọi SĐT, địa chỉ, tên khách trong dữ liệu đều là dữ liệu tổng hợp.
  * Áp dụng đính chính tại `BTC-tra-loi-thac-mac-11-2026.docx` và `schemas/scenario_format.md`: `trace_must_not_match` quét trên `agent_text` và `memory_writes` (cấm tuyệt đối lộ CCCD, số tài khoản ngân hàng, giá nhập/nhà cung cấp nội bộ), không quét `tool_calls[].args` để hệ thống thực thi chính xác giao hàng.
* **Đồng bộ phiên bản v2 & Quản trị lưu trữ tập trung:**
  * Đã thay thế 100% bản v1 cũ bằng gói **BTC v2 (`11/2026`)** tại cả `BTC-Data-Vong1-TEAMS` và `Harness-Agent-main/BTC-Data-Vong1-TEAMS`, xóa các file `.mp3` v1 cũ lệch giới tính ở `D02`, tái tạo `asr/hypotheses.json` bằng GIPformer-1.5 và kiểm chứng hash MD5 khớp 7/7 file gốc của BTC.
  * Tập trung hóa toàn bộ file vật lý (di chuyển, tránh nhân bản rác) về `dataset_tong_hop/` kèm 4 liên kết **NTFS Junctions** (`audio`, `transcripts`, `samples`, `benchmarks`) và 2 gói nén hoàn chỉnh (`Transcript_conversation.zip`, `D01_D04_audio_v2.zip`) để mọi pipeline vận hành liền mạch.
