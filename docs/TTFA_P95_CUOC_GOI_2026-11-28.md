# TTFA p95 ≤ 2,5 s cho cuộc gọi thoại — thay đổi 28/11 (chưa đo bằng LLM)

Mục tiêu: TTFA **nội dung** p95 ≤ 2,5 s (từ lúc VAD báo khách ngừng nói tới khi phát cụm có nội dung đầu tiên).
Mốc 28/11 (`runs/call_ttfa_1128`, 19 lượt): nội dung p50 3,2 s / p95 4,5 s; Agent p95 3,4 s; TTS cụm đầu p95 1,1 s.

## Số đếm offline (m1_final19, 3 lượt × 452, 6.017 lượt, không gọi LLM)

- TTFT > 2 s: 1.812 lượt (30 %). 90 % trong đó có **đúng 1 vòng LLM trước token đầu**: vòng 1 p50 1,35 s, vòng cuối tới token đầu p50 0,72 s / p95 1,05 s.
- Vòng 1 do: `search_policy` 446 · **vòng nhắc không gọi tool** 415 · `handoff.transfer` 245 · `get_quote` 115 · `order.update` 106.
- Prompt caching đã chạy (≈ 8,6k/10,2k token prompt được cache) → không còn việc ở mục này.

## Đã làm (chỉ đường `/api/call/*/turn_stream`; bộ chấm không bật `TEXT_SINK`/`TOOL_NOTICE` nên trace/điểm không đổi)

| Bước | Thay đổi | Tắt bằng |
|---|---|---|
| 3 | `src/llm/client.py`: `TEXT_SINK` nhận text của vòng trả lời **sau tool hoặc sau vòng nhắc** khi đang stream (vòng 1 không, vì còn có thể bị thay; vòng có tool_call thì ngừng). `api/call_routes.py`: pipeline chạy ở luồng riêng, cụm đầu đã khép và **an toàn** (`early_safe`: không số, giá, tồn kho, khuyến mãi, đơn, đổi trả, bảo hành, chuyển máy, mã nội bộ, token PII, tự nhận người thật) được đọc ngay. Câu cuối sau guardrail không bắt đầu bằng cụm đã đọc → đọc lại cả câu (`early_mismatch` trong sự kiện `agent`). | `CALL_EARLY_SPEECH=0` |
| 5 | Cụm đầu 45 → 30 ký tự; cache TTS (`lru_cache` 512 cụm); tổng hợp trước câu đệm + câu xác nhận lúc bắt đầu cuộc gọi. | `CALL_FIRST_CHUNK_MAX=45` |
| 1 | Đọc sớm được cả ở vòng sau vòng nhắc (415 lượt chậm thuộc loại này). | `CALL_EARLY_SPEECH=0` |
| 2 | `TOOL_NOTICE`: LLM chuyển sang gọi tool **chỉ đọc** (chính sách, giá, kho, catalog, trạng thái đơn) → nói câu xác nhận cố định ("Dạ để em kiểm tra giá cho mình ạ."). Tạo/sửa đơn, chuyển máy, hẹn gọi: không nói trước. Câu này không ghi vào hội thoại/trace. | `CALL_TOOL_ACK=0` |
| 4 | Không viết mã mới: hedged request (`LLM_HEDGE_MS`) đã có và an toàn (chỉ nhân bản trước gói đầu của vòng, tool chạy sau khi vòng đọc xong). | — |

Test: `tests/test_zz_call_early_speech.py` (cụm an toàn/rủi ro, cụm chưa khép, thử lại vòng stream, đọc lại khi guardrail thay câu, sink chỉ nhận vòng sau tool, câu xác nhận chỉ cho tool chỉ đọc). Toàn bộ `tests/` qua.

## Cờ chỉ bật cho server cuộc gọi (tiến trình riêng, launch của bộ chấm `unset` hết) — CẦN ĐO A/B

| Cờ | Lý do | Rủi ro đã biết |
|---|---|---|
| `POLICY_PREFETCH=on` | bỏ vòng `search_policy` (446/1.812 lượt chậm) | 17/11: chờ 0,3 s làm mọi lượt chậm ~0,28 s; để `POLICY_PREFETCH_WAIT_S=0` |
| `LLM_HEDGE_MS=1500` | cắt đuôi vòng LLM chậm do phía API | tốn thêm tiền prompt ở lượt bị nhân bản |

## Đo lại (gọi LLM thật — cần duyệt chi phí)

`scripts/measure_call_ttfa.py` nay đo `at_ms` (lúc cụm đầu sẵn sàng) thay vì cộng Agent + TTS, và tách `ack_ms` (câu xác nhận) với `content_ttfa_ms` (nội dung).
19 lượt chưa đủ để có p95 — cần bổ sung câu vào `CALLS` cho ≥ 60 lượt (~5.400 VND theo đơn giá 28/11).

