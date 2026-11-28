# BÁO CÁO BENCHMARK TỔNG HỢP CÁC MÔ HÌNH TEXT-TO-SPEECH (TTS) TIẾNG VIỆT & CODE-SWITCHING TRÊN CPU

> **Trạng thái đợt chạy mới (`11/11/2026` — Clean Rerun):** Toàn bộ **21 mục kết quả cũ** trong `speech_data/tts_benchmark_samples/` cùng các bản tải dở dang phát sinh trước đó trong HF cache đã được **xóa sạch hoàn toàn**, sau đó chạy sinh lại trực tiếp toàn bộ pipeline TTS **100% offline trên CPU** (`HF_HUB_OFFLINE=1`) với nguyên văn đoạn văn mẫu 3 đoạn Vi-En Code-Switching. *(Lưu ý: `/boost` là tag lệnh người dùng nhập trong prompt, không phải tên một mô hình TTS).*
>
> **Tổng số mẫu âm thanh mới đã xuất:** **13 file audio `.wav` (PCM 16-bit Mono)** trên **6 mô hình TTS chạy được offline trên CPU (< 1B tham số)** và **11 cấu hình giọng / độ chính xác (`FP32` & `INT8`)**, lưu tập trung tại `speech_data/tts_benchmark_samples/`.
>
> **Quy ước đơn vị dung lượng:** Thước đo dung lượng file audio `.wav` dùng `1 KB = 1 KiB = 1.024 B` (khớp trường `file_size_kb` trong JSON); dung lượng trọng số/thư mục mô hình ghi theo `MiB` (`1 MiB = 1.048.576 B`) để phản ánh chính xác dung lượng nhị phân trên đĩa.

---

## 1. Đoạn Văn Bản Mẫu Đầu Vào (Prompt Kiểm Thử Nguyên Bản)

Tất cả 13 file âm thanh đều được nạp **nguyên văn** (không phiên âm hóa tiếng Việt cho từ tiếng Anh) từ cùng một đoạn văn 3 đoạn dài **810 ký tự** (**640 ký tự không khoảng trắng**, **642 ký tự** nếu tính 2 ký tự xuống dòng `\n`) gồm **17 thuật ngữ tiếng Anh chuyên biệt** (tổng **18 lượt xuất hiện** do từ `team` xuất hiện 2 lần; **172 từ / 629 ký tự không khoảng trắng chuẩn hóa** qua `vi_norm.normalize_for_wer(..., apply_tn=True)`):

```text
Chào mọi người, trước khi bắt đầu buổi meeting chính thức lúc 9 giờ sáng, tôi muốn update nhanh một số thông tin quan trọng về project mới của công ty. Hiện tại, phần concept và tài liệu design đã hoàn thành, các bạn cần kiểm tra kỹ và gửi feedback cho team trước khi bước vào giai đoạn coding. Hãy chú ý kiểm soát chặt chẽ tiến độ để không bị trễ deadline đã cam kết với khách hàng.
Bên cạnh đó, bộ phận kỹ thuật cần double-check lại toàn bộ hệ thống server nhằm đảm bảo không xảy ra sự cố crash khi lượng traffic tăng cao. Nếu phát hiện bất kỳ lỗi bug nào ảnh hưởng đến trải nghiệm của người dùng, vui lòng liên hệ ngay với bộ phận support để được xử lý kịp thời.
Cuối cùng, sau khi hoàn thành đợt testing này, chúng ta sẽ tổ chức một buổi review tổng thể để đánh giá lại toàn bộ hiệu suất hoạt động của team
```

**Danh sách 17 thuật ngữ tiếng Anh kiểm tra:** `meeting`, `update`, `project`, `concept`, `design`, `feedback`, `team` (×2), `coding`, `deadline`, `double-check`, `server`, `crash`, `traffic`, `bug`, `support`, `testing`, `review`.

---

## 2. Cấu Hình Phần Cứng & Môi Trường Thực Nghiệm

| Thành phần | Thông số đo thực tế trên máy | Ghi chú kỹ thuật |
| :--- | :--- | :--- |
| **CPU** | **AMD Ryzen 7 7730U with Radeon Graphics** (8 Cores / 16 Threads, Zen 3) | Hỗ trợ AVX2, **không có AVX-VNNI** |
| **RAM** | **15.40 GiB** (`16.54 GB`, 16 GB DDR4) | Đủ vận hành toàn bộ mô hình ONNX < 1B |
| **GPU** | AMD Radeon (TM) Graphics tích hợp (`torch.cuda.is_available() == False`) | **Không có GPU NVIDIA / Không dùng CUDA** |
| **Hệ điều hành** | Windows 11 (`Windows-11-10.0.26200-SP0`), Python **3.13.5** | Chạy trong `.venv`, `HF_HUB_OFFLINE=1` |
| **Thư viện TTS / ASR** | `vieneu 3.8.3`, `zerotts 0.1.5`, `supertonic 1.3.1`, `piper-tts 1.8.0`, `onnxruntime 1.30.0`, `faster-whisper 1.2.1` | ORT Providers khả dụng: `['AzureExecutionProvider', 'CPUExecutionProvider']` (chạy trên CPU) |
| **Bộ kiểm định Round-trip ASR** | `whisper-large-v3-turbo-ct2` (`1,546.55 MiB`, CPU INT8, `cpu_threads=4`, `language="vi"`, `beam_size=5`, không mớm prompt) | Giải mã array `16 kHz` qua `soundfile` + `soxr`; chạy cả 2 chế độ `VAD` (`vad_filter=True, condition_on_previous_text=False`) và `Raw` (`vad_filter=False, condition_on_previous_text=True`) |

