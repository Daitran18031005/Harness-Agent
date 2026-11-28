# Harness Agent Call Center E-commerce — Sudo Code 2026, Vòng 1 (nhóm 04)

Agent telesale/CSKH tiếng Việt: nhớ khách qua nhiều cuộc gọi và nhiều kênh (hotline, Zalo OA, Fanpage), không hỏi lại điều khách đã nói, báo giá/khuyến mãi bằng số liệu tool thật, chỉ tạo đơn khi khách đồng ý rõ ràng.

## Hồ sơ nộp (4 tài liệu)

| Yêu cầu | Tài liệu |
|---|---|
| Mã nguồn: cài đặt, chạy, khởi tạo dữ liệu | file này |
| Dataset: cách sinh, phân bố, hạn chế, thông tin cá nhân | [DATASET.md](DATASET.md) |
| Kiến trúc: sơ đồ, vòng lặp harness, bộ nhớ, tools, quyết định thiết kế | [ARCHITECTURE.md](ARCHITECTURE.md) (hình trong `diagrams/`) |
| Báo cáo đánh giá: chỉ số, baseline, trước/sau, ≥ 10 ca sai | [EVALUATION_REPORT.md](EVALUATION_REPORT.md) |

Số nộp (28/11, commit `76ca674`, 1 lượt × 277 kịch bản): **TSR 91,7 %** (baseline 85,2 %) · **RQR 0,0 %** (3,2 %) · **HR giá & KM 1,0 %** (8,6 %) · TTFT p95 2,71 s · TTFA cuộc gọi p95 2,40 s. Chưa đạt: guardrail còn 4 ca chuyển máy thừa.

## 1. Cài đặt

```bash
conda create -n nlp_env python=3.12 && conda activate nlp_env
pip install -r requirements.txt
cp .env.example .env            # điền OPENAI_API_KEY; .env không có trong gói nộp
python -m unittest discover -s tests -t .     # bộ test offline, không gọi LLM
```

Model ASR (Gipformer, ≈ 73 MB) **không có trong git** — tải một lần vào `model_ASR/`:

```bash
# lệnh `hf` có sẵn từ huggingface_hub trong requirements.txt — KHÔNG `pip install -U huggingface_hub` (bản 2.x làm gãy transformers)
hf download g-group-ai-lab/gipformer1.5-68M-rnnt encoder.int8.onnx decoder.int8.onnx joiner.int8.onnx tokens.txt --local-dir model_ASR
# VAD Silero (số WER chính thức đo với VAD auto = Silero + năng lượng; thiếu file thì chỉ dùng VAD năng lượng)
curl -L -o model_ASR/silero_vad.onnx https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx
```

Thiếu model thì phần ASR tự rơi về faster-whisper (kém hơn rất nhiều, xem báo cáo ASR); phần chat/đánh giá kịch bản không cần ASR. Reranker Qwen3-0.6B tự bật khi có GPU + model trong cache HF; không có GPU thì dùng router LLM + TF-IDF.

## 2. Khởi tạo dữ liệu

- Catalog, chính sách, CRM, kịch bản, `mock_tools`: đọc thẳng từ `BTC-Data-Vong1-TEAMS/` (không cần bước nạp).
- DB demo: `python scripts/seed_demo_db.py` → `data/team4shop.db` (khách demo, tài khoản nhân viên, một cuộc gọi cũ ngày 15/10 để thấy bộ nhớ).
- Bộ đánh giá luôn dùng DB riêng tạm thời, không đụng DB demo.

## 3. Chạy

```bash
# Giao diện + API (chạy được cả khi không có khóa: nhánh rule-based tối giản)
python scripts/run_demo.py --reset          # http://127.0.0.1:8000/  ·  API: /docs

# Đánh giá theo lệnh chuẩn BTC (thay <dir> bằng thư mục kịch bản, kể cả bộ ẩn)
python run_eval.py --scenarios <dir> --config full --out full.jsonl
python run_eval.py --scenarios <dir> --config baseline_no_memory --out baseline.jsonl
python BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios <dir> --trace full.jsonl --baseline baseline.jsonl

# ASR trên bộ audio riêng: xuất hypotheses.json (định dạng BTC) rồi chấm WER/CER/Entity bằng script BTC
python scripts/export_hypotheses.py --backend gipformer --audio-dir <thư_mục_audio> --gt <ground_truth.json> --out-dir <asr_dir>
python BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios <dir> --trace full.jsonl --baseline baseline.jsonl --asr <asr_dir>
#   script tự chép ground_truth.json vào <asr_dir>; tên file audio = id hội thoại trong ground truth (D01.wav, …)

# Chấm lại số nộp từ trace có sẵn (không tốn LLM)
python BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios runs/m1_final28_1128/scen_277 \
  --trace runs/m1_final30_1128/full/full.jsonl --baseline runs/m1_final30_1128/baseline/baseline.jsonl
```

`--max-cost-vnd` là trần chi phí cứng (mặc định 20.000 VND, kiểm trước mỗi lần gọi API). Một lượt 277 kịch bản ≈ 60.000 VND mỗi cấu hình.
Docker (CPU, không reranker): `docker compose -f monitoring/docker-compose.yml up -d --build` → API `:8000`, Grafana `:3000`.

## 4. Cấu trúc mã

```
pipeline.py      một lượt: chuẩn hóa → nhận diện → Call Brief → điều phối (LLM + tool) → order gate → guardrail → trace
run_eval.py      bộ chạy đánh giá (full / baseline_no_memory)
src/channels/    chuẩn hóa lời khách, che PII, ASR
src/identity/    nhận diện khách đa kênh
src/harness/     orchestrator, Call Brief, order gate, action policy, guardrail, bộ đọc lời khách
src/memory/      bộ nhớ 4 tầng + truy hồi chính sách
mcp_servers/     3 MCP server: mcp-catalog, mcp-crm, mcp-memory
api/  ui/        FastAPI + giao diện web
config/          bảng luật (action_policy, slot_rules, mcp_permissions, pricing)
scripts/         seed DB, demo, Knowledge Gap Loop, đo TTFA, đóng gói
tests/           test offline
```

Đóng gói: `python scripts/package_submission.py` (loại `.env`, quét chuỗi giống khóa API, hủy gói nếu thấy).
