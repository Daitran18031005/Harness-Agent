# ASR trên Customer_human (giọng người thật) — 27/11

Bằng chứng: `runs/asr_human_1127b_spoken/` (report.json, human_entities.json/.md). Tái lập:
`python scripts/human_asr_eval.py build` → `python scripts/compare_asr.py --audio-dir BTC-Data-Vong1-TEAMS/asr/_none --backends gipformer:auto --gt BTC-Data-Vong1-TEAMS/asr/ground_truth_human_spoken.json --manifest BTC-Data-Vong1-TEAMS/asr/manifest_human.json --out runs/asr_human_1127b_spoken` → `python scripts/human_asr_eval.py analyze --run runs/asr_human_1127b_spoken`.

- 96 file, 962 s, gipformer(auto), CPU 2 luồng. WER (so `text`) 24,1 %, CER 14,6 %; bỏ file lệch dưới: 23,2 % (Bắc 23,3 · Trung 24,1 · Nam 22,6).
- Entity theo nhãn có sẵn trong ground_truth_team.json (32 nhãn trên lượt khách): 17 đúng (53,1 %); 6 lỗi nghe (bộ trích chạy trên lời nói chuẩn thì đúng); 9 do bộ trích/nhãn (chạy trên chính lời nói chuẩn cũng không ra — không phải lỗi ASR).
- Entity trích cùng bộ trích từ lời nói chuẩn so với từ ASR: 52,5 % (n = 120); sku 28/66 (tên hãng nghe sai: AirPure → "epu/ebu"), size_old 0/6 ("size" → "sai").
- So với text_written sau ITN: 3/96 file trùng khớp; khác nhiều nhất là trợ từ (nhé→nhá/nha, thêm "cái/ờ/à"), tên hãng, số nhỏ không được ITN ("6 → sáu").
- `South_male/id_T33_Luot_2`: nội dung là T23 lượt idx 2 ("shop báo giúp kiên giá lăn bánh về vũng tàu…"), thư mục South_male có T23_Luot_4/6 nhưng thiếu T23_Luot_2 → nhiều khả năng đặt nhầm tên (WER 155 %). Chưa đổi tên (thư mục chỉ đọc).
- North_female T33 (3 lượt): người đọc thêm/bớt vài chữ (đúng như nhóm xác nhận): "xanh", "đường", "chị"; ASR nghe sai tên "Joie Pact" → "chu bác".
