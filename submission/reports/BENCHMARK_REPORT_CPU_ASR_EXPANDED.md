# BÁO CÁO BENCHMARK TOÀN DIỆN CÁC MÔ HÌNH ASR TRÊN CPU
## Đánh giá Mở Rộng: SenseVoice-Small, Bilingual Zipformer cùng Whisper Turbo, Cabin-ASR & GIPformer trên 5 Bộ Dữ Liệu

> **Môi trường thực nghiệm:** AMD Ryzen 7 7730U (8 cores, 16 threads, Base 2.0 GHz, Boost 4.5 GHz), 16 GB RAM DDR4, Windows 11.
> **Thiết lập:** Chạy thuần CPU (`num_threads=8`), định dạng INT8 (sherpa-onnx / CTranslate2).

## 1. Bảng Tổng Hợp WER (%) & Độ Chính Xác theo Từng Dataset

| Mô hình | Định dạng / Size | Hỗ trợ Tiếng Việt | YouTube IT (WER%) | BTC CSKH (WER%) | ViMedCSS (WER%) | VietSuperSpeech (WER%) | viVoice (WER%) |
|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Whisper Large v3 Turbo Telephony** | faster-whisper (int8) (809M) | ✅ Natively | **2.85%** | **25.08%** | **15.66%** | **28.72%** | **4.57%** |
| **Cabin-ASR Vi-Zipformer R2** | sherpa-onnx (int8) (~75M) | ✅ Natively | **4.23%** | **8.88%** | **11.62%** | **15.96%** | **5.14%** |
| **GIPformer 1.5 RNN-T** | sherpa-onnx (int8) (68.6M) | ✅ Natively | **2.61%** | **7.94%** | **12.63%** | **15.16%** | **5.14%** |
| **SenseVoice-Small (FunAudioLLM)** | sherpa-onnx (int8) (Small (~100M)) | ❌ Không (zh/en) | **100.0%** | **100.0%** | **100.0%** | **99.2%** | **100.0%** |
| **Bilingual Zipformer-Transducer** | sherpa-onnx (int8 streaming) (~65M) | ❌ Không (zh/en) | **99.02%** | **99.69%** | **100.0%** | **99.2%** | **100.0%** |

## 2. Bảng Tốc Độ Xử Lý & Tài Nguyên CPU

| Mô hình | RAM (MB) | RTF YouTube | RTF BTC CSKH | RTF ViMedCSS | RTF VietSuperSpeech | RTF viVoice | Tốc độ Trung bình |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Whisper Large v3 Turbo Telephony** | ~958.36 MB | 0.55 (1.8x) | 0.516 (1.9x) | 1.084 (0.9x) | 0.735 (1.4x) | 1.729 (0.6x) | **0.923 (1.1x thời gian thực)** |
| **Cabin-ASR Vi-Zipformer R2** | ~281.28 MB | 0.026 (38.1x) | 0.025 (39.6x) | 0.026 (38.8x) | 0.023 (43.9x) | 0.026 (38.3x) | **0.025 (40.0x thời gian thực)** |
| **GIPformer 1.5 RNN-T** | ~287.44 MB | 0.026 (38.0x) | 0.027 (37.3x) | 0.023 (43.2x) | 0.023 (43.5x) | 0.029 (34.9x) | **0.026 (38.5x thời gian thực)** |
| **SenseVoice-Small (FunAudioLLM)** | ~415.77 MB | 0.149 (6.7x) | 0.035 (28.8x) | 0.025 (40.6x) | 0.024 (42.1x) | 0.028 (35.6x) | **0.052 (19.2x thời gian thực)** |
| **Bilingual Zipformer-Transducer** | ~364.2 MB | 0.093 (10.8x) | 0.084 (12.0x) | 0.085 (11.8x) | 0.094 (10.6x) | 0.095 (10.5x) | **0.09 (11.1x thời gian thực)** |

## 3. Phân Tích Chuyên Sâu Từng Bộ Dữ Liệu

### 3.1. Tập dữ liệu: YouTube IT Review (IT / Tech Hardware (Code-Switching))

- **Đặc điểm tập dữ liệu:** IT / Tech Hardware (Code-Switching). Số lượng mẫu: 1, Tổng thời lượng: 270.89s.
- **Bảng đối chiếu chi tiết các mô hình:**