> [!NOTE]
> **Giới hạn phương pháp đo:** Mọi chỉ số WER/CER và tỷ lệ nhận diện từ tiếng Anh được đo tự động qua vòng lặp **TTS -> WAV -> Whisper Large v3 Turbo ASR** kết hợp kiểm tra biên độ/clipping/khoảng lặng trực tiếp trên file `PCM_16` bằng `_saved_wav_audit`. **Chưa thực hiện nghe thẩm định thủ công bằng tai người (Human Listening MOS)** trên 13 file mới; người dùng nên nghe kiểm chứng trực tiếp qua link file `.wav` trong Mục 4.

---

## 3. Bảng Xếp Hạng & So Sánh Tổng Hợp 6 Mô Hình Chạy Được Trên CPU

Bảng dưới tổng hợp **đầy đủ 13 cấu hình giọng / precision** đã chạy sinh audio thành công trên CPU ở đợt chạy lại `11/11/2026`:

| Hạng* | Mô hình & Biến thể | Giọng / Accent | Tham số / Dung lượng đĩa thực tế | Sample Rate | RTF (CPU) | Thời lượng WAV | Peak / Clip (PCM_16) | Khoảng lặng nội tại Max | Whisper WER (VAD / Raw) | EN Terms (VAD / Raw) | Nhận xét kỹ thuật trọng tâm |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **1** | **VieNeu-TTS-v3-Turbo (INT8)** | **Mai Anh** (Nữ · Bắc) | ~100M (`157.83 MiB` ONNX INT8) | **48 kHz** | **0.5026** | 47.96s | **0.7612 (`0` clip)** | 0.68s | **1.16%** / **1.16%** | **17/17** / **17/17** | 🏆 **Cân bằng 48 kHz xuất sắc & bắt trọn `17/17` EN**: `CER 0.32%` thấp nhất cả đợt trên cả VAD lẫn Raw (`miss=[]` gồm cả `bug`), **0 clipping** biên độ an toàn (`0.7612`), ~2.0x real-time (`24.103s`). |
| **2** | **VieNeu-TTS-v3-Nano** | **Anh Khôi** (Nam · Bắc) | 48M (`268.70 MiB` HF cache) | 24 kHz | **0.2481** | 49.28s | **0.9964 (`0` clip)** | 0.72s | **0.58%** / **1.16%** | **17/17** / 16/17 | 🏆 **WER VAD thấp nhất (`0.58%`) & bắt trọn `17/17` EN**: nhanh ~4.0x real-time (`12.224s`), `0` clipping ở lần chạy mới (`peak 0.9964` sát trần `1.0`). |
| **3** | **Piper/VITS Vi-En CS** | **Quang Huy** (Nam · Bắc) | ~25M (`73.53 MiB` ONNX) | 22.05 kHz | **0.0875** | 34.68s | `1.0` (`6` mẫu, `0.0008%`) | 0.40s | **1.16%** / **1.16%** | **16/17** / 16/17 *(17/17 slice)* | 🏆 **Nhanh nhất nhóm chất lượng cao (~11.4x real-time)**: sinh 34.68s chỉ trong **3.034s**, `CER 0.64%`; cắt riêng `[21.5–29.0s]` Whisper nghe chuẩn `"lỗi bug nào"` (`17/17` EN). |
| **4** | **ZeroTTS** (`zeroweight-ai/ZeroTTS`) | **quangminh** (Nam · Bắc) | 202M (`999.45 MiB` snapshot) | **48 kHz** | 1.1398 | 36.83s | **0.9250 (`0` clip)** | **0.32s** | *(9.88%)* full / **0.58% split** | *(15/17)* full / **17/17 split** | 🏆 **48 kHz sạch & nhịp gọn nhất (`0.32s`), đạt `0.58% WER / 17/17 EN` khi tránh biên 30s**: full pass bị Whisper nhảy cóc đúng mốc `26.64–30.00s`; tách `[0–22.5s] + [22.5–36.83s]` phục hồi 100% vế `support` & `bug`. |
| **5** | **VieNeu-TTS-v3-Turbo (INT8)** | **Thái Sơn** (Nam · Nam) | ~100M (`157.83 MiB` ONNX INT8) | **48 kHz** | **0.4960** | 50.46s | **0.8411 (`0` clip)** | 0.70s | **1.74%** / **1.74%** | **16/17** / 16/17 | Studio 48 kHz, **0 clipping**, ~2.0x real-time (`25.031s`); vượt trội bản FP32 cùng giọng (`1.74%` vs `3.49%`, `CER 0.64%`), chỉ `bug` bị ASR nghe thành `"bất"`. |
| **6** | **VieNeu-TTS-v3-Nano** | **Mai Anh** (Nữ · Bắc) | 48M (`268.70 MiB` HF cache) | 24 kHz | **0.2475** | 50.09s | **0.7556 (`0` clip)** | 0.68s | *(7.56%)* / **1.16%** | **16/17** / 16/17 | Nhanh ~4.0x real-time (`12.396s`), **0 clipping**; `Raw` và `VAD (cond=True)` cùng đạt **1.16% (`CER 0.79%`)**, riêng `VAD (cond=False)` bị Whisper bịa outro tại `50.00–79.98s`. |
| **7** | **VieNeu-TTS-v3-Turbo (FP32)** | **Mai Anh** (Nữ · Bắc) | ~100M (`453.38 MiB` ONNX FP32) | **48 kHz** | 0.6874 | 48.07s | **0.8351 (`0` clip)** | 0.68s | **2.33%** / 3.49% | **16/17** / 15/17 | 48 kHz **0 clipping** (`33.043s`); `VAD` giữ `16/17` EN (`double check`), riêng `Raw` nghe nhầm `double-check` thành `"gấp budget"`. |
| **8** | **Piper/VITS Vi-En CS** | **Ngọc Lan** (Nữ · Bắc) | ~25M (`73.53 MiB` ONNX) | 22.05 kHz | **0.0916** | 42.46s | `1.0` (`6` mẫu, `0.0006%`) | 0.46s | **2.33%** / **2.33%** | 15/17 / 15/17 | Rất nhanh (~10.9x real-time, `3.890s`), phát âm `support` bị Whisper nghe thành `"sơ cốt"` và `bug` thành `"bốc"`. |
| **9** | **ZeroTTS** (`zeroweight-ai/ZeroTTS`) | **maichi** (Nữ · Bắc) | 202M (`999.45 MiB` snapshot) | **48 kHz** | 1.1794 | 41.79s | **0.9474 (`0` clip)** | **0.34s** | **2.91%** / **2.91%** | **16/17** / 16/17 | 48 kHz **0 clipping**, nhịp đều nhất (`0.34s`), không ảo giác cuối file; chậm nhất đợt (`49.286s`, >1x real-time). |
| **10** | **VieNeu-TTS-v3-Turbo (FP32)** | **Thái Sơn** (Nam · Nam) | ~100M (`453.38 MiB` ONNX FP32) | **48 kHz** | 0.6829 | 50.19s | **0.8475 (`0` clip)** | 0.68s | 3.49% / 3.49% | **16/17** / 16/17 | Không clipping (`34.273s`), giữ `double-check` (`16/17` EN), sai nhỏ vài từ Việt (*"Tiện tại"*, *"Để có"*, *"bộ phần"*). |
| **11** | **Supertonic-3** | **M1** (Nam · Đa ngữ) | 99M (`379.91 MiB` `onnx/`) | 44.1 kHz | 0.2678 | **77.02s** | 0.6553 (`0` clip) | **4.72s** ❌ | 10.47% / *(16.28%)* | 14/17 / 15/17 | ❌ **Kéo dãn & mất nhịp nặng**: dài **77.02s** với **26 khoảng lặng >= 0.4s** (tối đa **4.72s**), rớt chữ (*deadline* -> `"Z-Line"`, *traffic* -> `"tweak"`/`"feedback"`), lặp `"feedback, feedback"` & `"Nếu, nếu"`, RMS nhỏ (**-27.80 dBFS**). |
| **12** | **Supertonic-3** | **F1** (Nữ · Đa ngữ) | 99M (`379.91 MiB` `onnx/`) | 44.1 kHz | 0.2561 | **77.09s** | 0.3751 (`0` clip) | **3.84s** ❌ | 13.37% / *(23.26%)* | 13/17 / 13/17 | ❌ **Lặp cụm & hỏng Code-Switching**: dài **77.09s** với **14 khoảng lặng >= 0.4s** (tối đa **3.84s**), lặp *"9 giờ sáng, 9 giờ sáng"*, *"công công ty"*, *"cần cần"*, *"cho team, cho team"*, *"cam cam kết"*; biến `double-check` -> `"giao bưu check"`, `crash... traffic` -> `"cắt tắp fix-fix-tào"`. |
| **13** | **Piper-TTS `vi_VN` (`25hours`)** | **25hours_single-low** (Nữ · Bắc) | ~15M (`60.18 MiB` ONNX / `60.19 MiB` cả config) | 16 kHz | **0.0425** | 47.64s | `1.0` (`6` mẫu, `0.0008%`) | 0.28s | *(38.95%)* / **30.81%** | **0/17** / **0/17** | ❌ **Sập hoàn toàn tiếng Anh & thiếu thanh điệu Việt**: thiếu 6 ký hiệu trong `phoneme_id_map` (**117 cảnh báo**), `0/17` EN (*"Mỹ tính"*, *"con giật"*, *"xương cơ"*, *"sữa to"*, *"hưu thông thể"*). |