## Giới hạn

- `LLM_WS` (Responses qua WebSocket) chưa đẩy text ra `TEXT_SINK` → bật cờ đó thì không đọc sớm.
- LLM viết text rồi mới gọi tool trong cùng một vòng (hiếm): phần text trước tool_call đã có thể bị đọc.
- Câu xác nhận có tính là "nội dung" theo BTC không: chưa rõ; báo riêng `ack_ms`.

## Kết quả đo 28/11 (đã duyệt, 64 lượt, 5.264,5 VND) — `runs/call_ttfa_1128b/result.json`

Cấu hình: mặc định của mã mới (đọc sớm + câu xác nhận + cụm 30 ký tự + cache TTS); `POLICY_PREFETCH`, `LLM_HEDGE_MS` **chưa bật**.

| Chỉ số | Trước (19 lượt) | Sau (64 lượt) |
|---|---:|---:|
| TTFA nội dung p50 | 3.245 ms | **2.530 ms** |
| TTFA nội dung p95 | 4.542 ms | **4.016 ms** — **chưa đạt 2,5 s** |
| Lượt nội dung ≤ 2,5 s | 5/19 | 31/64 |
| TTS cụm đầu p95 | 1.135 ms | 832 ms |
| Câu xác nhận (41 lượt) p50 / p95 | — | 1.183 / 1.697 ms |
| Âm thanh đầu (câu đệm 1,2 s) | 1.200 ms | 1.200 ms |

- Đọc sớm được 26/64 lượt (p95 3.207 ms); 38 lượt còn lại p95 4.145 ms — cụm đầu bị `early_safe` chặn (chứa "đổi", "phí", "chính sách đổi trả"…) hoặc câu do code/guardrail dựng.
- **1 lượt `early_mismatch` có nội dung trái nhau**: đã đọc "Dạ, em có một sản phẩm bình…" rồi câu cuối (sau `_no_basis_reply`) là "Dạ em chưa có tiêu chí nào để chọn sản phẩm…". Lỗi thật của cách đọc sớm: cụm "không số" vẫn có thể khẳng định điều lớp sau sửa.

## Sửa ca đọc sớm trái nội dung (28/11, sau lần đo trên; chưa đo lại)

1. **Chặn từ gốc** (`src/llm/client.py` `_overridden_by_code`): kết quả tool có `no_basis` (→ `_no_basis_reply` thay cả câu) hoặc `error`
   (gồm `order_gate_blocked`, `handoff_blocked`, tool lỗi) → vòng trả lời đó không đẩy text ra `TEXT_SINK`. Đúng ca lệch đã đo.
2. **Đường lui** (`api/call_routes.py` `remaining_after`): câu cuối vẫn không bắt đầu bằng cụm đã đọc (vd code nhận lượt chốt đơn) →
   nói "Dạ em xin nói lại cho rõ ạ." (TTS dựng sẵn) rồi đọc cả câu.

Không dùng danh sách cho phép (chỉ lời đáp lễ): 25/26 cụm đọc sớm ở lần đo là nửa câu có nội dung, danh sách cho phép gần như tắt hẳn đọc sớm.
Còn mở: cụm đầu bị cắt giữa câu ("Dạ, hiện tại shop chưa có") vẫn mang nửa ý; lớp code thay câu mà không lộ qua kết quả tool
(gate nhận lượt, guardrail thay câu) chỉ được đỡ bằng câu "nói lại". Test: `tests/test_zz_call_early_speech.py` (thêm ca no_basis); toàn bộ `tests/` qua.

## Đo lại sau sửa đọc sớm + bật `POLICY_PREFETCH=on`, `LLM_HEDGE_MS=1500` (28/11, đã duyệt, 64 lượt, 5.008,8 VND) — `runs/call_ttfa_1128c/result.json`

| Chỉ số | Lần b (không cờ) | Lần c (cờ + sửa) |
|---|---:|---:|
| TTFA nội dung p50 | 2.530 ms | 2.454 ms |
| TTFA nội dung p95 | 4.016 ms | **3.734 ms** — **chưa đạt 2,5 s** |
| Lượt ≤ 2,5 s | 31/64 | 32/64 |
| Agent p95 | 3.441 ms | 3.638 ms |
| Đọc sớm / lệch nội dung | 26 / 1 | 22 / **0** |
| Câu xác nhận p95 | 1.697 ms (41) | 1.582 ms (36) |

