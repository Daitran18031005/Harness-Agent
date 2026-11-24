# Kiểm README + demo trên bản clone sạch (24/11)

Cách làm: `git clone` repo cục bộ (commit `470259c`) ra thư mục tạm; dùng `nlp_env` có sẵn (không chạy `pip install` để khỏi tải gói từ mạng);
`OPENAI_API_KEY=` (trống, 0 VND) và `HF_HUB_OFFLINE=1`.

## Kết quả

| Bước | Kết quả | Bằng chứng |
|---|---|---|
| `requirements.txt` | 20/20 gói có trong `nlp_env` đúng phiên bản ghi | đọc `importlib.metadata`, không cài |
| `python run_eval.py --scenarios <public_sample> --config full --out full.jsonl` | thoát 0, 39 lượt, 34 s, 0 VND | clone sạch |
| `… --config baseline_no_memory --out baseline.jsonl` | thoát 0, 39 lượt | clone sạch |
| `reference_eval.py --scenarios … --trace full.jsonl --baseline baseline.jsonl` | thoát 0, in bảng A.6 | (không khóa → nhánh rule-based, TSR 0 %: đúng như README nói) |
| `scripts/run_demo.py --reset` + 8 lượt của DEMO_SCRIPT qua REST | **Lượt 2 lỗi 500**: `MemoryServerError: memory.search: … Connection closed` — tiến trình con `mcp-memory` chết khi đang nạp trọng số Qwen (log: "Loading weights 44%"), mọi lượt sau 500 | `demo_server.txt` (scratchpad) |
| Như trên, `VECTOR_BACKEND=tfidf` | 8/8 lượt HTTP 200, không lỗi | `demo_server2.txt` |

Lúc demo lỗi, lượt đo `m1_final16` đang chạy song song và dùng cùng GPU (RTX 4060 8 GB, 6,8 GB đã dùng). **Chưa chứng minh** nguyên nhân là
tranh bộ nhớ GPU (không có stderr của tiến trình con); chỉ biết: có Qwen → chết, tfidf → không chết.

## Chỗ README (`submission/README.md`) sai hoặc thiếu

1. `conda activate nlp_env` — máy BTC không có env tên này; nên ghi "Python 3.12, tạo môi trường bất kỳ rồi `pip install -r requirements.txt`".
2. "900+ test offline" — hiện 1.201 test.
3. Khối "Trung thực về phạm vi" và dòng "Mặc định là cấu hình số nộp m1_final8" — số và tên lượt đo đã cũ (cập nhật ở bước D sau m1_final16).
4. "Không có OPENAI_API_KEY → … giao diện vẫn chạy" đúng, nhưng câu trả lời rule-based gần như không dùng được để demo (lượt 1: "hệ thống đang
   gián đoạn"; cuộc 2 không nhận ra khách) — nên ghi rõ demo cần khóa.
5. Không nói gì về việc `mcp-memory` có thể chết khi nạp reranker Qwen trên GPU đang bận → nên ghi cách tránh: `VECTOR_BACKEND=tfidf`
   (và nêu ở ARCHITECTURE mục rủi ro).
6. `/orders` được liệt kê như endpoint không tham số nhưng bắt buộc `session_id` (HTTP 422 khi thiếu).
7. Không kiểm được: `pip install` trên máy sạch (cần tải mạng), tải model ASR theo README gốc, demo có LLM (cần khóa: lần chạy thử 28/10 tốn 168 VND).

## Demo có LLM (24/11, sau m1_final16; bạn duyệt ~200 VND)

`scripts/run_demo.py --reset --max-cost-vnd 500` với `VECTOR_BACKEND=tfidf`, 8 lượt của DEMO_SCRIPT qua REST. Chi phí **137,86 VND** (`/metrics`).
Ghi lại: `runs/demo_llm_2026-11-24.txt`.
- Cuộc 2: chào tiếp nối đúng (chị Lan, 15/10, AirPure Y 5.200.000đ, quà, bảo hành 24 tháng), không hỏi lại; lên đơn **OD600001** (SKU-AP-Y,
  5.200.000đ, COD, `needs_confirmation_call` true) sau "Ok đúng rồi, đồng ý".
- **Lỗi demo:** lượt đầu "cuộc 1" API trả `call_2` và agent chào như khách cũ — khách Lan còn trong `data/demo.db` từ lần demo trước vì
  `--reset` chỉ xóa khách seed Hoa. **Đã sửa:** `--reset` xóa cả file DB demo (không bao giờ đụng DB production). Kiểm không LLM: Lan → `call_1`,
  Hoa (seed) → `call_2`. Chưa chạy lại cả demo có LLM sau bản sửa.
