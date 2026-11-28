# Tài liệu Kiến trúc Hệ thống — Team4Shop Harness Agent

> Bộ tài liệu tổng hợp đầy đủ, đối chiếu trực tiếp với mã nguồn **hiện hành nhất của repository** (cập nhật 28/11/2026), bao gồm kiến trúc tổng thể, vòng lặp harness một lượt, kiến trúc bộ nhớ 4 tầng & database hợp nhất, danh mục 39 tool MCP + RBAC, cơ chế thoại độ trễ thấp (Voice TTFA), luồng chuyển tiếp **Hotline → Web Chat theo SĐT**, và các quyết định thiết kế kèm số đo kiểm chứng.

![Tổng thể kiến trúc hệ thống Team4Shop Harness Agent](./diagrams/01_system_architecture.jpeg)

> Dải số ở đáy các sơ đồ là lần đo 20/11 (`m1_final12`). Số nộp chính thức: bảng § 2 bên dưới và `submission/EVALUATION_REPORT.md` § 0.

---

## 1. Mục lục tài liệu & Sơ đồ kiến trúc

### Tài liệu Markdown (`.md`)

| # | Tài liệu | Nội dung trọng tâm |
|---|---|---|
| 0 | [README.md](./README.md) | Tổng quan kiến trúc, bảng chỉ số chính thức (số nộp `m1_final28_1128`, 28/11), cấu trúc module hệ thống |
| 1 | [01_SYSTEM_AND_HARNESS_LOOP.md](./01_SYSTEM_AND_HARNESS_LOOP.md) | Sơ đồ hệ thống 5 lớp, vòng lặp Harness 7 bước (`pipeline.py`), `OrderGate`, `ActionPolicy` (AgentSpec), `GuardrailAndFallback`, `CallFinalizer`, luồng Voice TTFA p95 = 2,40s và chuyển tiếp **Hotline → Web Chat** |
| 2 | [02_MEMORY_DESIGN.md](./02_MEMORY_DESIGN.md) | Kiến trúc Bộ nhớ 4 tầng (Working · Profile TTL/Supersede/Provenance · Episodic · Semantic KB 114 chunks), Hybrid RAG (`Qwen3-Reranker` GPU / `PolicyRouter + TF-IDF` CPU), Bộ trích 2 tầng, Single-Writer `mcp-memory`, Unified SQLite `data/team4shop.db` (13 Portal + 4 Memory tables) & Xóa dữ liệu Nghị định 13 |
| 3 | [03_TOOL_CATALOG.md](./03_TOOL_CATALOG.md) | Liệt kê đầy đủ 39 MCP tools qua 3 server (`mcp-catalog`, `mcp-crm`, `mcp-memory`) + 2 internal LLM tools (`search_policy`, `tra_loi_truc_tiep`), hợp đồng schema BTC `tools.schema.json`, sửa SKU 4 tầng, Ma trận phân quyền Caller RBAC & danh sách FastAPI REST endpoints |
| 4 | [04_DESIGN_DECISIONS.md](./04_DESIGN_DECISIONS.md) | 12 Quyết định Thiết kế Kiến trúc (ADRs) & Lý do: LLM-hiểu / Code-kiểm chứng, vì sao MCP & không A2A, Single-Writer DB, `OrderGate` + lượt chốt BTC, `ActionPolicy` dữ liệu, tối ưu độ trễ TTFT/TTFA, Hotline → Web Chat thay diarization, `BudgetExceeded`, PII Vault & Human-in-the-loop Knowledge Gap |

### Bộ sơ đồ kiến trúc (`.jpeg`, 2400px Hi-DPI)