64 lượt: p95 ≈ lượt chậm thứ 4, nên chênh ~0,3 s nằm trong dao động; cờ không đổi được bản chất. Đuôi còn lại: câu về phí/đổi trả/lõi lọc
(cụm đầu bị chặn đọc sớm), chuyển máy, và lượt Agent > 3,5 s. Kết luận: với gpt-4o-mini và prompt hiện tại, TTFA **nội dung** p95 ≤ 2,5 s
chưa với tới; câu xác nhận (p95 1,6 s) thì đạt.

## Bước A — chạy trước lượt lúc khách vừa im (28/11, chưa đo bằng LLM)

Theo Speculative Interaction Agents (arXiv 2605.13360), Voice-Light (arXiv 2609.20995), 2610.07641. Trang gọi chốt câu sau 700 ms im
(`VAD.endSilenceMs`); mốc TTFA tính từ lúc chốt. Bước A dùng 500 ms đó:

- Trang gọi (`ui/channels/hotline/index.html`): im `VAD.specMs` = 200 ms → `POST /api/call/{id}/speculate` (âm thanh tới lúc đó);
  khách nói tiếp → `POST /speculate/abort`; chốt câu → `turn_stream` kèm `draft_id`.
- Server (`api/call_routes.py`): ASR + chạy cả lượt ngay ở luồng riêng dưới `SpecGate` (`src/harness/speculation.py`).
  **Chờ chốt** trước mọi tool không chỉ đọc (`src/tools/mcp_gateway.py` → `hold_if_speculative`, danh sách `READ_ONLY_TOOLS`) và
  trước `commit_turn` (`pipeline.py`). Hội thoại chỉ được lưu sau khi pipeline trả về, tức sau chốt.
- `turn_stream`: bản ASR cuối chỉ khác hoa/thường/dấu câu (`same_utterance`) → chốt bản nháp, đọc tiếp hàng đợi của nó; khác chữ → hủy, chạy lại.
- Hủy: vòng stream LLM dừng ngay (`SpeculationAborted`, BaseException), bộ nhớ `abort_turn`, RAM của pipeline/orchestrator/order_gate
  trả về bản chụp đầu lượt (`snapshot`/`restore`, chỉ dict/list/set). Quá 15 s không chốt → tự hủy.
- Tắt: `CALL_SPECULATE=0`. Đường chấm điểm/chat không có gate → không đổi.

Test: `tests/test_zz_call_speculate.py` (cổng, tool ghi chờ, chốt dùng bản nháp, hủy không để lại tin nhắn/lời khách trong RAM — kiểm ngược:
tắt `restore` thì test trượt, bản cuối khác chữ thì bỏ nháp). Toàn bộ `tests/` (1.275) qua.

Rủi ro chưa đo: số lần hủy trên giọng thật (khách ngập ngừng > 200 ms rồi nói tiếp) và tiền LLM của bản nháp bị hủy; bản nháp giữ khóa
pipeline tới lúc chốt/hủy. `scripts/measure_call_ttfa.py --speculate` giả định mọi bản nháp đều khớp (lạc quan).

## Đo bước A (28/11, đã duyệt, 64 lượt, 4.853,1 VND) — `runs/call_ttfa_1128d/result.json`

Cùng cờ lần c (`POLICY_PREFETCH=on`, `LLM_HEDGE_MS=1500`) + `--speculate` (bản nháp lúc im 200 ms, chốt sau 500 ms, mọi bản nháp đều khớp).

| Chỉ số | Lần c | Lần d (bước A) |
|---|---:|---:|
| TTFA nội dung p50 | 2.454 ms | **2.327 ms** |
| TTFA nội dung p95 | 3.734 ms | **3.665 ms** — **chưa đạt 2,5 s** |
| Lượt ≤ 2,5 s | 32/64 | **40/64** |
| Câu xác nhận p50 / p95 | — / 1.582 ms | **896 / 1.330 ms** |
| Bản nháp dùng được / chạy trước p50 | — | 64/64 · 507 ms |
| Lệch nội dung đọc sớm | 0 | 0 |

**Không tách sạch được tác dụng:** phía API chậm hơn hẳn ở lần d — vòng 1 p50 1.110 → 1.325 ms, token đầu vòng cuối 714 → 846 ms,
bộ đọc 790 → 893 ms; phần code trước LLM không đổi (69 → 71 ms), chụp trạng thái 0,1 ms. Tổng pipeline p50 2.258 → 2.759 ms (+0,5 s) ăn gần
hết 0,5 s chạy trước; so cặp cùng câu: Agent −88 ms, TTFA nội dung −165 ms (trung vị). Muốn kết luận phải đo **xen kẽ** bật/tắt trong cùng lần chạy.

