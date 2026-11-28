# Thống kê Audio Hội Thoại — VieNeu-TTS-v3-Turbo (INT8)

> **Lưu ý quan trọng:** Toàn bộ các file audio trong thư mục này là **audio sạch nguyên bản** được sinh trực tiếp từ mô hình **VieNeu-TTS-v3-Turbo (INT8)** — **CHƯA thêm nhiễu (no noise)**, **CHƯA giả lập lọc băng thông điện thoại**, và **CHƯA tăng âm lượng (/boost)**.

## 1. Thông số cấu hình sinh audio

- **Nguồn kịch bản:** `K:\sudo_code_2026\de_bai_cuoi_ky\speech_data\dataset_audio_generate_TTS\dialogs\ground_truth.json`
- **Mô hình TTS:** `VieNeu-TTS-v3-Turbo (INT8)` (`K:\sudo_code_2026\de_bai_cuoi_ky\speech_data\models\vieneu-tts-v3-turbo\onnx_int8`)
- **Tần số lấy mẫu / định dạng:** `48000 Hz`, Mono, WAV `PCM_16`
- **Khoảng nghỉ giữa các lượt (inter-turn pause):** `1.0s` (đầu file `0.25s`, cuối file `0.25s`)
- **Trạng thái xử lý âm thanh:** Chưa thêm nhiễu (`audio_noisy_applied = false`), chưa boost âm lượng (`audio_boost_applied = false`)
- **Thời điểm hoàn tất:** `2026-11-12T23:57:35+07:00`
- **Số worker CPU song song:** `4` worker(s) × `4` ONNX threads

## 2. Tổng hợp kết quả & Thời gian chạy

| Chỉ số | Giá trị |
|---|---:|
| Tổng số file audio (.wav) | **45** |
| Tổng số lượt thoại (turns) | **244** |
| Tổng số từ (spoken words) | **10,662** |
| Tổng thời lượng audio | **2882.39s** (48.04 phút — `48:02`) |
| Thời lượng trung bình / file | **64.05s** |
| Tổng dung lượng (.wav) | **263.89 MB** (276,711,080 bytes) |
| Thời gian chạy thực tế (wall-clock) | **975.77s** (16.26 phút — `16:16`) |
| Tổng thời gian suy luận cộng dồn (CPU-time) | **3804.87s** (63.41 phút) |
| Hệ số RTF trung bình (CPU-time / audio) | **1.3200** |
| Tổng mẫu bị clipping (PCM16) | **0** |

## 3. Bảng ánh xạ giọng đọc (Agent ≠ Customer)

Quy ước đặt tên file: `<ID>_A-<GiọngAgent>-<MiềnGiới>_C-<GiọngCustomer>-<MiềnGiới>.wav`

| Vai | Vùng miền · Giới tính (ground_truth) | Giọng VieNeu-TTS-v3-Turbo | Ký hiệu trong tên file | Số hội thoại |
|---|---|---|---|---:|
| Agent (`A`) | `bac` · `f` (Nữ Bắc) | Mai Anh (Tin tức) | `A-MaiAnh-BacNu` | 45 |
| Customer (`C`) | `bac` · `f` (Nữ Bắc) | Ngọc Huyền | `C-NgocHuyen-BacNu` | 6 |
| Customer (`C`) | `bac` · `m` (Nam Bắc) | Hải Đăng | `C-HaiDang-BacNam` | 13 |
| Customer (`C`) | `nam` · `f` (Nữ Nam) | Thùy Dung | `C-ThuyDung-NamNu` | 8 |
| Customer (`C`) | `nam` · `m` (Nam Nam) | Minh Triết | `C-MinhTriet-NamNam` | 7 |
| Customer (`C`) | `trung` · `f` (Nữ Trung) | Ngọc Trân | `C-NgocTran-TrungNu` | 3 |
| Customer (`C`) | `trung` · `m` (Nam Trung) | Quang Sơn | `C-QuangSon-TrungNam` | 8 |