*\*Xếp hạng ưu tiên khả năng đọc đúng cả tiếng Việt lẫn thuật ngữ tiếng Anh (WER/CER + EN Terms), độ ổn định nhịp điệu không rơi chữ/ngắt quãng bất thường, chất lượng tín hiệu (`0` clipping, RMS hợp lý) và tốc độ CPU.*

> [!NOTE]
> **Ghi chú đối chiếu dung lượng, phạm vi chọn giọng & ngưỡng đo khoảng lặng:**
> - **Dung lượng đĩa đầy đủ:** `VieNeu-TTS-v3-Turbo` chỉ tính thư mục weights chạy ONNX (`onnx_update` `453.38 MiB` / `onnx_int8` `157.83 MiB`), thực tế còn dùng chung codec `MOSS-Audio-Tokenizer-Nano-ONNX` trong HF cache (`86.38 MiB`) và bộ khử nhiễu `denoiser.onnx` (`40.69 MiB`, cũng có trong `speech_data/models/vieneu-tts-v3-turbo/`); thư mục local tổng `2,057.97 MiB` do chứa thêm nhánh `gguf` (`457.85 MiB`), `update` (`236.52 MiB`) và nhánh `onnx/` cũ (`434.94 MiB`, thiếu `config.json` & `tokenizer.json` nên không dùng được cho `OnnxV3LiteEngine` của `vieneu 3.8.3`). `ZeroTTS` snapshot `999.45 MiB` (`999.46 MiB` cả thư mục HF cache) đã tích hợp sẵn MOSS codec; `Supertonic-3` có `379.91 MiB` trong `onnx/` (`379.63 MiB` riêng 4 file `.onnx`) và `384.83 MiB` cho toàn bộ `~/.cache/supertonic3`.
> - **Danh sách preset voice (`vieneu 3.8.3`):** Package cung cấp **25 preset voices** cho v3-Turbo (mặc định `Hải Đăng`; có 3 alias giữ tên cũ: `Hải Đăng <- ['Minh Quân Pro', 'Minh Quân']`, `Thiện Minh <- ['Anh Khôi']`, `Quốc Tuấn <- ['Mạnh Dũng']`, chênh với `23` giọng ghi trong `README.md` bản cũ) và **11 preset voices** cho v3-Nano (mặc định `Minh Quân`, có `"Anh Khôi"` `Nam · Bắc`).
> - **Phạm vi lấy mẫu giọng đọc (Voice Coverage):** Mỗi mô hình đa giọng được thử nghiệm **2 giọng đại diện (1 Nữ + 1 Nam)** — `v3-Turbo` (`2/25`), `v3-Nano` (`2/11`), `ZeroTTS` (`2/8` trong `voices/index.json`), `Supertonic-3` (`2/10` trong `voice_styles/`), `Piper Vi-En CS` (`2/5` speakers `0, 2`) — cùng `Piper 25hours` (`1/1`), xuất đủ 13 file `.wav` trên toàn bộ 6 engine TTS offline chạy được trên CPU.
> - **Nhãn quy ước trong script:** Tên `"Ngọc Lan"` (`spk_id=0`) / `"Quang Huy"` (`spk_id=2`) của `Piper/VITS Vi-En CS` (file `.onnx.json` đánh số `"0".."4"`) và nhãn vùng miền `"Bắc"` của `ZeroTTS` (`index.json` ghi `"vi"`) được gán quy ước trong `benchmark_tts_cpu_batch2.py`.
> - **Khoảng lặng nội tại:** Đo theo khung `20 ms` có RMS `< -50 dBFS` sau khi cắt phần im lặng ở đầu/cuối file WAV (`ZeroTTS` & `Piper 25hours` có `0` khoảng lặng nội tại `>= 0.40s`, tối đa chỉ `0.28–0.34s`).