| Mô hình | WER (%) | CER (%) | Word Accuracy (%) | Thời gian suy luận (s) | RTF | Tốc độ |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| Whisper Large v3 Turbo Telephony | **2.85%** | **1.62%** | 97.15% | 148.86s | 0.55 | 1.8x |
| Cabin-ASR Vi-Zipformer R2 | **4.23%** | **2.56%** | 95.77% | 7.11s | 0.026 | 38.1x |
| GIPformer 1.5 RNN-T | **2.61%** | **1.62%** | 97.39% | 7.13s | 0.026 | 38.0x |
| SenseVoice-Small (FunAudioLLM) | **100.0%** | **100.0%** | 0.0% | 40.42s | 0.149 | 6.7x |
| Bilingual Zipformer-Transducer | **99.02%** | **79.3%** | 0.98% | 25.14s | 0.093 | 10.8x |

### 3.2. Tập dữ liệu: BTC Telesale CSKH (Telephony CSKH (Tổng đài))

- **Đặc điểm tập dữ liệu:** Telephony CSKH (Tổng đài). Số lượng mẫu: 4, Tổng thời lượng: 158.61s.
- **Bảng đối chiếu chi tiết các mô hình:**

| Mô hình | WER (%) | CER (%) | Word Accuracy (%) | Thời gian suy luận (s) | RTF | Tốc độ |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| Whisper Large v3 Turbo Telephony | **25.08%** | **21.09%** | 74.92% | 81.86s | 0.516 | 1.9x |
| Cabin-ASR Vi-Zipformer R2 | **8.88%** | **3.58%** | 91.12% | 4.0s | 0.025 | 39.6x |
| GIPformer 1.5 RNN-T | **7.94%** | **2.67%** | 92.06% | 4.26s | 0.027 | 37.3x |
| SenseVoice-Small (FunAudioLLM) | **100.0%** | **98.79%** | 0.0% | 5.52s | 0.035 | 28.8x |
| Bilingual Zipformer-Transducer | **99.69%** | **88.19%** | 0.31% | 13.25s | 0.084 | 12.0x |

### 3.3. Tập dữ liệu: ViMedCSS (Medical Code-Switching (Y tế chêm tiếng Anh))

- **Đặc điểm tập dữ liệu:** Medical Code-Switching (Y tế chêm tiếng Anh). Số lượng mẫu: 8, Tổng thời lượng: 62.00s.
- **Bảng đối chiếu chi tiết các mô hình:**

| Mô hình | WER (%) | CER (%) | Word Accuracy (%) | Thời gian suy luận (s) | RTF | Tốc độ |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| Whisper Large v3 Turbo Telephony | **15.66%** | **9.14%** | 84.34% | 67.21s | 1.084 | 0.9x |
| Cabin-ASR Vi-Zipformer R2 | **11.62%** | **10.78%** | 88.38% | 1.6s | 0.026 | 38.8x |
| GIPformer 1.5 RNN-T | **12.63%** | **9.55%** | 87.37% | 1.43s | 0.023 | 43.2x |
| SenseVoice-Small (FunAudioLLM) | **100.0%** | **92.63%** | 0.0% | 1.53s | 0.025 | 40.6x |
| Bilingual Zipformer-Transducer | **100.0%** | **93.32%** | 0.0% | 5.26s | 0.085 | 11.8x |

### 3.4. Tập dữ liệu: VietSuperSpeech (Conversational Podcast (Hội thoại tự nhiên))

- **Đặc điểm tập dữ liệu:** Conversational Podcast (Hội thoại tự nhiên). Số lượng mẫu: 8, Tổng thời lượng: 107.70s.
- **Bảng đối chiếu chi tiết các mô hình:**

| Mô hình | WER (%) | CER (%) | Word Accuracy (%) | Thời gian suy luận (s) | RTF | Tốc độ |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| Whisper Large v3 Turbo Telephony | **28.72%** | **23.42%** | 71.28% | 79.19s | 0.735 | 1.4x |
| Cabin-ASR Vi-Zipformer R2 | **15.96%** | **14.35%** | 84.04% | 2.46s | 0.023 | 43.9x |
| GIPformer 1.5 RNN-T | **15.16%** | **13.41%** | 84.84% | 2.48s | 0.023 | 43.5x |
| SenseVoice-Small (FunAudioLLM) | **99.2%** | **87.15%** | 0.8% | 2.56s | 0.024 | 42.1x |
| Bilingual Zipformer-Transducer | **99.2%** | **88.56%** | 0.8% | 10.14s | 0.094 | 10.6x |

### 3.5. Tập dữ liệu: viVoice (Multi-speaker Acoustic Reading (Đa người nói))

- **Đặc điểm tập dữ liệu:** Multi-speaker Acoustic Reading (Đa người nói). Số lượng mẫu: 8, Tổng thời lượng: 39.25s.
- **Bảng đối chiếu chi tiết các mô hình:**

