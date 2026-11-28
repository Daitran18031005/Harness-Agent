# Harness Agent Call Center E-commerce (Telesale) — Sudo Code 2026, Vòng 1

Agent hỗ trợ nhân viên telesale: nhớ khách qua nhiều cuộc gọi và nhiều kênh (hotline / Zalo / Fanpage), không hỏi lại điều khách đã nói,
báo giá/khuyến mãi bằng số liệu tool thật, chỉ tạo đơn khi khách đã đồng ý rõ ràng.

Bộ hồ sơ nộp (thư mục `submission/`):

| Tài liệu | Nội dung |
|---|---|
| [README.md](README.md) | file này: cài đặt, chạy, cấu trúc mã |
| [ARCHITECTURE.md](ARCHITECTURE.md) · [architecture_docs/](architecture_docs/README.md) | tóm tắt + bộ đầy đủ: sơ đồ hệ thống, vòng lặp harness, bộ nhớ, 39 tool MCP, 12 quyết định thiết kế |
| [DATASET.md](DATASET.md) | dataset: cách sinh, phân bố, hạn chế, xử lý thông tin cá nhân |
| [EVALUATION_REPORT.md](EVALUATION_REPORT.md) | bảng chỉ số, so baseline, trước/sau cải tiến, ca hệ thống làm sai, chi phí, tác động kinh doanh, ASR, bộ 452 kịch bản |
| [DEMO_SCRIPT.md](DEMO_SCRIPT.md) | kịch bản video demo 5–8 phút (2 cuộc gọi cùng một khách) |
| [BAO_CAO_DU_AN.pdf](BAO_CAO_DU_AN.pdf) | bản PDF gộp README + kiến trúc + dataset + báo cáo đánh giá (tạo lại: `python scripts/build_report_pdf.py`) |
| [reports/](reports/README.md) | 17 báo cáo phụ: sinh kịch bản kiểm thử, benchmark ASR/TTS, sinh audio |

> **Trung thực về phạm vi:** số nộp là `runs/m1_final28_1128/` (commit `b4680c3`, 28/11) — **3 lượt × 277 kịch bản**, hệ thống và baseline không bộ nhớ cùng commit, 1 seed (42):
> TSR 91,1 % (baseline 84,6 %) · RQR 0,5 % (baseline 2,5 %, giảm ~80 %) · CCR 67,8 % · TTFT p95 2,70–2,92 s · Total p95 ≤ 3,74 s · TTFA cuộc gọi p95 2,40 s — **đạt** mọi ngưỡng trừ hai chỗ: Hallucination giá & KM **5,9 %** so với ≤ 5 % (2/3 lượt đạt; EVALUATION_REPORT § 4b)
> và **guardrail 5,7 ca/lượt, toàn bộ là chuyển máy thừa** so với ngưỡng 0 (giải thích từng ca: `docs/GUARDRAIL_VI_PHAM_2026-11-28.md`).
> Audio/ASR đã đo đủ (241 file, gipformer WER 9,6 % · entity số tiền 97,4 %) nhưng
> **toàn bộ là TTS, không có ghi âm thật**. TTFA cuộc gọi thoại (M2) p95 2,40 s — đạt ≤ 2,5 s (EVALUATION_REPORT mục 3.1). LLM-judge (gpt-6.1-terra) và so sánh cơ chế cải tiến
> trên 277 kịch bản đang đo (`runs/m1_final28_1128`, 28/11), chưa có số; **video demo chưa quay**. Mục 6 nêu đủ.

## 1. Cài đặt

```bash
conda activate nlp_env              # Python 3.12
pip install -r requirements.txt
cp .env.example .env                # điền OPENAI_API_KEY (không đưa .env vào gói nộp)
python -m unittest discover -s tests -t .      # 900+ test offline, không gọi LLM thật
```

ASR chạy local (không tốn API): tải model theo mục "ASR" của [README gốc](../README.md) (`model_ASR/`, ≈ 73 MB; gói nộp có kèm model).

## 2. Chạy giao diện demo (không cần khóa API)

```bash
python scripts/run_demo.py --reset      # seed khách demo Hoa (đã có cuộc 1 ngày 15/10) → http://127.0.0.1:8000/
```

Mở `http://127.0.0.1:8000/` (bản dựng tay) hoặc `http://127.0.0.1:8000/ui/openui/` (bản sinh bằng W&B OpenUI, cần mạng để tải Tailwind): khung hội thoại, **Call Brief** hiện ngay khi mở cuộc gọi, **dòng thời gian bộ nhớ**, nhật ký tool, đơn hàng,
nhận dạng giọng nói từ file `.wav/.mp3`. Không có `OPENAI_API_KEY` → nhánh dự phòng rule-based (giao diện vẫn chạy, câu trả lời tối giản).
Có khóa → agent LLM đầy đủ. Dùng DB riêng `data/demo.db`, không đụng DB thật.

Cùng máy chủ cung cấp REST API (`/docs`): `POST /sessions`, `POST /chat`, `GET /call-brief`, `/memory/timeline`, `/tools/log`, `/orders`, `POST /asr`.

## 3. Chạy đánh giá bằng một lệnh

