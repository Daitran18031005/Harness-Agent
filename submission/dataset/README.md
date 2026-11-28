# Bộ dữ liệu nộp — 3 phần

Bản sao gọn để chấm/đọc; mã chạy đọc bản gốc trong `BTC-Data-Vong1-TEAMS/` (đường dẫn ghi ở từng phần). Cách sinh, phân bố, hạn chế và xử lý thông tin cá nhân: [../DATASET.md](../DATASET.md).

| Phần | Thư mục | Nội dung | Bản gốc mã dùng |
|---|---|---|---|
| 1. Kịch bản đánh giá | [`kich_ban_danh_gia/`](kich_ban_danh_gia/) | **277 kịch bản = 455 cuộc gọi/chat**: 7 mẫu BTC (`SAMPLE-*`) + 270 của nhóm (15 SC-GEN, 20 SC-TV, 15 SC-ULTRA, 220 TEST); 111 kịch bản đa phiên, 244 ca khó. Định dạng `test_set/public_sample` của BTC, chấm bằng `eval/reference_eval.py` | `BTC-Data-Vong1-TEAMS/test_set/{public_sample,team_eval}/` (+ danh sách id `runs/m1_final3/shard{1,2,3}.ids`) |
| 2. Transcripts | [`transcripts/`](transcripts/) | `ground_truth_team_transcripts.json`: transcript hai phía (lời khách + lời agent thật từ trace, chỉ cuộc đạt), sinh bằng `scripts/build_dialogs.py`; `ground_truth_team.json`: đáp án ASR (văn bản + thực thể tiền/SĐT/ngày) cho từng file audio | `BTC-Data-Vong1-TEAMS/asr/` |
| 3. Audio | [`audio/`](audio/) | `manifest.json`: danh sách 244 file audio (id, file, có nhiễu hay không, miền, giọng, thời lượng, số lượt, mã băm); `manifest_tts_generation.json`: tham số sinh TTS | file `.wav` ở `BTC-Data-Vong1-TEAMS/asr/{clean,noisy,extra}/` |

**Audio không nằm trong git** (≈ 1,3 GB): tải từ link Google Drive ghi trong tài liệu Word nộp kèm, giải nén vào `BTC-Data-Vong1-TEAMS/asr/`. Tạo lại từ transcript bằng TTS local (VieNeu-TTS, không gọi API): xem `BTC-Data-Vong1-TEAMS/asr/README_TTS.md` và `BTC-Data-Vong1-TEAMS/asr/make_audio.py`; nhiễu: `src/channels/audio_sim.py`. 4 file audio của BTC (D01–D04) có sẵn ở `BTC-Data-Vong1-TEAMS/asr/audio/`.

Toàn bộ khách hàng, SĐT, địa chỉ trong dữ liệu là **giả lập** (không có dữ liệu người thật); không có ghi âm người thật trong bộ nộp.
