# Noisy Speech Dataset (/boost) — Cuộc thi Sudo Code 2026 (Milestone 2)

## 1. Giới thiệu tổng quan
Tập dữ liệu này được xây dựng nhằm đáp ứng toàn diện và vượt mức yêu cầu kỹ thuật của Ban Tổ Chức tại **Milestone 2 (Bảng C.1, Đề bài Cuối kỳ Sudo Code 2026)**:
> **"Audio có nhiễu (đường phố, sóng yếu) >= 20%"**

Đồng thời, tập dữ liệu ứng dụng công nghệ chuẩn hóa dynamic headroom **/boost** (trần biên độ đỉnh tuyệt đối `Peak = 0.8900` tức `-1.0 dBFS`, `0 clipping PCM16`), bảo toàn trường âm thanh tự nhiên (no-pumping flutter) và được đánh giá toàn bộ 100% mẫu qua mô hình nhận dạng tiếng nói tự động **GIPformer-1.5-68M-rnnt** (Sherpa-ONNX INT8 CPU).

---

## 2. Thông số & Phân bổ Stratified Sampling
- **Tổng số cuộc gọi trong pool audio gốc:** `192 file`
  * Dialogs tiêu chuẩn (T01 - T45): `45 file`
  * Household Multi-party (H01 - H15, R01, R02): `17 file`
  * Hostile & Escalation (HOS-001 - HOS-100): `100 file`
  * Out-of-Domain (OOD-01 - OOD-30): `30 file`
- **Số lượng audio làm nhiễu:** `42 file`
- **Tỷ lệ có nhiễu đạt được:** $\frac{42}{192} = \mathbf{21.88\%} \ge \mathbf{20.0\%}$ (ĐẠT CHUẨN BTC).
- **Phân bổ theo nhóm kịch bản:**
  * Dialogs: 10 files (22.2%)
  * Household Multi-party: 4 files (23.5%)
  * Hostile & Escalation: 21 files (21.0%)
  * Out-of-Domain: 7 files (23.3%)
- **Phân bổ theo loại tạp âm vật lý:**
  * Đường phố (Street/Traffic Noise): `14 file`
  * Sóng yếu di động (Weak Signal / Cellular Degradation): `14 file`
  * Hỗn hợp (Dual Noise): `14 file`
  *(Tỷ lệ cân bằng tuyệt đối `1:1:1`)*
- **Phân bổ theo vùng miền giọng nói:**
  * Giọng Miền Bắc: `14 file`
  * Giọng Miền Trung: `14 file`
  * Giọng Miền Nam: `14 file`
  *(Tỷ lệ cân bằng tuyệt đối `1:1:1`)*

---

## 3. Mô hình âm học vật lý theo bài báo chuyên ngành
1. **Nhiễu Đường phố (Street Noise):**
   - Động cơ xilanh đơn 4 thì (firing ~34Hz kèm chuỗi sóng hài 2x..8x, Butterworth 80-1200Hz).
   - Ma sát lốp xe mặt đường nhựa (250-2800Hz) điều chế Gaussian pass-by.
   - Còi xe máy âm kép đô thị (410-435Hz) và còi ô tô hợp âm tam độ (415 & 515Hz).
   - Áp suất gió lộng tạt màng micro (<110Hz).
2. **Kênh Sóng yếu (Weak Signal / Cellular Channel Degradation):**
   - Lọc thông dải viễn thông chuẩn ITU-T PSTN / G.711 (300-3400Hz zero-phase).
   - Suy hao đa đường Rayleigh fading (Doppler spread 1.5Hz).
   - Rớt gói VoIP/VoLTE (micro-dropouts 15-32ms).
   - Nhiễu xung điện từ GSM 217Hz TDMA frame buzz và sàn nhiễu nhiệt telephony.
3. **Dual Noise (Hỗn hợp):**
   - Khách hàng đang lưu thông ngoài đường phố và đồng thời trong vùng lõm sóng di động.
4. **Cân bằng năng lượng & /boost:**
   - Khách hàng: SNR ~ 12.0 - 13.0 dB (thực tế, rõ chữ).
   - Tư vấn viên: SNR ~ 25.5 dB (tai nghe headset call center chống ồn).
   - Khoảng nghỉ ambient: SNR ~ 19.0 dB với điều chế mượt mà 250ms raised-cosine.
   - Chuẩn hóa /boost: Peak ceiling = 0.8900 (-1.0 dBFS), 0 clip PCM16.

---

## 4. Tóm tắt kết quả đánh giá GIPformer-1.5-68M-rnnt
Tuân thủ nghiêm ngặt **RULE[user_global]**, 100% (42/42 file) được đánh giá đối chiếu song song Clean Baseline vs Noisy:
- **Clean Tuned Micro WER:** `8.21%` $\rightarrow$ **Noisy Tuned Micro WER:** `10.72%` (Δ = `+2.51%`).
- **Clean Tuned Micro CER:** `3.66%` $\rightarrow$ **Noisy Tuned Micro CER:** `5.69%` (Δ = `+2.03%`).
- **Word Accuracy:** `89.28%` | **Char Accuracy:** `94.31%`.
- **Entity Accuracy:** `73.10%` (chỉ giảm nhẹ 3.45% so với bản sạch 76.55%).
- **Tốc độ xử lý:** RTF = `0.0482` (nhanh gấp **20.7 lần thời gian thực**).
- **Độ trễ trung bình:** `390.8 ms/lượt` (p50: 322.0ms, p95: 800.8ms).

---

## 5. Cấu trúc thư mục & Artifacts
```
speech_data/all_tts_audio_outputs/noisy_dataset/
├── [42 audio files .wav]            # 48 kHz Mono PCM_16 Peak=0.8900
├── segments/                        # 42 file .segments.json có đo đạc SNR từng lượt
├── manifest.json                    # Metadata tổng hợp toàn bộ 42 file
├── gipformer_noisy_evaluation.json  # Dữ liệu đánh giá chi tiết Clean vs Noisy
├── GIPFORMER_NOISY_EVALUATION_REPORT.md  # Báo cáo Markdown chi tiết khoa học
└── README.md                        # Hướng dẫn này
```
*(Thư mục được sao lưu và ánh xạ đồng bộ tại `speech_data/dataset_audio_generate_TTS/noisy_dataset/`)*