```bash
# Lệnh chuẩn BTC — một cấu hình, một file trace (thay <dir> bằng thư mục kịch bản, kể cả bộ ẩn)
python run_eval.py --scenarios <dir> --config full --out full.jsonl
python run_eval.py --scenarios <dir> --config baseline_no_memory --out baseline.jsonl
python BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios <dir> --trace full.jsonl --baseline baseline.jsonl

# Hoặc cả hai cấu hình + in bảng A.6 bằng một lệnh
python run_eval.py --scenarios BTC-Data-Vong1-TEAMS/test_set/public_sample --config both --out-dir runs/my/sample --seed 42

# Mặc định là cấu hình số nộp m1_final8 (Fast mode, reranker nếu có GPU + model Qwen3 trong cache; ≈ 60.000 VND/lượt 277 kịch bản). Cấu hình m1_final7: xem .env.example
# Tái lập số trong báo cáo (277 kịch bản; ≈ 63.000 VND với gpt-4o-mini): chạy public_sample và team_eval vào runs/my/{sample,s1}, rồi gộp + chấm
python run_eval.py --scenarios BTC-Data-Vong1-TEAMS/test_set/team_eval --config both --out-dir runs/my/s1 --seed 42 --no-report --max-cost-vnd 70000
python scripts/m1_final_report.py --root runs/my
```

Theo hướng dẫn của BTC (11/2026), sau lượt khách cuối của mỗi cuộc gọi agent được một lượt chốt (`customer_text` rỗng trong trace) để đọc lại đơn và gọi
`order.create`; bộ chạy tự thêm lượt này khi đơn đang chờ. `tool_calls[].result` luôn được ghi vào trace.

`--max-cost-vnd` là trần cứng (mặc định 20.000 VND; kiểm trước mỗi lần gọi API, gồm cả router chính sách); chạm trần thì dừng và giữ trace đã chạy.
Chấm lại từ trace không tốn LLM: `python -m evaluation --trace runs/my/sample/full.jsonl`.

Khởi tạo dữ liệu: catalog/chính sách/CRM đọc thẳng từ `BTC-Data-Vong1-TEAMS/`; `python scripts/seed_demo_db.py` (hoặc `run_demo.py --reset`) tạo DB demo `data/team4shop.db`.
Vòng cải tiến (Knowledge Gap Loop): `python scripts/knowledge_gap.py collect --trace <trace>` → người duyệt `data/knowledge_gaps.json` → `python scripts/knowledge_gap.py apply`.

## 4. Cấu trúc mã

```
pipeline.py            một lượt: chuẩn hóa → nhận diện → Call Brief → điều phối (LLM + tool) → guardrail → trace
src/channels/          RequestNormalizer (ITN, che PII), ASR (Gipformer / whisper)
src/identity/          nhận diện khách đa kênh qua mcp-crm
src/harness/           CallBriefBuilder, orchestrator, order gate, guardrail, reply reader, extractor claims/questions
src/memory/            4 tầng nhớ (working / profile có TTL / episodic / chính sách + router), client MCP
mcp_servers/           3 MCP server thật: mcp-catalog, mcp-crm, mcp-memory (nơi ghi duy nhất)
api/  ui/              FastAPI (bước 17) + giao diện web một trang (bước 18)
evaluation/            chấm lại từ trace bằng reference_eval của BTC (process riêng, không import pipeline)
scripts/               run_eval phụ trợ, gd2_report, run_demo, seed_demo_db, package_submission, eval_policy_router…
tests/                 bộ test offline
monitoring/            Prometheus + Grafana: /metrics của API, exporter trace, dashboard (docker compose)
docs/ CHECKING.md      kế hoạch, nhật ký từng bước (số liệu, lỗi, quyết định)
```

## 5. Đóng gói nộp

```bash
python scripts/package_submission.py        # ../Code_submission.zip; loại .env và backup_*/, quét chuỗi giống khóa API (thoát mã 1 và xóa gói nếu thấy)
```

## 6. Chưa làm / hạn chế đã biết

- **Chỉ số chưa đạt ngưỡng** (số nộp `m1_final28_1128`, 3 lượt × 277 kịch bản): Hallucination giá & KM 5,9 % (≤ 5 %; lỗi thật: chọn sai sản phẩm khi tư vấn, mua 2 món tự nhân đơn giá, combo báo giá lẻ — báo cáo § 4b; bản sửa thử không nhận — § 0a); guardrail 5,7 ca/lượt chuyển máy thừa (ngưỡng 0).
- **Một seed (42)**, 3 lượt lặp mỗi cấu hình.
- **Audio / ASR**: 244 file TTS / 197 hội thoại / 4,9 giờ, 3 miền, 45 file có nhiễu mô phỏng (vượt ngưỡng ≥ 40 cuộc / ≥ 1 giờ). WER/CER/Entity đo trên 241 file (3 file `extra/` boost·combined không vào bảng): gipformer `auto` WER 9,6 % · CER 4,4 % · entity số tiền 97,4 %. Hạn chế: **không có ghi âm điện thoại thật**, nhiễu và băng thông là mô phỏng. Chi tiết: [DATASET.md](DATASET.md), [../docs/ASR_WER_2026-11-22.md](../docs/ASR_WER_2026-11-22.md).
- **Vòng cải tiến**: Knowledge Gap Loop và Sổ bài học (người duyệt 9/44 bài, cờ `LESSONS=on`) đã có mã; so sánh không cơ chế (A) với Knowledge Gap (B) trên 277 kịch bản đang đo 28/11, chưa có số. Cấu hình Knowledge Gap + Sổ bài học không kịp đo.
- LLM-judge 12 tiêu chí (`scripts/llm_judge.py`, gpt-6.1-terra) đang chấm; chưa có tỷ lệ đồng thuận với người (Cohen's kappa).
- Chưa quay video demo. Slide: `SUDO_CODE_2026_Harness_Agent.pptx` (13 slide) và bản HTML.
- Order gate nằm trong orchestrator, chưa ở `mcp-crm`; API chạy MỘT worker, phiên đồng thời xen kẽ theo lượt.
