# Team4Shop Harness Agent — Call Center E-commerce (Sudo Code 2026, Vòng 1 · M1)

Agent telesale/CSKH bằng tiếng Việt: nhớ khách qua nhiều cuộc gọi và nhiều kênh (hotline, web, Zalo OA, Facebook), không hỏi lại điều khách đã nói, báo giá/khuyến mãi bằng số liệu tool thật, chỉ tạo đơn khi khách đồng ý rõ ràng. Lõi là một harness điều phối (`pipeline.py`) + 3 MCP server thật (catalog, CRM, bộ nhớ).

## Hồ sơ nộp (thư mục [`submission/`](submission/))

| Yêu cầu của BTC | Tài liệu |
|---|---|
| Mã nguồn + cài đặt, chạy, script khởi tạo dữ liệu | [submission/README.md](submission/README.md) |
| Dataset: cách sinh, phân bố, hạn chế, xử lý thông tin cá nhân | [submission/DATASET.md](submission/DATASET.md) · dữ liệu: `dataset/`, `BTC-Data-Vong1-TEAMS/test_set/team_eval/` |
| Tài liệu kiến trúc: sơ đồ, vòng lặp harness, bộ nhớ, tools, quyết định thiết kế | [submission/architecture_docs/](submission/architecture_docs/README.md) (tóm tắt: [ARCHITECTURE.md](submission/ARCHITECTURE.md)) |
| Báo cáo đánh giá: chỉ số, baseline, trước/sau cải tiến, ≥ 10 ca sai | [submission/EVALUATION_REPORT.md](submission/EVALUATION_REPORT.md) |
| Bản PDF gộp tất cả | [submission/BAO_CAO_DU_AN.pdf](submission/BAO_CAO_DU_AN.pdf) |

## Số nộp (28/11/2026 · 1 lượt × 277 kịch bản · commit `76ca674`, baseline cùng commit)

| Chỉ số | Hệ thống | Baseline không bộ nhớ | Ngưỡng |
|---|---:|---:|---|
| Task Success Rate | **91,7 %** | 85,2 % | ≥ 70 % — đạt |
| Repeat-Question Rate | **0,0 %** | 3,2 % | giảm ≥ 40 % — đạt |
| Context Carryover Rate | 66,7 % | 13,2 % | — |
| Hallucination giá & KM | **1,0 %** | 8,6 % | ≤ 5 % — đạt |
| TTFT p95 / Total p95 | 2,71 s / 3,62 s | — | ≤ 3 s / ≤ 8 s — đạt |
| TTFA cuộc gọi thoại p95 (M2) | 2,40 s | — | ≤ 2,5 s — đạt |

Chỉ 1 lượt (HR dao động giữa các lượt); số 3 lượt của bản ngay trước: TSR 91,1 %, HR 5,9 %. Chi tiết và giới hạn: [EVALUATION_REPORT § 0](submission/EVALUATION_REPORT.md).

## Chạy nhanh

```bash
conda create -n nlp_env python=3.12 && conda activate nlp_env
pip install -r requirements.txt
cp .env.example .env                 # điền OPENAI_API_KEY (demo giao diện chạy được cả khi không có khóa)
python scripts/run_demo.py --reset   # khởi tạo DB demo data/team4shop.db + mở http://127.0.0.1:8000/
```

Hoặc bằng Docker (bản CPU, không có reranker GPU): `docker compose -f monitoring/docker-compose.yml up -d --build` → API `:8000`, Grafana `:3000`.

Chạy đánh giá, tải model ASR, cấu trúc mã: [submission/README.md](submission/README.md). Nhật ký làm việc: [CHECKING.md](CHECKING.md). README cũ (11/11): [docs/README_CU_2026-11-11.md](docs/README_CU_2026-11-11.md).