## Đo xen kẽ bước A (28/11, đã duyệt, 64 lượt, 4.802,0 VND) — `runs/call_ttfa_1128e/result.json`

`--interleave`: lượt xen kẽ bật/tắt chạy trước trong cùng lần chạy (33 bật / 31 tắt), cùng cờ lần c/d.

- **Lợi thật trên từng lượt:** (tổng pipeline − thời gian tính từ lúc chốt câu) trung vị **471 ms** ở lượt bật (min 232, max 482) so với −37 ms
  ở lượt tắt → **bước A bớt ~0,5 s mỗi lượt**, đúng bằng khoảng 500 ms giữa mốc im 200 ms và mốc VAD 700 ms (không thể hơn khoảng đó).
- Từng phần pipeline hai nhóm như nhau (TTFT p50 2.039 / 1.966 ms, phần sau TTFT 702 / 664 ms) → chạy trước không làm pipeline chậm.
- p50/p95 theo nhóm (bật 2.707 / 4.459 ms, tắt 2.743 / 3.913 ms) **không so được**: hai nhóm là các câu khác nhau, 31–33 lượt/nhóm,
  p95 ≈ lượt chậm nhất. Cả lần chạy: nội dung p50 2.715 / p95 4.459 ms — API chậm hơn lần c.
- Ước tính (không đo): áp −0,5 s lên lần c (p95 3.734 ms) → ~3,2 s. **Bước A đúng như thiết kế nhưng một mình chưa đưa p95 nội dung về 2,5 s.**

## SỐ TTFA THEO ĐỊNH NGHĨA BTC (28/11, đã duyệt, 103 lượt, 7.629,1 VND) — `runs/call_ttfa_btc_1128/`

Định nghĩa (`BTC-Data-Vong1-TEAMS/eval/huong-dan-do-latency.md`): TTFA = **VAD end-of-speech → byte audio đầu tiên được phát**, đo tại
ranh giới backend, ≥ 100 lượt, bỏ 3 lượt đầu, p95 theo `reference_eval.py`, ghi `latency.ttfa_ms` vào trace.

Cách đo: `turn_stream` ghi `ttfa_ms` = từ lúc nhận request (trang gửi ngay khi VAD chốt) tới sự kiện audio đầu tiên backend phát
(câu xác nhận / cụm đọc sớm / cụm đầu câu trả lời, đã tổng hợp TTS xong); script cộng ASR 100 ms (Gipformer đo riêng, ASR bị thay bằng câu cố định),
ghép vào trace pipeline của chính lần đo (`result_trace.jsonl`), bỏ 3 lượt đầu, chấm bằng `reference_eval.latency`.
**Câu đệm 1,2 s do trình duyệt tự phát KHÔNG tính.** Cấu hình: bước A (chạy trước) + đọc sớm + câu xác nhận + cụm 30 ký tự + cache TTS,
`POLICY_PREFETCH=on`, `LLM_HEDGE_MS=1500`, gpt-4o-mini Fast mode, reranker Qwen3; máy: Intel 16 luồng, RTX 4060 Laptop; TTS VieNeu CPU.

| Chỉ số (`reference_eval.py`, 100 lượt sau warm-up) | p50 | p95 | Ngưỡng |
|---|---:|---:|---|
| **TTFA (BTC)** | **955 ms** | **2.404 ms** | p95 ≤ 2,5 s — **ĐẠT** |
| TTFT | 1.920 ms | 2.907 ms | (M1 ≤ 3 s) |
| Total | 2.409 ms | 3.586 ms | (M1 ≤ 8 s) |

- 97/100 lượt TTFA ≤ 2,5 s. Byte audio đầu là câu xác nhận ở 59 lượt, cụm đọc sớm 2, cụm đầu câu trả lời 39.
- Lượt chậm nhất: "CHO ANH GẶP NHÂN VIÊN" 3.265 ms, "SO VỚI QUẠT ĐỨNG SEN KÔ THÌ SAO" 2.996, "VẬY CHỊ ĐƯỢC ĐỔI MỚI KHÔNG" 2.870.
- Tham khảo (không phải chỉ số BTC): TTFA **nội dung** p50 2.059 / p95 3.185 ms.
- 1 lượt `early_mismatch`: đọc sớm "Dạ, chị muốn nói chuyện với" rồi guardrail thay bằng câu công khai là trợ lý AI → có câu "Dạ em xin nói lại cho rõ ạ."
- Biên an toàn mỏng (p95 2.404 vs 2.500 ms); lượt đo trước có lúc API chậm hơn ~20 %. ASR thật không đo trong lần này (giả định 100 ms).