---

## 4. Chi Tiết Toàn Bộ 13 File Audio Đầu Ra & Kết Quả Đo Kiểm Chứng

Tất cả file được lưu dạng **PCM 16-bit Mono `.wav`** trong `speech_data/tts_benchmark_samples/`. Metadata gốc được lưu tại `tts_benchmark_results.json` (Đợt 1) và `tts_benchmark_results_batch2.json` (Đợt 2).

### 4.1. Đợt 1 — Script `benchmark_tts_cpu.py` (7 File Audio)

| STT | Mô hình & Biến thể | Giọng đọc | File Audio Đầu Ra (Click để nghe) | Chunks | Load (s) | Infer (s) | Dur (s) | RTF | RMS (dBFS) | Kích thước | WER / CER (VAD) | EN Terms Bị Thiếu (VAD) |
| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 1 | `VieNeu-TTS-v3-Turbo (FP32)` | Mai Anh | v3turbo_fp32_maianh_corporate_meeting_cs.wav | 5 | 8.66 | 33.043 | 48.07 | 0.6874 | -19.68 | 4,506.6 KB | 2.33% / 0.95% *(Raw: 3.49%)* | `bug` *(Raw thêm `double-check`)* |
| 2 | `VieNeu-TTS-v3-Turbo (FP32)` | Thái Sơn | v3turbo_fp32_thaison_corporate_meeting_cs.wav | 5 | 8.66 | 34.273 | 50.19 | 0.6829 | -19.44 | 4,705.4 KB | 3.49% / 1.43% | `bug` |
| 3 | `VieNeu-TTS-v3-Turbo (INT8)` | Mai Anh | v3turbo_int8_maianh_corporate_meeting_cs.wav | 5 | 3.84 | 24.103 | 47.96 | 0.5026 | -19.51 | 4,496.3 KB | **1.16% / 0.32%** | **Không thiếu (17/17)** ✅ |
| 4 | `VieNeu-TTS-v3-Turbo (INT8)` | Thái Sơn | v3turbo_int8_thaison_corporate_meeting_cs.wav | 5 | 3.84 | 25.031 | 50.46 | 0.4960 | -19.87 | 4,730.7 KB | **1.74% / 0.64%** | `bug` |
| 5 | `VieNeu-TTS-v3-Nano` | Mai Anh | v3nano_maianh_corporate_meeting_cs.wav | 9 | 1.30 | 12.396 | 50.09 | 0.2475 | -18.19 | 2,348.0 KB | 7.56% / 5.72% *(Raw/cond=True: **1.16% / 0.79%**)* | `bug` |
| 6 | `VieNeu-TTS-v3-Nano` | Anh Khôi | v3nano_anhkhoi_corporate_meeting_cs.wav | 9 | 1.30 | 12.224 | 49.28 | 0.2481 | -17.80 | 2,309.9 KB | **0.58% / 0.48%** *(Raw: 1.16% / 0.79%)* | **Không thiếu (17/17)** ✅ *(Raw thiếu `bug`)* |
| 7 | `Piper-TTS vi_VN` | 25hours_single-low | piper_corporate_meeting_cs.wav | 6 (gap 0.2s) | 2.13 | 2.024 | 47.64 | **0.0425** | -15.33 | 1,488.8 KB | 38.95% / 32.43% *(Raw: 30.81% / 24.01%)* | **17/17 thiếu (0/17 nhận được)** ❌ |

