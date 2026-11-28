# BÁO CÁO MASTER BENCHMARK TOÀN DIỆN 12 MÔ HÌNH ASR (CPU LOCAL)

> **Thời gian thực hiện:** 2026-10-31  
> **Môi trường phần cứng:** CPU AMD Ryzen 7 7730U (8 nhân, 16 luồng) · 16 GB RAM · Không GPU rời  
> **Tổng thời lượng dữ liệu kiểm thử:** **429.5s (~7.16 phút)** gồm 2 nguồn dữ liệu độc lập:  
>   1. **Dữ liệu Video YouTube Công nghệ:** 270.89s (1228 từ, nhiều từ mượn tiếng Anh / code-switching).  
>   2. **Dữ liệu Cuộc gọi Telesale/CSKH BTC (D01–D04):** 158.61s (642 từ, giọng miền Bắc, Clean vs Tiếng ồn đường phố Noisy).  

---

## 1. BẢNG XẾP HẠNG MASTER TOÀN DIỆN (RANKING THEO COMBINED WER)

*Thứ hạng sắp xếp theo **Weighted WER trung bình** trên toàn bộ 1870 từ (YouTube 1228 từ + BTC 642 từ)*:

| Hạng | Mô hình ASR | Đợt | Params | Combined WER ↓ | YouTube WER ↓ | BTC WER ↓ | BTC Clean ↓ | BTC Noisy ↓ | Tốc độ CPU | RTF trung bình ↓ | RAM |
|:---:|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 🥇 | **Whisper Large v3 Turbo (OpenAI)** | Đợt 1 | 809M | **4.49%** | **2.36%** | **8.57%** | 8.75% | 8.02% | 2.0x | 0.508 | ~262 MB |
| 🥈 | **Whisper Turbo Telephony (jasong03)** | Đợt 2 | 809M | **4.60%** | **2.85%** | **7.94%** | 8.75% | **5.56%** | 1.9x | 0.539 | ~268 MB |
| 🥉 | **GIPformer 1.5 RNN-T** | Đợt 1 & 2 | 68.6M | **4.81%** | **3.09%** | **8.10%** | **7.71%** | 9.26% | **32.2x** | **0.031** | ~276 MB |
| 4 | **Cabin-ASR Vi-Zipformer R2** | Đợt 2 | ~75M | **5.40%** | **4.23%** | **7.63%** 🏆 | 8.12% | 6.17% | **43.1x** ⚡ | **0.023** | ~250 MB |
| 5 | **Qwen3-ASR 0.6B INT8** | Đợt 2 | 600M | **8.18%** | 4.97% | 14.33% | 14.79% | 12.96% | 2.9x | 0.349 | ~610 MB |
| 6 | **QUAN-Transcribe 1.0 (VieGem ONNX)** | Đợt 2 | 356M | **8.71%** | 7.57% | 10.90% | 10.42% | 12.35% | **17.0x** | **0.059** | ~330 MB |
| 7 | **Zipformer Noise Streaming** | Đợt 2 | 115M (enc) | **11.81%** | 8.79% | 17.60% | 19.17% | 12.96% | 9.2x | 0.108 | ~280 MB |
| 8 | **NVIDIA Parakeet CTC 0.6B VI** | Đợt 2 | 600M | **15.83%** | 14.41% | 18.54% | 17.50% | 21.60% | 6.8x | 0.147 | ~620 MB |
| 9 | **Faster-Whisper Small** | Đợt 1 | 244M | **17.38%** | 18.73% | 14.80% | 15.00% | 14.20% | 5.0x | 0.199 | ~271 MB |
| 10 | **PhoWhisper Small** | Đợt 1 | 242M | **20.64%** | 24.51% | 13.24% | 14.79% | 8.64% | 4.6x | 0.218 | ~268 MB |
| 11 | **Faster-Whisper Base** | Đợt 1 | 74M | **21.93%** | 18.73% | 28.04% | 26.88% | 31.48% | 14.4x | 0.069 | ~275 MB |
| 12 | **Dolphin Base CTC Multi-lang** | Đợt 2 | ~99M | **44.92%** | 34.12% | 65.58% | 59.58% | 83.33% | **46.4x** | **0.022** | ~260 MB |

---

## 2. CHI TIẾT TỪNG CUỘC GỌI TRÊN DỮ LIỆU BTC (D01 – D04)