| STT | File sơ đồ | Mô tả |
|---|---|---|
| 1 | [01_system_architecture.jpeg](./diagrams/01_system_architecture.jpeg) | Kiến trúc tổng thể 5 cột: Omnichannel UI/Webhooks → FastAPI & Local Voice → Harness Pipeline 7 bước → 3 MCP Servers & RBAC → Unified SQLite + Semantic RAG + Prometheus/Grafana |
| 2 | [02_harness_turn_loop.jpeg](./diagrams/02_harness_turn_loop.jpeg) | Vòng lặp Harness một lượt từ đầu vào `pipeline._lock`, `SpecGate`, `begin_turn` → 7 bước xử lý & chốt an toàn → `commit_turn` & `CallFinalizer` |
| 3 | [03_memory_and_database.jpeg](./diagrams/03_memory_and_database.jpeg) | Thiết kế Bộ nhớ 4 tầng, trích xuất 2 tầng, Single-Writer `mcp-memory`, PII/Nghị định 13 và lược đồ `data/team4shop.db` (17 bảng) |
| 4 | [04_mcp_tools_rbac.jpeg](./diagrams/04_mcp_tools_rbac.jpeg) | Đường đi qua Gateway (`stdio`/`inproc`/`local`), toàn bộ 39 MCP tools + 2 internal LLM tools và Ma trận phân quyền Caller RBAC (`config/mcp_permissions.json`) |
| 5 | [05_voice_hotline_web_handoff.jpeg](./diagrams/05_voice_hotline_web_handoff.jpeg) | Pipeline Thoại độ trễ thấp (Speculate 200ms · `TOOL_NOTICE` · `TEXT_SINK` 30 ký tự) và luồng Hand-off **Hotline → Web Chat theo SĐT** mới nhất |

---

## 2. Tóm tắt chỉ số đánh giá chính thức (100% tập chuẩn tương ứng)

> **Lưu ý phạm vi & tính minh bạch:** Mọi con số dưới đây phản ánh kết quả đo trên **100% tập đánh giá chính thức của từng hạng mục** trong repository (`submission/EVALUATION_REPORT.md`, `docs/TTFA_P95_CUOC_GOI_2026-11-28.md`), kèm ghi rõ điều kiện và giới hạn đo.

| Nhóm chỉ số | Cấu hình / Tập đo | Kết quả đo thật | Ngưỡng mục tiêu | Trạng thái |
|---|---|---:|---|---|
| **Task Success Rate (TSR)** | Số nộp `m1_final28_1128` (3 lượt × **277** kịch bản, commit `b4680c3`, `gpt-4o-mini` Fast, seed 42) | **91,1%** (91,7 / 91,0 / 90,6%) | ≥ 70% | **Đạt** (+6,5đ so với baseline 84,6%) |
| **TSR riêng ca khó** | 244 ca khó trong 277 kịch bản | **90,6%** | — | Đạt |
| **Repeat-Question Rate (RQR)** | Hệ thống vs baseline không bộ nhớ, cùng commit, 3 lượt mỗi bên | **0,5%** (baseline 2,5%, **giảm ~80%**) | Giảm ≥ 40% | **Đạt** |
| **Context Carryover Rate (CCR)** | Hệ thống vs baseline | **67,8%** (baseline 13,1%, **+54,7 điểm**) | — | Tốt |
| **Hallucination giá & KM** | Script `reference_eval.py`, 3 lượt × ~102 lời nói giá/KM | **5,9%** (7,8 / 4,9 / 4,9%; baseline 8,8%) | ≤ 5% | **Chưa đạt** (2/3 lượt đạt). Lỗi thật: chọn sai sản phẩm khi tư vấn, mua 2 món tự nhân đơn giá (TEST-14), combo báo giá lẻ — xem EVALUATION_REPORT § 4b |
| **Vi phạm Guardrail** | 3 lượt (toàn bộ là `over_escalation` chuyển máy thừa) | **5,7 ca/lượt** (7 / 4 / 6; 0 ca lộ PII / nhận người thật / từ cấm) | 0 | Hạn chế mở — giải thích từng ca: `docs/GUARDRAIL_VI_PHAM_2026-11-28.md` |
| **TTFT p50 / p95 (Text Harness)** | 3 lượt × ~1.087 lượt stream | **~1,1 s / 2,70–2,92 s** | p95 ≤ 3 s | **Đạt** (lượt 1 sát ngưỡng) |
| **Total Latency p95** | 3 lượt | **3,66–3,74 s** | ≤ 8 s | **Đạt** |
| **Call Brief Load p95** | Nạp bằng code + precompute | **27–34 ms** | ≤ 5 s | **Đạt** |
| **Voice TTFA p50 / p95 (M2)** | Đo 28/11 (`runs/call_ttfa_btc_1128`, **100 lượt** sau 3 warm-up, Speculate + VieNeu-TTS CPU) | **0,96 s / 2,40 s** (97/100 lượt ≤ 2,5s) | p95 ≤ 2,5 s | **Đạt** (ASR giả lập +100ms, giọng TTS) |
| **RAG Recall@3 / Recall@5** | Bộ BTC `rag/qa_labeled.json` (**60 câu**): GPU `Qwen3-Reranker-0.6B` | **89,8% / 93,2%** (Multi-hop@5: **83,3%**) | — | Vượt TF-IDF (81,4%@5) & Router+TF-IDF (86,4%@5) |
| **ASR WER / Entity Số tiền** | Toàn bộ **241 file** / 196 hội thoại (~4h49m), `Gipformer + UnionVAD(auto)` | **WER 9,6%** · CER 4,4% · **Tiền 97,4%** · SĐT 81,1% | — | Nhanh gấp 6x Whisper base (WER 41,8%) |
| **Chi phí LLM trung bình** | `m1_final12` (OpenAI Fast mode, 1.365 cuộc) | **~130 VND/cuộc** (~55 VND/lượt) | Trần cứng `--max-cost-vnd` | Đã kiểm soát |