### 4.2. Đợt 2 — Script `benchmark_tts_cpu_batch2.py` (6 File Audio)

| STT | Mô hình | Giọng đọc | File Audio Đầu Ra (Click để nghe) | Chunks | Load (s) | Infer (s) | Dur (s) | RTF | RMS (dBFS) | Kích thước | WER / CER (VAD) | EN Terms Bị Thiếu (VAD) |
| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 8 | `ZeroTTS` | maichi | zerotts_maichi_corporate_meeting_cs.wav | 6 (gap 0.15s) | 10.60 | 49.286 | 41.79 | 1.1794 | -17.20 | 3,917.9 KB | 2.91% / 1.75% | `bug` |
| 9 | `ZeroTTS` | quangminh | zerotts_quangminh_corporate_meeting_cs.wav | 6 (gap 0.15s) | 10.60 | 41.979 | 36.83 | 1.1398 | -18.64 | 3,452.9 KB | 9.88% / 8.74% *(Split 2 nửa: **0.58% / 0.48%**)* | `bug`, `support` *(Split: **0 thiếu, 17/17** ✅)* |
| 10 | `Supertonic-3` | F1 | supertonic3_f1_corporate_meeting_cs.wav | 3 (gap 0.3s) | 1.34 | 19.739 | 77.09 | 0.2561 | -26.67 | 6,639.7 KB | 13.37% / 12.24% *(Raw: 23.26%)* | `double-check`, `crash`, `traffic`, `bug` |
| 11 | `Supertonic-3` | M1 | supertonic3_m1_corporate_meeting_cs.wav | 3 (gap 0.3s) | 1.34 | 20.622 | 77.02 | 0.2678 | -27.80 | 6,633.7 KB | 10.47% / 9.54% *(Raw: 16.28%)* | `deadline`, `traffic`, `bug` *(Raw: `traffic`, `bug`)* |
| 12 | `Piper/VITS Vi-En CS` | Ngọc Lan | piper_vits_cs_ngoclan_corporate_meeting_cs.wav | 6 (gap 0.2s) | 2.83 | 3.890 | 42.46 | **0.0916** | -14.63 | 1,828.6 KB | 2.33% / 1.59% | `bug`, `support` |
| 13 | `Piper/VITS Vi-En CS` | Quang Huy | piper_vits_cs_quanghuy_corporate_meeting_cs.wav | 6 (gap 0.2s) | 2.83 | 3.034 | 34.68 | **0.0875** | -16.85 | 1,493.6 KB | **1.16% / 0.64%** | `bug` *(Slice `[21.5–29.0s]`: **0 thiếu, 17/17** ✅)* |

---

## 5. Phân Tích Kỹ Thuật Chuyên Sâu Từ Dữ Liệu Thực Nghiệm

### 5.1. Nguyên nhân gốc rễ lỗi của `Supertonic-3`, `Piper 25hours` và độ sạch biên độ `PCM_16`
- **`Supertonic-3` bộc lộ lỗi nghiêm trọng trên chunk tiếng Việt dài (`st_chunk_text(..., max_len=300)` chia thành 3 chunk `[294, 229, 285]` ký tự):**
  - Dù đã truyền tường minh `silence_duration=0.3` và chạy rất nhanh (`RTF 0.2561–0.2678`), bộ dự đoán thời lượng của mô hình tự chèn **14 khoảng lặng >= 0.4s (F1, tối đa 3.84s)** và **26 khoảng lặng >= 0.4s (M1, tối đa 4.72s)**, kéo tổng thời lượng lên **77.02–77.09s** (~gấp đôi các mô hình khác), mức RMS chỉ còn **-26.67 đến -27.80 dBFS**.
  - **F1 (`WER 13.37%` VAD)** lặp hàng loạt cụm từ (*"9 giờ sáng, 9 giờ sáng"*, *"công công ty"*, *"cần cần"*, *"cho team, cho team"*, *"cam cam kết"*), rơi *"Hãy"*, *"đánh giá lại"*, đọc sai `double-check` -> `"giao bưu check"` và `crash khi lượng traffic tăng cao` -> `"cắt tắp fix-fix-tào"`. **M1 (`WER 10.47%` VAD)** đọc mất cụm (*"trước khép đầu"*, *"chặt chẽ tiến độ"*, *"Z-Line"*, *"tweak"*), lặp *"feedback, feedback"* và *"Nếu, nếu"*. Kết luận cũ cho rằng `Supertonic-3` không bao giờ lặp từ bị bác bỏ hoàn toàn trên văn bản dài.
