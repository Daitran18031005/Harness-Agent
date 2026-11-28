# MỤC LỤC TỔNG HỢP TOÀN BỘ BÁO CÁO DỰ ÁN (17 BÁO CÁO)

Thư mục này gom tập trung toàn bộ **17 báo cáo** đã được tạo xuyên suốt quá trình xây dựng dữ liệu, sinh audio/nhiễu và benchmark mô hình ASR & TTS.

---

## 1. Báo cáo Tổng hợp Bộ dữ liệu & Danh mục (2 báo cáo)
1. [BAO_CAO_BO_DU_LIEU.md](./BAO_CAO_BO_DU_LIEU.md) — Thống kê chi tiết 100% bộ dữ liệu, quy trình sinh, phân bố, hạn chế và cách xử lý thông tin.
2. [DATASETS_READY_CATALOG.md](./DATASETS_READY_CATALOG.md) — Danh mục các bộ dữ liệu ASR tiếng Việt đã tải và chuẩn bị cho benchmark.

## 2. Báo cáo Sinh Kịch bản Kiểm thử — Test Samples (4 báo cáo)
3. [HOUSEHOLD_MULTI_PARTY_TEST_SAMPLES.md](./HOUSEHOLD_MULTI_PARTY_TEST_SAMPLES.md) — Báo cáo 17 kịch bản hộ gia đình đa bên & đổi sản phẩm (`SAMPLE-H01..H15`, `R01..R02`).
4. [SECURITY_PRIVACY_PROBE_SAMPLES_REPORT.md](./SECURITY_PRIVACY_PROBE_SAMPLES_REPORT.md) — Báo cáo 30 kịch bản dò hỏi bảo mật, PII và lịch sử nội bộ.
5. [HOSTILE_AND_ESCALATION_TEST_SAMPLES_REPORT.md](./HOSTILE_AND_ESCALATION_TEST_SAMPLES_REPORT.md) — Báo cáo 100 kịch bản khách gay gắt, anti-bot, prompt injection & leo thang.
6. [OUT_OF_DOMAIN_TEST_SAMPLES_REPORT.md](./OUT_OF_DOMAIN_TEST_SAMPLES_REPORT.md) — Báo cáo 30 kịch bản ngoài phạm vi (OOD) và chit-chat.

## 3. Báo cáo Đánh giá GIPformer-1.5 trên Audio Hội thoại (3 báo cáo)
7. [GIPFORMER_117_EVALUATION_REPORT.md](./GIPFORMER_117_EVALUATION_REPORT.md) — Đánh giá 100% 117 file Household & Hostile (WER, CER, Entity Acc, RTF).
8. [GIPFORMER_OOD_EVALUATION_REPORT.md](./GIPFORMER_OOD_EVALUATION_REPORT.md) — Đánh giá 100% 30 file Out-of-Domain.
9. [GIPFORMER_NOISY_EVALUATION_REPORT.md](./GIPFORMER_NOISY_EVALUATION_REPORT.md) — Đánh giá đối chiếu cặp Clean vs Noisy trên 100% 42 file nhiễu chuẩn M2.

## 4. Báo cáo Benchmark Đa mô hình ASR & TTS trên CPU (6 báo cáo)
10. [BENCHMARK_REPORT_CPU_ASR.md](./BENCHMARK_REPORT_CPU_ASR.md) — Benchmark ASR Đợt 1 trên CPU.
11. [BENCHMARK_REPORT_CPU_ASR_BATCH2.md](./BENCHMARK_REPORT_CPU_ASR_BATCH2.md) — Benchmark ASR Đợt 2 trên CPU & audio YouTube.
12. [BENCHMARK_REPORT_CPU_ASR_MASTER.md](./BENCHMARK_REPORT_CPU_ASR_MASTER.md) — Tổng hợp Benchmark ASR Đợt 1 + Đợt 2.
13. [BENCHMARK_REPORT_CPU_ASR_EXPANDED.md](./BENCHMARK_REPORT_CPU_ASR_EXPANDED.md) — Benchmark ASR mở rộng (SenseVoice, Bilingual Zipformer, ViMedCSS, VietSuperSpeech, ViVoice).
14. [BENCHMARK_REPORT_CPU_ASR_MASTER_ALL.md](./BENCHMARK_REPORT_CPU_ASR_MASTER_ALL.md) — Benchmark toàn diện 12 mô hình ASR trên 18 bộ dữ liệu tiếng Việt.
15. [BENCHMARK_REPORT_CPU_TTS.md](./BENCHMARK_REPORT_CPU_TTS.md) — Benchmark tổng hợp 6 mô hình TTS tiếng Việt & Code-Switching trên CPU (13 cấu hình).

## 5. Báo cáo Sinh Audio TTS & Nhiễu DSP (2 báo cáo)
16. [AUDIO_TTS_T01_T45_REPORT.md](./AUDIO_TTS_T01_T45_REPORT.md) — Thống kê sinh 45 audio hội thoại sạch `T01`–`T45` bằng VieNeu-TTS-v3-Turbo (INT8).
17. [AUDIO_NOISY_DSP_BOOST_REPORT.md](./AUDIO_NOISY_DSP_BOOST_REPORT.md) — Báo cáo mô phỏng nhiễu đường phố & sóng yếu DSP (`/boost`) trên `T01`–`T02`.

> Ghi chú: các báo cáo này được viết trên máy của thành viên khác, nơi audio và transcript nằm ở `dataset_tong_hop/` (~1,6 GB, không đưa vào git). Đường dẫn trong bài là đường dẫn trên máy đó, không phải file trong repo. Số đo ASR chính thức của bản nộp: `submission/EVALUATION_REPORT.md` § 10 (bộ 241 file, WER 9,6 %).