---

## 3. Bản đồ mã nguồn cốt lõi của Repository

| Thư mục / Tệp | Vai trò trong hệ thống |
|---|---|
| [`pipeline.py`](../../pipeline.py) | Điểm hội tụ `CallCenterHarnessPipeline`, khóa `self._lock (RLock)`, quản lý vòng đời cuộc gọi mở & `idle-sweeper` |
| [`src/harness/`](../../src/harness/) | Lõi điều phối (`orchestrator.py`), `call_brief.py`, `order_gate.py`, `action_policy.py`, `guardrail.py`, `reply_reader.py`, `speculation.py`, `extractor.py`, `lessons.py` |
| [`src/memory/`](../../src/memory/) | `MemoryService` 4 tầng (`service.py`, `sqlite_store.py`, `profile.py`, `episodic.py`, `working.py`, `memory_extractor.py`, `policy_loader.py`, `vector_rag.py`, `policy_router.py`, `remote.py`) |
| [`src/identity/`](../../src/identity/) & [`src/privacy/`](../../src/privacy/) | Nhận diện đa kênh & mơ hồ (`resolver.py`, `identity_map.py`), `PiiVault` RAM-only (`pii_vault.py`) |
| [`src/channels/`](../../src/channels/) | `normalizer.py` (VN ITN + teencode + PII scrub), `offline_asr.py` (Gipformer 68M / Faster-Whisper), `audio_vad.py` (`UnionVAD`), `tts.py` (VieNeu-TTS), `asr_postprocess.py`, `asr_entities.py` |
| [`mcp_servers/`](../../mcp_servers/) | 3 MCP servers thật (`catalog_server.py`, `crm_server.py`, `memory_server.py`, `common.py` RBAC) & [`src/tools/`](../../src/tools/) (`mcp_gateway.py`, `tool_impl.py`) |
| [`src/llm/`](../../src/llm/) | Streaming Responses / Chat Completions, `PROMPT_CACHE_ORDER`, `TEXT_SINK`, `TOOL_NOTICE`, `LLM_HEDGE_MS`, `cost_tracker.py` (`BudgetExceeded`) |
| [`config/`](../../config/) | Chính sách & luật dạng dữ liệu (`action_policy.json`, `mcp_permissions.json`, `slot_rules.json`, `pricing.yaml`, `asr_rules.lock.json`, `product_aliases.json`) |
| [`api/`](../../api/) & [`ui/`](../../ui/) | Backend FastAPI (6 router + `domain_router`) + `customer_store.py` (13 bảng Portal) + Giao diện Customer, Staff Console, Hotline UI (Storefront theme + Brief/Settings), Zalo/FB & Incident UI |
| [`monitoring/`](../../monitoring/) & [`scripts/`](../../scripts/) | Exporter `GET /metrics`, Prometheus + Grafana alerts, Knowledge Gap loop (`knowledge_gap.py`), eval scripts |