- **Nguyên nhân gốc vì sao `Piper 25hours` sụp đổ (`0/17` EN, `30.81%–38.95%` WER) trong khi `Piper/VITS Vi-En CS` đạt `1.16%–2.33%`:**
  - Kiểm tra trực tiếp cấu hình `.onnx.json` và `PiperVoice.phonemize(...)` cho thấy cả hai đều dùng `espeak-ng` voice `vi` (trả về mã thanh điệu `'1'..'7'` và ký hiệu răng `'̪'`). Tuy nhiên, file `vi_VN-25hours_single-low.onnx.json` (`num_symbols=130`) **thiếu toàn bộ 6 ký hiệu `['2', '4', '5', '6', '7', '̪']` trong `phoneme_id_map`** (chỉ giữ `'1'`, `'3'`, `'8'`). Trên đoạn văn 810 ký tự, `Piper 25hours` phát sinh tới **117 lỗi thiếu phoneme (`Missing phoneme from id map`)**, làm rụng hàng loạt thanh điệu tiếng Việt lẫn toàn bộ âm tiết tiếng Anh (`0/17` EN: *"Mỹ tính"*, *"con giật"*, *"xương cơ"*, *"sữa to"*, *"hưu thông thể"*).
  - Ngược lại, `vi_VN-csa-voice-piper-v3-medium.onnx.json` (`num_symbols=256`, 5 speakers) có **`0` phoneme bị thiếu**, giúp `Quang Huy` đạt `WER 1.16% / CER 0.64%` (`16/17` full, `17/17` trên slice) và `Ngọc Lan` đạt `2.33% / 1.59%` (`15/17`).
- **Clipping `PCM_16`:** Hai mô hình Piper (`25hours` và `Vi-En CS`) đều có **6 mẫu chạm trần `±32767/-32768`** (`0.0006%–0.0008%`). Trái lại, **`VieNeu-TTS-v3-Turbo` (FP32 & INT8)**, **`ZeroTTS`**, **`Supertonic-3`** và **`VieNeu-TTS-v3-Nano` ở lần chạy 11/11 đều đạt `0` mẫu clipping** (riêng `v3-Nano Anh Khôi` có `peak = 0.9964` rất sát `1.0`, dễ dao động chạm đỉnh ở một số lần lấy mẫu ngẫu nhiên khác nếu không hạ gain nhẹ).

### 5.2. Hiện tượng từ `"bug"`, bẫy ranh giới 30s của Whisper & ảo giác phần kết
- **Mức độ nhận diện `"bug"` trên 13 file `11/11/2026`:**
  1. Hai cấu hình **`VieNeu-TTS-v3-Turbo (INT8) | Mai Anh`** (`47.96s`) và **`VieNeu-TTS-v3-Nano | Anh Khôi`** (`49.28s`) đạt thẳng **`17/17` EN (`miss=[]`, nghe rõ `"lỗi bug nào"`)** ngay trong lần chạy full-audio không mớm prompt. Ngoài ra, **`ZeroTTS | quangminh`** (khi tách khỏi ranh giới 30s) và **`Piper/VITS Vi-En CS | Quang Huy`** (slice `[21.5–29.0s]`) cũng cho kết quả unprompted là **`"lỗi bug nào"` (`17/17` EN)**.
  2. Trên 8 giọng còn lại thuộc `VieNeu`, `ZeroTTS maichi`, `Piper Ngọc Lan`, `Supertonic-3 F1/M1`, kiểm tra cắt đoạn `"Nếu phát hiện bất kỳ lỗi ... nào..."` không mớm prompt (`language="vi"`) vẫn cho thấy **đủ 1 âm tiết bắt đầu bằng phụ âm `/b/`** (`"bất"`, `"bớt"`, `"bước"`, `"bốc"`, `"bong"`), trong khi chỉ riêng **`Piper 25hours`** hỏng hoàn toàn vế này (`"bệ cục vệ nào"` / `"mất thị lượng bị cũng vậy nào"`). Khi truyền một từ khóa ngữ cảnh trung tính (`initial_prompt="thuật ngữ phần mềm: bug, support, traffic, crash"`), Whisper ánh xạ sang `"bug"` trên `Piper Ngọc Lan` và `Supertonic-3 F1`, nhưng `Piper 25hours` vẫn hỏng.
  3. Kiểm tra frontend G2P lý giải khác biệt: `sea-g2p` của `VieNeu` phiên âm `"lỗi bug nào"` chuẩn IPA thành `'lˈo5j bˈʌɡ nˈaː2w.'`, còn `PiperVoice.phonemize("lỗi bug nào")` (`espeak-ng -v vi`) tách `"bug"` thành đọc từng chữ cái **`bˈe ˈu ðˈe7`** (`b-u-g`), nên `Piper Vi-En CS` nén thành 1 âm tiết `/b/` dễ nghe hơn hẳn `Piper 25hours`.
