# Danh Mục Toàn Bộ Tập Dữ Liệu Benchmark ASR Đã Tải Về & Chuẩn Hóa

Toàn bộ các tập dữ liệu có trong danh sách bảng xếp hạng (Leaderboard Table) cùng các tập dữ liệu thực tế mở rộng đã được tải về máy cục bộ, chuẩn hóa thống nhất về định dạng âm thanh **16.000 Hz, Mono 1 kênh, 16-bit PCM WAV** và gán nhãn ground-truth chính xác kèm `manifest.json`.

---

## 1. Bảng Đối Chiếu Với Danh Sách Bảng Xếp Hạng (Image Table)

> [!NOTE]
> Mục **AVG** trên thanh tiêu đề của bảng xếp hạng trong ảnh là viết tắt của **Average** (Cột điểm số trung bình cộng / điểm bình quân của các mô hình), không phải tên một bộ dữ liệu.

| STT | Tên Trên Bảng Xếp Hạng | Thư Mục Cục Bộ | Nguồn Dữ Liệu Gốc | Số Mẫu | Tổng Thời Lượng | Miền Âm Thanh / Đặc Trưng |
| :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| **1** | **Common Voice** | `speech_data/benchmark_suite_all/common_voice` | Mozilla Common Voice (viet_cv13) | 8 | 35.0s | Giọng đọc đa dạng cộng đồng |
| **2** | **FLEURS\*** | `speech_data/benchmark_suite_all/fleurs` | `google/fleurs` (vi_vn) | 5 | 54.7s | Giọng đọc chuẩn bản ngữ đọc báo, tài liệu |
| **3** | **PhoAudiobook\*** | `speech_data/benchmark_suite_all/phoaudiobook` | `lengocquangLAB/phoaudiobook` | 5 | 55.3s | Giọng đọc sách nói truyền cảm, âm sắc phong phú |
| **-** | **AVG** | *(Cột Average của Leaderboard)* | *(Cột tính điểm trung bình)* | - | - | Cột điểm số trung bình trên bảng |
| **4** | **viVoice** | `speech_data/benchmark_suite_all/vivoice` | `vlinhd11/viVoice-v1-eval` | 8 | 39.2s | Giọng nói thực tế đa ngữ cảnh |
| **5** | **vlsp2023\*** | `speech_data/benchmark_suite_all/vlsp2023` | `vinhainsec/vlsp2023-vietnamese-asr` | 5 | 32.7s | Giọng đọc thi tài chuẩn cuộc thi VLSP 2023 |
| **6** | **ViMD** | `speech_data/benchmark_suite_all/vimd` | `nguyendv02/ViMD_Dataset` | 8 | 73.6s | Đa phương ngữ (Bắc - Trung - Nam, các tỉnh thành) |
| **7** | **LSVSC** | `speech_data/benchmark_suite_all/lsvsc` | `doof-ferb/LSVSC` | 5 | 25.3s | Bộ dữ liệu giọng nói tiếng Việt quy mô lớn |
| **8** | **FOSD** | `speech_data/benchmark_suite_all/fosd` | `ademax/fpt-vie-speech2text` | 8 | 29.5s | FPT Open Speech Dataset (giọng đọc câu lệnh) |
| **9** | **BUD500** | `speech_data/benchmark_suite_all/bud500` | `quocanh34/test_bud500` | 8 | 19.6s | Bản tin thời sự truyền hình & phát thanh |
| **10** | **GIGA-SPEECH** | `speech_data/benchmark_suite_all/gigaspeech` | `AudioLLMs/gigaspeech2-test` | 8 | 60.9s | GigaSpeech 2 tiếng Việt (YouTube tự nhiên) |
| **11** | **VietMed-L\*** | `speech_data/benchmark_suite_all/vietmed_l` | `leduckhai/VietMed` | 5 | 32.0s | Thu âm y tế, hội thoại bác sĩ - bệnh nhân |
| **12** | **Tech\*** | `speech_data/benchmark_suite_all/tech` | `g-group-ai-lab/vi-asr-tech-test` | 5 | 21.2s | Lĩnh vực Công nghệ thông tin, IT code-switching |
| **13** | **Edu\*** | `speech_data/benchmark_suite_all/edu` | `g-group-ai-lab/vi-asr-edu-test` | 5 | 22.4s | Lĩnh vực Giáo dục, giảng bài, tư vấn tuyển sinh |
| **14** | **Finance\*** | `speech_data/benchmark_suite_all/finance` | `g-group-ai-lab/vi-asr-finance-test` | 5 | 24.3s | Lĩnh vực Tài chính, ngân hàng, chứng khoán |
| **15** | **PubAdm** | `speech_data/benchmark_suite_all/pubadmin` | `g-group-ai-lab/vi-asr-pubadmin-test` | 5 | 18.7s | Lĩnh vực Hành chính công, thủ tục pháp lý |

---

## 2. Các Tập Dữ Liệu Mở Rộng Bổ Sung (Đã Chuẩn Hóa Cùng Thư Mục)

| STT | Tên Dataset | Thư Mục Cục Bộ | Nguồn Dữ Liệu | Số Mẫu | Thời Lượng | Đặc Trưng |
| :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| **16** | **ViMedCSS** | `speech_data/benchmark_suite_all/vimedcss` | `tensorxt/ViMedCSS` | 8 | 62.0s | Chuyên sâu thuật ngữ y tế + chêm tiếng Anh |
| **17** | **VietSuperSpeech**| `speech_data/benchmark_suite_all/vietsuperspeech` | `thanhnew2001/VietSuperSpeech` | 8 | 107.7s | Hội thoại Podcast tự nhiên tốc độ cao |
| **18** | **VIVOS** | `speech_data/benchmark_suite_all/vivos` | `HaniAI/vivos-vi-asr` (AILAB) | 5 | 20.3s | Corpus giọng đọc chuẩn học thuật VNUHCM |

---

## 3. Tổng Kết Tài Nguyên Sẵn Sàng

- **Tổng số tập dữ liệu:** 18 tập (15 tập trong bảng xếp hạng + 3 tập mở rộng).
- **Tổng số mẫu kiểm thử:** 118 file WAV 16kHz mono.
- **Tổng thời lượng âm thanh:** ~674.7 giây (~11.25 phút).
- **Cấu trúc lưu trữ đồng nhất:**
  Mỗi tập dữ liệu tại `speech_data/benchmark_suite_all/<tên_tập>/` đều chứa:
  - Thư mục con `wavs/` chứa các file âm thanh `.wav` (PCM 16-bit, 16000Hz).
  - File `manifest.json` chứa: `id`, `wav_path`, `full_wav_path`, `duration_sec`, `text` (ground-truth transcript), `domain`.