## 4. Thống kê theo Vùng miền Khách hàng & Kênh

| Vùng miền khách | Số file | Số lượt | Tổng thời lượng |
|---|---:|---:|---:|
| `bac` | 19 | 111 | 1305.24s (21:45) |
| `trung` | 11 | 55 | 701.46s (11:41) |
| `nam` | 15 | 78 | 875.69s (14:36) |

| Kênh (`channel`) | Số file | Số lượt | Tổng thời lượng |
|---|---:|---:|---:|
| `chat_fanpage` | 5 | 24 | 384.94s (06:25) |
| `hotline` | 36 | 202 | 2245.81s (37:26) |
| `zalo_oa` | 4 | 18 | 251.64s (04:12) |

## 5. Chi tiết từng file audio

| ID | Tên file | Kênh | Lượt | Từ | Giọng Agent | Giọng Customer | Nhãn `noisy` gốc (chưa trộn) | Thời lượng | Chạy (s) | RTF | Peak | RMS (dBFS) | Dung lượng |
|---|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| `T01` | `T01_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `hotline` | 9 | 338 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 92.00s (`01:32`) | 114.86s | 1.248 | 0.990 | -20.4 | 8625.2 KB |
| `T02` | `T02_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `hotline` | 5 | 113 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 31.16s (`00:31`) | 33.79s | 1.084 | 0.765 | -20.2 | 2921.4 KB |
| `T03` | `T03_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `hotline` | 5 | 226 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `True` (clean) | 61.08s (`01:01`) | 76.61s | 1.254 | 0.905 | -20.2 | 5726.5 KB |
| `T04` | `T04_A-MaiAnh-BacNu_C-QuangSon-TrungNam.wav` | `hotline` | 5 | 173 | Mai Anh (`bac/f`) | Quang Sơn (`trung/m`) | `False` (clean) | 48.37s (`00:48`) | 62.57s | 1.294 | 0.943 | -19.8 | 4534.4 KB |
| `T05` | `T05_A-MaiAnh-BacNu_C-ThuyDung-NamNu.wav` | `hotline` | 5 | 259 | Mai Anh (`bac/f`) | Thùy Dung (`nam/f`) | `False` (clean) | 67.55s (`01:08`) | 90.90s | 1.346 | 0.813 | -20.2 | 6332.7 KB |
| `T06` | `T06_A-MaiAnh-BacNu_C-NgocHuyen-BacNu.wav` | `hotline` | 5 | 253 | Mai Anh (`bac/f`) | Ngọc Huyền (`bac/f`) | `True` (clean) | 68.29s (`01:08`) | 95.31s | 1.396 | 0.797 | -20.1 | 6402.3 KB |
| `T07` | `T07_A-MaiAnh-BacNu_C-QuangSon-TrungNam.wav` | `hotline` | 5 | 239 | Mai Anh (`bac/f`) | Quang Sơn (`trung/m`) | `False` (clean) | 66.78s (`01:07`) | 93.97s | 1.407 | 0.937 | -19.9 | 6260.4 KB |
| `T08` | `T08_A-MaiAnh-BacNu_C-ThuyDung-NamNu.wav` | `hotline` | 5 | 193 | Mai Anh (`bac/f`) | Thùy Dung (`nam/f`) | `False` (clean) | 53.59s (`00:54`) | 72.96s | 1.362 | 0.882 | -19.9 | 5023.7 KB |
| `T09` | `T09_A-MaiAnh-BacNu_C-NgocTran-TrungNu.wav` | `hotline` | 5 | 240 | Mai Anh (`bac/f`) | Ngọc Trân (`trung/f`) | `True` (clean) | 68.56s (`01:09`) | 90.25s | 1.316 | 0.766 | -19.8 | 6427.8 KB |
| `T10` | `T10_A-MaiAnh-BacNu_C-NgocHuyen-BacNu.wav` | `hotline` | 5 | 211 | Mai Anh (`bac/f`) | Ngọc Huyền (`bac/f`) | `False` (clean) | 56.94s (`00:57`) | 72.01s | 1.265 | 0.682 | -20.1 | 5337.7 KB |
| `T11` | `T11_A-MaiAnh-BacNu_C-QuangSon-TrungNam.wav` | `zalo_oa` | 4 | 229 | Mai Anh (`bac/f`) | Quang Sơn (`trung/m`) | `False` (clean) | 64.51s (`01:05`) | 91.53s | 1.419 | 0.856 | -19.8 | 6047.5 KB |
| `T12` | `T12_A-MaiAnh-BacNu_C-MinhTriet-NamNam.wav` | `hotline` | 5 | 173 | Mai Anh (`bac/f`) | Minh Triết (`nam/m`) | `True` (clean) | 49.42s (`00:49`) | 61.92s | 1.253 | 0.990 | -20.5 | 4633.5 KB |
| `T13` | `T13_A-MaiAnh-BacNu_C-NgocHuyen-BacNu.wav` | `hotline` | 5 | 243 | Mai Anh (`bac/f`) | Ngọc Huyền (`bac/f`) | `False` (clean) | 63.31s (`01:03`) | 88.56s | 1.399 | 0.737 | -19.8 | 5935.3 KB |
| `T14` | `T14_A-MaiAnh-BacNu_C-QuangSon-TrungNam.wav` | `hotline` | 5 | 184 | Mai Anh (`bac/f`) | Quang Sơn (`trung/m`) | `False` (clean) | 52.55s (`00:53`) | 69.90s | 1.330 | 0.807 | -20.1 | 4927.0 KB |
| `T15` | `T15_A-MaiAnh-BacNu_C-MinhTriet-NamNam.wav` | `hotline` | 5 | 179 | Mai Anh (`bac/f`) | Minh Triết (`nam/m`) | `True` (clean) | 48.95s (`00:49`) | 62.56s | 1.278 | 0.844 | -20.1 | 4589.4 KB |
| `T16` | `T16_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `hotline` | 5 | 188 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 50.70s (`00:51`) | 60.92s | 1.201 | 0.990 | -20.4 | 4753.3 KB |
| `T17` | `T17_A-MaiAnh-BacNu_C-QuangSon-TrungNam.wav` | `hotline` | 5 | 167 | Mai Anh (`bac/f`) | Quang Sơn (`trung/m`) | `False` (clean) | 47.04s (`00:47`) | 60.50s | 1.286 | 0.761 | -20.2 | 4410.2 KB |
| `T18` | `T18_A-MaiAnh-BacNu_C-MinhTriet-NamNam.wav` | `hotline` | 5 | 154 | Mai Anh (`bac/f`) | Minh Triết (`nam/m`) | `True` (clean) | 41.58s (`00:42`) | 48.21s | 1.159 | 0.838 | -19.9 | 3898.4 KB |
| `T19` | `T19_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `hotline` | 7 | 311 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 83.88s (`01:24`) | 108.56s | 1.294 | 0.954 | -20.0 | 7863.7 KB |
| `T20` | `T20_A-MaiAnh-BacNu_C-NgocTran-TrungNu.wav` | `hotline` | 5 | 315 | Mai Anh (`bac/f`) | Ngọc Trân (`trung/f`) | `False` (clean) | 85.92s (`01:26`) | 117.67s | 1.369 | 0.782 | -19.9 | 8055.6 KB |
| `T21` | `T21_A-MaiAnh-BacNu_C-MinhTriet-NamNam.wav` | `hotline` | 5 | 153 | Mai Anh (`bac/f`) | Minh Triết (`nam/m`) | `True` (clean) | 43.03s (`00:43`) | 55.15s | 1.282 | 0.975 | -19.8 | 4034.1 KB |
| `T22` | `T22_A-MaiAnh-BacNu_C-ThuyDung-NamNu.wav` | `hotline` | 5 | 137 | Mai Anh (`bac/f`) | Thùy Dung (`nam/f`) | `False` (clean) | 36.96s (`00:37`) | 46.01s | 1.245 | 0.990 | -20.7 | 3465.1 KB |
| `T23` | `T23_A-MaiAnh-BacNu_C-MinhTriet-NamNam.wav` | `hotline` | 7 | 284 | Mai Anh (`bac/f`) | Minh Triết (`nam/m`) | `False` (clean) | 78.45s (`01:18`) | 104.87s | 1.337 | 0.990 | -20.8 | 7354.5 KB |
| `T24` | `T24_A-MaiAnh-BacNu_C-MinhTriet-NamNam.wav` | `hotline` | 5 | 278 | Mai Anh (`bac/f`) | Minh Triết (`nam/m`) | `True` (clean) | 74.15s (`01:14`) | 96.50s | 1.302 | 0.990 | -20.0 | 6951.6 KB |
| `T25` | `T25_A-MaiAnh-BacNu_C-NgocHuyen-BacNu.wav` | `hotline` | 7 | 251 | Mai Anh (`bac/f`) | Ngọc Huyền (`bac/f`) | `False` (clean) | 68.03s (`01:08`) | 89.57s | 1.317 | 0.852 | -19.9 | 6378.1 KB |
| `T26` | `T26_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `hotline` | 5 | 213 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 55.66s (`00:56`) | 76.61s | 1.377 | 0.809 | -20.0 | 5218.0 KB |
| `T27` | `T27_A-MaiAnh-BacNu_C-QuangSon-TrungNam.wav` | `hotline` | 5 | 205 | Mai Anh (`bac/f`) | Quang Sơn (`trung/m`) | `True` (clean) | 59.04s (`00:59`) | 83.40s | 1.413 | 0.990 | -20.2 | 5535.3 KB |
| `T28` | `T28_A-MaiAnh-BacNu_C-ThuyDung-NamNu.wav` | `zalo_oa` | 4 | 216 | Mai Anh (`bac/f`) | Thùy Dung (`nam/f`) | `False` (clean) | 55.45s (`00:55`) | 79.23s | 1.429 | 0.764 | -20.2 | 5198.7 KB |
| `T29` | `T29_A-MaiAnh-BacNu_C-ThuyDung-NamNu.wav` | `hotline` | 5 | 208 | Mai Anh (`bac/f`) | Thùy Dung (`nam/f`) | `False` (clean) | 53.70s (`00:54`) | 77.28s | 1.439 | 0.915 | -19.7 | 5034.0 KB |
| `T30` | `T30_A-MaiAnh-BacNu_C-NgocHuyen-BacNu.wav` | `hotline` | 7 | 459 | Mai Anh (`bac/f`) | Ngọc Huyền (`bac/f`) | `True` (clean) | 123.83s (`02:04`) | 170.80s | 1.379 | 0.844 | -19.8 | 11609.3 KB |
| `T31` | `T31_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `hotline` | 7 | 275 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 71.80s (`01:12`) | 87.58s | 1.220 | 0.990 | -20.7 | 6731.3 KB |
| `T32` | `T32_A-MaiAnh-BacNu_C-ThuyDung-NamNu.wav` | `zalo_oa` | 6 | 192 | Mai Anh (`bac/f`) | Thùy Dung (`nam/f`) | `False` (clean) | 54.78s (`00:55`) | 75.05s | 1.370 | 0.852 | -19.7 | 5135.9 KB |
| `T33` | `T33_A-MaiAnh-BacNu_C-NgocHuyen-BacNu.wav` | `hotline` | 7 | 220 | Mai Anh (`bac/f`) | Ngọc Huyền (`bac/f`) | `True` (clean) | 60.37s (`01:00`) | 75.55s | 1.251 | 0.874 | -20.0 | 5660.0 KB |
| `T34` | `T34_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `hotline` | 7 | 292 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 79.44s (`01:19`) | 103.76s | 1.306 | 0.910 | -19.9 | 7447.5 KB |
| `T35` | `T35_A-MaiAnh-BacNu_C-NgocTran-TrungNu.wav` | `hotline` | 7 | 243 | Mai Anh (`bac/f`) | Ngọc Trân (`trung/f`) | `False` (clean) | 69.92s (`01:10`) | 86.32s | 1.234 | 0.755 | -20.1 | 6555.2 KB |
| `T36` | `T36_A-MaiAnh-BacNu_C-QuangSon-TrungNam.wav` | `hotline` | 5 | 224 | Mai Anh (`bac/f`) | Quang Sơn (`trung/m`) | `True` (clean) | 61.86s (`01:02`) | 88.45s | 1.430 | 0.929 | -19.8 | 5799.7 KB |
| `T37` | `T37_A-MaiAnh-BacNu_C-QuangSon-TrungNam.wav` | `zalo_oa` | 4 | 271 | Mai Anh (`bac/f`) | Quang Sơn (`trung/m`) | `False` (clean) | 76.90s (`01:17`) | 109.82s | 1.428 | 0.850 | -19.9 | 7209.4 KB |
| `T38` | `T38_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `chat_fanpage` | 6 | 288 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 74.39s (`01:14`) | 102.87s | 1.383 | 0.884 | -19.8 | 6974.0 KB |
| `T39` | `T39_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `chat_fanpage` | 6 | 536 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 139.18s (`02:19`) | 189.74s | 1.363 | 0.794 | -19.9 | 13047.9 KB |
| `T40` | `T40_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `chat_fanpage` | 4 | 120 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 30.65s (`00:31`) | 37.13s | 1.211 | 0.990 | -22.2 | 2873.4 KB |
| `T41` | `T41_A-MaiAnh-BacNu_C-MinhTriet-NamNam.wav` | `hotline` | 7 | 350 | Mai Anh (`bac/f`) | Minh Triết (`nam/m`) | `False` (clean) | 90.86s (`01:31`) | 125.81s | 1.385 | 0.969 | -19.7 | 8518.6 KB |
| `T42` | `T42_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `chat_fanpage` | 4 | 218 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 55.68s (`00:56`) | 75.10s | 1.349 | 0.900 | -20.0 | 5220.0 KB |
| `T43` | `T43_A-MaiAnh-BacNu_C-ThuyDung-NamNu.wav` | `chat_fanpage` | 4 | 334 | Mai Anh (`bac/f`) | Thùy Dung (`nam/f`) | `False` (clean) | 85.04s (`01:25`) | 106.35s | 1.250 | 0.909 | -19.7 | 7972.7 KB |
| `T44` | `T44_A-MaiAnh-BacNu_C-HaiDang-BacNam.wav` | `hotline` | 5 | 146 | Mai Anh (`bac/f`) | Hải Đăng (`bac/m`) | `False` (clean) | 38.84s (`00:39`) | 50.44s | 1.299 | 0.769 | -19.9 | 3641.6 KB |
| `T45` | `T45_A-MaiAnh-BacNu_C-ThuyDung-NamNu.wav` | `hotline` | 5 | 161 | Mai Anh (`bac/f`) | Thùy Dung (`nam/f`) | `False` (clean) | 42.17s (`00:42`) | 37.92s | 0.899 | 0.704 | -20.4 | 3953.6 KB |

## 6. Ghi chú kỹ thuật

- **Chưa thêm nhiễu /boost:** Trong tập nguồn có 12 hội thoại mang cờ `noisy=true` dự kiến cho bước trộn nhiễu sau này, nhưng ở bộ audio hiện tại **tất cả 45/45 file đều là audio sạch nguyên bản**, chưa thêm nhiễu nền, chưa lọc dải tần điện thoại (300–3400 Hz) và chưa áp dụng boost âm lượng.
- Các mốc thời gian từng lượt thoại (`start`, `end`, `speaker`, `voice`) được lưu đầy đủ trong thư mục con `segments/` và file `manifest.json`.