- **Hai sai số kỹ thuật của bản thân Whisper đã được cô lập & kiểm chứng:**
  1. **Nhảy cóc tại ranh giới cửa sổ 30s (`ZeroTTS | quangminh`, `36.83s`):** Trên cả `VAD` lẫn `RAW`, Whisper nối segment `[23.78–26.64s]` (`"...người dùng,"`) nhảy thẳng tới `[30.00–34.28s]` (`"Cuối cùng..."`), bỏ qua hoàn toàn đoạn `[26.64–30.00s]` chứa vế `"vui lòng liên hệ ngay với bộ phận support để được xử lý kịp thời"`, làm `WER` vọt lên `9.88%` (`15/17` EN). Khi tách giải mã 2 nửa không chồng lấn `[0–22.5s] + [22.5–36.83s]`, toàn bộ câu bị bỏ sót hiện ra nguyên vẹn với **`WER 0.58% / CER 0.48% / 17/17 EN` (`miss=[]`)**.
  2. **Ảo giác đuôi câu khi `vad_filter=True, condition_on_previous_text=False` vs `vad_filter=False`:** Khi âm thanh vẫn còn tín hiệu thoại sát tới cuối file (`v3-Nano Mai Anh` `50.09s`, tail `0.5s` RMS `0.1335`; `Piper 25hours` `47.64s`, tail `0.5s` RMS `0.1235`), `vad_filter=True` giữ phần kết tới đúng `50.00s` / `47.48s` rồi mở cửa sổ 30s mới cho phần dư ~0.1s; do `condition_on_previous_text=False` không có ngữ cảnh trước, Whisper tự điền câu ảo YouTube (`"Cảm ơn các bạn đã theo dõi và hẹn gặp lại."` tại `50.00–79.98s` làm `v3-Nano Mai Anh` nhảy từ `1.16%` lên `7.56%`; `"Hãy subscribe cho kênh La La School..."` tại `47.48–77.46s` đẩy `Piper 25h` từ `30.81%` lên `38.95%`). Bật `condition_on_previous_text=True` hoặc tắt VAD (`Raw`) giúp `v3-Nano Mai Anh` về đúng **`1.16% / CER 0.79%`**. Ngược lại, `Supertonic-3 F1/M1` có `0.5s` cuối là khoảng lặng (`RMS 0.00002`), nên `VAD` cắt sạch đuôi ảo giác (`13.37% / 10.47%` so với `23.26% / 16.28%` ở `Raw`).

### 5.3. Đối chiếu `VieNeu-TTS-v3-Turbo` INT8 vs FP32 trên CPU Zen 3 (Không AVX-VNNI)
- Tài liệu gốc `vieneu-tts-v3-turbo/README.md` ghi chú `precision="int8"` *needs a CPU with VNNI*. Dù **Ryzen 7 7730U (Zen 3)** không có AVX-VNNI:
  - Bản **INT8 (`157.83 MiB`)** nạp nhanh hơn ~2.26x (`3.84s` vs `8.66s`), suy luận nhanh hơn ~1.37x (`RTF 0.4960–0.5026` vs `0.6829–0.6874`), **0 clipping**, và trong phép đo ASR đạt **`WER 1.16%–1.74% / CER 0.32%–0.64%` (`16–17/17` EN)** — tốt hơn cả bản **FP32 (`453.38 MiB`)** (`2.33%–3.49%`, trong đó Mai Anh `Raw` bị ASR nghe nhầm `double-check` thành `"gấp budget"`).
  - Do chưa chấm MOS bằng tai người về độ mượt âm sắc khi chạy INT8 không có VNNI, cả 4 file **FP32 & INT8** đều được giữ đầy đủ trong `VieNeu-TTS-v3-Turbo/` để đối chiếu trực tiếp.

---

## 6. Trạng Thái Các Mô Hình Không Thể Chạy Offline Trong Môi Trường Này (Đã Kiểm Chứng Trên Đĩa)

Danh sách dưới đây xác minh chính xác lý do từng mô hình TTS được nhắc tới trước đó **không thể xuất file audio** trên máy thuần CPU + `HF_HUB_OFFLINE=1` tại thời điểm chạy lại `11/11/2026`:

| Tên mô hình | Dung lượng / Trạng thái trên đĩa | Lý do kỹ thuật không chạy được offline trên CPU |
| :--- | :--- | :--- |
| **VieNeu v4** | Không có trọng số công khai trên HF/đĩa | Là phiên bản thương mại đóng (`vieneu.io`), không phát hành weights mã nguồn mở để chạy offline. |
| **`pnnbao-ump/VieNeu-TTS-v2`** | Có weights tại `speech_data/models/vieneu-tts-v2/` (`model.safetensors` `560.15 MiB` + `VieNeu-TTS-v2-Q4-K-M.gguf` `180.30 MiB`; tổng `766.02 MiB`) | `Vieneu(mode="v2")` trả về `None`; `mode="standard"` mặc định đòi `llama_cpp` (`ImportError`); khi ép nạp PyTorch (`gguf_filename=None`) load được `244/244` trọng số nhưng vẫn fail khi nạp codec do HF cache thiếu `neuphonic/neucodec-onnx-decoder-int8` và chưa cài package `neucodec` (`base.py`). |
| **Nhánh `update/` & `gguf/` của `VieNeu-TTS-v3-Turbo`** | Có sẵn trong `speech_data/models/vieneu-tts-v3-turbo/` (`update/` `236.52 MiB`, `gguf/` `457.85 MiB`) | `backend="pytorch"` (`update/`) đòi tải repo `OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano` (không có trong cache, chỉ có bản `-ONNX`); `gguf/` không được `V3TurboVieNeuTTS` hỗ trợ chạy trên CPU. |
| **`phucpx247/vieneu-tts-v2-turbo-gguf`** | Cache HF chỉ có `0.01 MiB` (`README.md`) | Không có file `.gguf` trên đĩa và thiếu `llama_cpp` + `neucodec`. |
| **`k2-fsa/OmniVoice`** | Cache HF chỉ có `0.01 MiB` (`README.md`); đã cài `omnivoice 0.2.1` | Không có file trọng số trên đĩa (`local_files_only=True` báo thiếu `model.safetensors`/`pytorch_model.bin`). |
| **`capleaf/viXTTS`** | Cache HF `0.00 MiB` (`README.md` `2,462 B`) | Không có file trọng số trên đĩa và chưa cài package `TTS` (Coqui TTS). |
| **`edge-tts 7.2.8` & Windows SAPI (`System.Speech`)** | Đã cài `edge-tts`; Windows có sẵn SAPI | `edge-tts` bắt buộc gọi Internet tới Microsoft Edge TTS; Windows SAPI trên máy chỉ có `Microsoft David`/`Zira` (`en-US`) và `Microsoft Huihui` (`zh-CN`), **không có giọng `vi-VN`**. |
| **`o6Dool/CossyVoice2_vietnamese_fintune` / `dangvansam/viet-tts` / `hynt/F5-TTS-Vietnamese-ViVoice` / `beyoru/Qwen3-TTS-12Hz-1.7B-Vi`** | Không có trong HF cache / `speech_data/models/` | Chưa có trọng số và dependencies tương ứng trên máy để chạy offline. |

---

## 7. Khuyến Nghị Sử Dụng Sau Đợt Kiểm Thử Mới

| Nhu cầu thực tế | Mô hình khuyến nghị | Lý do định lượng từ đợt benchmark 3 đoạn Vi-En (`11/11/2026`) |
| :--- | :--- | :--- |
| **Voiceover / Podcast 48 kHz cân bằng chất lượng, EN CS & tốc độ CPU** | 🏆 **`VieNeu-TTS-v3-Turbo (INT8)` (`Mai Anh` / `Thái Sơn`)** *(nên nghe đối chiếu với bản FP32)* | **48 kHz**, **0 clipping**, **RTF ~0.50** (~2.0x real-time), `Mai Anh` đạt **WER 1.16% / CER 0.32% / 17/17 EN (`miss=[]`)** trên cả VAD lẫn Raw, gọn nhẹ **`157.83 MiB`**. |
| **Voice Bot, Tổng đài, API tốc độ siêu cao có thuật ngữ tiếng Anh** | 🏆 **`Piper/VITS Vi-En Code-Switching` (`Quang Huy` / `Ngọc Lan`)** | **RTF 0.0875** (~11.4x real-time, sinh 34.68s chỉ mất **3.034s**), `Quang Huy` đạt **WER 1.16% / CER 0.64%** (`16/17` full, `17/17` slice), chỉ **`73.53 MiB`**. |
| **CPU yếu cần Flow-Matching nhẹ mà vẫn giữ tốt Vi-En** | 🏆 **`VieNeu-TTS-v3-Nano` (`Anh Khôi` / `Mai Anh`)** | Chỉ **48M** tham số, **RTF ~0.25** (~4.0x real-time), `Anh Khôi` đạt **WER 0.58% (VAD) / 1.16% (Raw)** và **17/17 EN**, **0 clipping** ở đợt này (lưu ý `peak 0.9964` sát trần `1.0`). |
| **Chất âm 48 kHz nhịp ngắt gọn tối đa, không cần real-time** | 🏆 **`ZeroTTS` (`quangminh` / `maichi`)** | **48 kHz**, **0 clipping**, khoảng lặng nội tại gọn nhất (**0.32–0.34s**), `quangminh` đạt **WER 0.58% / 17/17 EN** (khi kiểm thử tách ranh giới 30s). Đánh đổi bằng tốc độ chậm (**RTF ~1.14–1.18**). |
| **Cần tránh cho văn bản dài có Code-Switching** | ⚠️ `Supertonic-3` & `Piper-TTS vi_VN (25hours)` | `Supertonic-3` kéo dãn 77s với khoảng chết 3.8–4.7s và lặp/rớt từ; `Piper 25hours` thiếu 6 ký hiệu thanh điệu/dấu trong `phoneme_id_map`, hỏng **17/17** từ tiếng Anh. |