Bộ dữ liệu chuẩn của BTC gồm 4 cuộc gọi đàm thoại thực tế:
- **D01 (46.95s, Clean):** Khách do dự hỏi chồng — Máy lọc không khí (186 từ).
- **D02 (39.52s, Noisy - Tiếng ồn còi xe đường phố):** Khách hỏi lại máy lọc không khí (162 từ).
- **D03 (38.17s, Clean):** Tư vấn máy lọc nước Karofi 9 lõi (157 từ).
- **D04 (33.97s, Clean):** Hỗ trợ đổi size giày thể thao bị chật (137 từ).

| Mô hình ASR | D01 WER (%) | D02 (Noisy) WER (%) | D03 WER (%) | D04 WER (%) | Tổng Thời gian (s) | RTF BTC |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| 🥇 **Cabin-ASR Vi-Zipformer R2** | 9.14% | 6.17% | 5.73% | 9.49% | **3.68s** | **0.023** |
| 🥈 **Whisper Turbo Telephony** | 10.75% | **5.56%** | 5.73% | 9.49% | 85.47s | 0.539 |
| 🥉 **GIPformer 1.5 RNN-T** | 8.60% | 9.26% | **4.46%** | 10.22% | **4.93s** | **0.031** |
| **Whisper Large v3 Turbo (OpenAI)** | 10.22% | 8.02% | 8.28% | **7.30%** | 80.53s | 0.508 |
| **QUAN-Transcribe 1.0 (VieGem)** | **8.06%** | 12.35% | 10.83% | 13.14% | 9.32s | 0.059 |
| **PhoWhisper Small** | 10.75% | 8.64% | 9.55% | 26.28% | 34.51s | 0.218 |
| **Qwen3-ASR 0.6B INT8** | 15.59% | 12.96% | 14.01% | 14.60% | 55.36s | 0.349 |
| **Faster-Whisper Small** | 14.52% | 14.20% | 14.65% | 16.06% | 31.50s | 0.199 |
| **Zipformer Noise Streaming** | 17.74% | 12.96% | 16.56% | 24.09% | 17.15s | 0.108 |
| **NVIDIA Parakeet CTC 0.6B VI** | 18.28% | 21.60% | 16.56% | 17.52% | 23.27s | 0.147 |
| **Faster-Whisper Base** | 29.03% | 31.48% | 22.29% | 29.20% | 11.00s | 0.069 |
| **Dolphin Base CTC Multi-lang** | 63.44% | 83.33% | 72.61% | 39.42% | 3.42s | 0.022 |

---

## 3. PHÂN TÍCH CHUYÊN SÂU & RÚT RA KẾT LUẬN QUAN TRỌNG

### 🏆 1. Nhà vô địch Cuộc gọi Telesale BTC: Cabin-ASR Vi-Zipformer R2
- Trên tập dữ liệu thực tế của Ban tổ chức, **`Cabin-ASR` đạt WER thấp nhất toàn bảng: 7.63%**, vượt qua cả Whisper Large!
- Xử lý toàn bộ 4 cuộc gọi (hơn 2.6 phút audio) chỉ mất **3.68 giây** trên CPU (đạt tốc độ **43.1x**, RTF = 0.023).
- Đây là sự lựa chọn số 1 tuyệt đối cho pipeline voicebot thời gian thực cần phản hồi dưới 100ms.

### 🎯 2. Đột phá của Whisper Turbo Telephony trong môi trường nhiễu
- Tại file **D02** (cuộc gọi có tiếng ồn còi xe, đường phố), bản **`Whisper Telephony (jasong03)`** đạt WER kỷ lục **5.56%** (ít lỗi nhất trong toàn bộ 12 mô hình). Việc được fine-tune chuyên biệt trên dữ liệu tổng đài thoại giúp nó lọc nhiễu âm thanh viễn thông cực kỳ ấn tượng.

### 🌟 3. Cân bằng hoàn hảo: GIPformer 1.5 RNN-T
- Giữ vững vị trí Top 3 chung cuộc với Combined WER **4.81%** (YouTube 3.09%, BTC 8.10%).
- Tốc độ xử lý cực nhanh (**32.2x thời gian thực**, RTF = 0.031) với dung lượng gọn nhẹ (~73 MB int8).