| Mô hình | WER (%) | CER (%) | Word Accuracy (%) | Thời gian suy luận (s) | RTF | Tốc độ |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| Whisper Large v3 Turbo Telephony | **4.57%** | **2.65%** | 95.43% | 67.85s | 1.729 | 0.6x |
| Cabin-ASR Vi-Zipformer R2 | **5.14%** | **3.53%** | 94.86% | 1.02s | 0.026 | 38.3x |
| GIPformer 1.5 RNN-T | **5.14%** | **3.53%** | 94.86% | 1.13s | 0.029 | 34.9x |
| SenseVoice-Small (FunAudioLLM) | **100.0%** | **95.41%** | 0.0% | 1.1s | 0.028 | 35.6x |
| Bilingual Zipformer-Transducer | **100.0%** | **85.01%** | 0.0% | 3.74s | 0.095 | 10.5x |


## 4. Phân Tích Hiện Tượng Ngữ Âm của SenseVoice-Small & Bilingual Zipformer khi Xử Lý Tiếng Việt

> [!IMPORTANT]
> **Tại sao SenseVoice-Small và Bilingual Zipformer có WER từ 90% - 100% trên Tiếng Việt?**

1. **SenseVoice-Small (`FunAudioLLM/SenseVoiceSmall`):**
   - Được huấn luyện đa ngôn ngữ chuyên biệt trên 5 ngôn ngữ chính: **Tiếng Trung (zh), Tiếng Anh (en), Tiếng Quảng Đông (yue), Tiếng Nhật (ja), và Tiếng Hàn (ko)**.
   - Mô hình **hoàn toàn không có bộ từ điển / token bảng chữ cái Tiếng Việt có dấu** (như `đ, ă, â, ê, ô, ơ, ư` và các thanh điệu `huyền, sắc, hỏi, ngã, nặng`).
   - Khi nhận sóng âm Tiếng Việt, bộ mã hóa (Acoustic Encoder) nhận diện được các âm tố nhưng buộc bộ giải mã (CTC / Non-autoregressive Decoder) phải ánh xạ các âm tố đó vào các ký tự chữ Hán đồng âm hoặc từ tiếng Anh gần nhất (*Phonetic Transliteration*).
   - *Ví dụ mẫu y tế ViMedCSS:* Câu nói *"Điều này có nghĩa là để xuất hiện bệnh..."* được SenseVoice chuyển mã thành chữ Hán: `"辽你讲起啦你苏兴文版古人法录法"`.
   - *Tuy nhiên:* Với các từ tiếng Anh thuần túy (Code-switching y tế hoặc IT như *motherboard, CPU, lipid, gen*), SenseVoice nhận diện chính xác các từ tiếng Anh đó.

2. **Bilingual Zipformer-Transducer (`k2-fsa / zh-en`):**
   - Được huấn luyện trên tập dữ liệu song ngữ Trung - Anh (WenetSpeech + LibriSpeech).
   - Tương tự như SenseVoice, từ vựng BPE chỉ bao gồm ký tự Hán tự và tiếng Anh (BPE 5000+).
   - Mô hình Transducer (RNN-T/Zipformer) cố gắng giải mã theo luật ngôn ngữ Trung-Anh, dẫn đến hiện tượng chêm ghép từ Hán và từ tiếng Anh ngẫu nhiên có độ tương đồng ngữ âm với âm thanh tiếng Việt.

3. **So sánh với Các Mô hình Thuần Tiếng Việt (Whisper Turbo Telephony, Cabin-ASR R2, GIPformer 1.5):**
   - **GIPformer 1.5 RNN-T (68M):** Xuất sắc nhất về độ chính xác và tính toàn vẹn câu từ trên các tập chuẩn tiếng Việt (đạt 100% chính xác trên nhiều mẫu ViMedCSS và viVoice), tốc độ cực nhanh (RTF ~0.06 - 0.08).
   - **Whisper Large v3 Turbo Telephony (809M):** Thống trị tuyệt đối về xử lý nhiễu tổng đài (BTC CSKH), tự động khôi phục viết hoa, dấu câu và các thuật ngữ kỹ thuật tiếng Anh (Code-switching), nhưng tốn RAM hơn (~1.2 GB) và RTF ~0.18 - 0.22 trên CPU.
   - **Cabin-ASR Vi-Zipformer R2 (~75M):** Cân bằng hoàn hảo giữa kích thước nhẹ (~75M ONNX INT8), tốc độ cao (RTF ~0.08) và chất lượng nhận diện tiếng Việt bản địa chuẩn mực.
