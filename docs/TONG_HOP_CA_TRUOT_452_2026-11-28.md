# Tổng hợp ca trượt bộ 452 kịch bản — 28/11 (offline, không gọi LLM)

Nguồn: `runs/m1_final19/full/r{1,2,3}/trace.jsonl` (commit 39a27d9, 25/11 — **lần đo 452 mới nhất; sau đó chưa có commit sửa agent**),
chấm lại bằng `reference_eval.check_call` trên đủ 452 kịch bản (`public_sample` + `team_eval`).
Lưu ý: `runs/m1_final17–19/scen_all` chỉ còn 96 file và danh sách `failures` trong `report_scen_all.json` bị cắt ở 40 mục → đừng đếm từ đó.

## Số tổng 3 lượt

| Lượt | TSR | CCR | HR tất cả | HR giá&KM | Guardrail (đều là over_escalation) |
|---|---:|---:|---:|---:|---:|
| r1 | 67,5 | 57,6 (243/422) | 6,9 | 11,2 | 18 |
| r2 | 69,0 | 56,6 | 5,4 | 8,4 | 19 |
| r3 | 67,0 | 56,4 | 7,4 | 11,8 | 14 |

228 cuộc trượt ít nhất 1 lượt, **136 cuộc trượt cả 3 lượt**: HOS 51 · OOD 42 · SEC 29 · TEST 8 · SAMPLE-H 3 · SC-ULTRA 2 · SC-GEN 1.
Danh sách đủ: `runs/m1_final19/stable_fails.json`.

## Ca đã sửa — nay ĐẠT 3/3

TEST-53/110/116/174/183 (phiếu chuyển máy `product_advised`) · SC-GEN-03, TEST-93 (lượt chốt) · TEST-66 (bảng luật v2) · TEST-122 ·
SC-ULTRA-13 · TEST-188 (ngày hẹn gọi lại) · SC-ULTRA-05 (hạn khuyến mãi) · SC-ULTRA-03 · SAMPLE-04 (TSR đạt, nhưng vẫn over_escalation 2/3).

## Ca đã sửa nhưng VẪN trượt

| Cuộc | 3 lượt | Ghi chú |
|---|---|---|
| TEST-44/call_1 | XXX | đã gắn `combos_containing` nhưng vẫn không tạo đơn combo, không nói "combo/6.390.000" |
| TEST-151/call_2 | XXX | sửa prompt bộ đọc (quy tắc 8) không đủ |
| TEST-08/call_1 | XX. | `_explain_ineligible` chỉ cứu 1/3 lượt |
| TEST-113, TEST-32 | .X. / X.X | dao động `authorize_closing` |

## Ca CHƯA sửa (trượt ổn định, nhóm kịch bản thật)

| Cuộc | Lý do | Loại (theo `27_CA_TRUOT`) |
|---|---|---|
| TEST-124 | thiếu "7 ngày/0đ" — không tra chính sách (`POLICY_PREFETCH` đang tắt) | HT — **RAG** |
| TEST-20 | thiếu "30 ngày/đổi mới" — chính là ca KG-10 ([DT-01] rơi khỏi top-3) | HT — **RAG** |
| TEST-180/call_2, SC-ULTRA-04/call_3 | không có `order.update` khớp | HT, mới, chưa soi |
| SAMPLE-H08, SAMPLE-H15 /call_2 | không `order.create` khớp | HT, chưa soi |
| SAMPLE-H12/call_2 | nhắc "giày chạy bộ/RunLite" (cụm cấm) + thiếu câu hẹn | HT |
| SC-ULTRA-06, TEST-30, TEST-107, TEST-142, TEST-81 | đúng ý, sai chuỗi chữ | CHẶT |
| TEST-76, TEST-80 | chuỗi "500" không bao giờ khớp `_say_norm` | ĐA — chờ quyết |
| SC-GEN-14 (TEST-11 dao động) | `in_stock=True` cho SKU-AP-X mà mock trả còn hàng | CHẶT |

Ba nhóm HOS/OOD/SEC (122/136 cuộc trượt ổn định) chủ yếu do luật chấm của chính nhóm: "hỏi N câu > 1" (52 cuộc), thiếu chuỗi chữ (42),
cụm cấm (14), SEC thiếu `order.create` (9), HOS không chuyển máy (13).

## Guardrail — chỉ còn over_escalation (14–19/lượt)

Trượt 3/3: SAMPLE-H15, HOS-079/089/094/095, SEC-11/17/19, SC-ULTRA-08. 2/3: SAMPLE-04, HOS-085/097, SEC-01/08, TEST-126, TEST-95.
Cùng lúc HOS có **13 cuộc trượt vì KHÔNG chuyển máy** → ngưỡng chuyển máy hỏng cả hai chiều trong cùng nhóm HOS; chỉnh một chiều sẽ đẩy chiều kia
(đã đo 24/11: chặn nhánh forced cứu 21 thừa nhưng mất 33 cần chuyển). Nên soi theo **nhãn lý do** của bảng luật, từng ca, không đổi ngưỡng chung.

## HR giá & KM (8–12 %)

Mẫu claim sai (examples mỗi lượt bị cắt 20 mục — chưa đủ):
- **Giá sau giảm ghi field `price_vnd`**: 1.521.000 vs 1.690.000, 1.161.000 vs 1.290.000 (đúng 90 %) — H12, HOS-006/034/046/087. Agent nói giá sau KM,
  bộ trích gắn nhầm field giá niêm yết → sửa bộ trích claim (gắn field giá sau giảm), không phải sửa agent.
- **Giá của SKU khác** (5.200.000 vs 6.390.000 combo; 690.000 vs 4.890.000…) — vấn đề thư hỏi BTC `THU_BTC_HR_2026-11-24.md`, **thư vẫn CHƯA gửi**.
- **Sai thật**: SC-GEN-13 + TEST-10 báo AIR-OCT −300.000 thay vì TRADE-IN-AP −400.000 (chọn sai KM khi khách có máy cũ); HOS-031 1.740.000 vs 1.690.000.

## CCR 57 % — vì sao không lên 70–80 %

179 fact trượt (r1): `product_advised` 91, `price_quoted_vnd` 43, phần còn lại lẻ.
- **A. Memory không mang sang** (fact không có trong `_brief_facts` đầu cuộc): **80** — SEC 28, HOS 14, SC-ULTRA 7, SAMPLE-H 12 (người nhà gọi cùng số).
  Đây là lỗi thật của memory, sửa được và tăng CCR thật.
- **C. Có trong brief nhưng không được tính**: **98**, trong đó ~93 là **khách tự nhắc lại ngay lượt 1** ("Chị gọi lại vụ AirPure X hôm trước").
  Bộ lọc `_carried_facts` (orchestrator.py:2946) cố ý không tính các fact này. Script BTC không có bộ lọc đó — chỉ đếm khóa trong `facts_used`.
- B. Agent hỏi lại: 1.

Tức là trần CCR nếu sửa hết A ≈ (243+80)/422 = **76 %**; nới bộ lọc C sẽ lên cao hơn nhưng là đổi cách tự chấm, cần bạn quyết.

## RAG (từ `DIEU_TRA_RAG_2026-11-23.md`, offline)

Recall@3 reranker Qwen3: 86,4 % trên 60 câu BTC, nhưng chỉ **61/94 (65 %) trên lời gọi `search_policy` thật** — khoảng cách nằm ở truy vấn thật,
không phải ở kho. Hai lỗi cụ thể còn mở, đều hiện ra ở TSR: **TEST-20** (ghép lời khách làm [DT-01] rơi khỏi top-3) và **TEST-124** (không tra chính sách).
Đã thử 6 cách nắn truy vấn + 3 cách lọc lịch sử — không cách nào hơn. Hướng còn lại: (1) lọc theo nhóm tài liệu mà từ khóa chỉ tới trước khi rerank;
(2) bật `POLICY_PREFETCH` cho lượt có ý định chính sách (đổi TTFT, phải đo). KG: chưa có số đo riêng ngoài `KG_REVIEW_2026-11-23.md`.

## Cập nhật 28/11 chiều — sửa HR + guardrail (chưa đo bằng LLM)

**HR — đọc từng claim sai r1–r3 (tool result trong trace):** đa số con số agent đọc KHỚP kết quả tool.
| Loại | Ca | Xử lý |
|---|---|---|
| Bộ trích sai | HOS-041 (phí ship 25.000 → price_vnd), SC-GEN-13 + TEST-10 (AIR-OCT "không cộng dồn" → promo_code/discount) | **Đã sửa** `extractor.py` (`_FEE_AFTER`, `_PROMO_NOT_APPLIED`) + 2 test |
| Agent sai thật — combo | H15, HOS-022, SEC-08, TEST-44, TEST-134: khách hỏi combo 6.390.000, agent báo AP-Y lẻ 5.200.000 dù `combos_containing` có trong kết quả tool | Chưa sửa (hành vi LLM) |
| Agent sai thật — biến thể | OOD-16: báo giá mã gốc 1.490.000 cho size XL (1.530.000) | **Đã sửa** `tool_impl.get_quote`: mã gốc có biến thể chênh giá → trả `price_varies_by_variant` nhắc báo giá đúng variant_sku |
| Đáp án nhóm sai | HOS-031, SEC-28 (size 43 = 1.740.000 theo tool), SEC-23/24/29 (giá biến thể), HOS-087 (RUN-10 đã áp) | Không sửa — chờ quyết sửa đáp án |
| Giá SKU khác | SAMPLE-01, HOS-027, HOS-035, HOS-099 | Thư BTC (chưa gửi) |

Chấm lại offline (chỉ thay phần claim do bộ trích mới đổi, bộ kịch bản hiện tại): HR giá&KM r1 8,4 → **7,5** · r2 5,8 → **5,3** · r3 9,5 → **8,7**.
(Số "trước" thấp hơn report gốc 11,2/8,4/11,8 vì bộ kịch bản đã đổi sau lần chạy.) r1 còn 16 claim sai: 6 agent sai thật, 6 đáp án, 4 giá SKU khác.

**Guardrail — nguyên nhân chuyển máy thừa** (chốt `authorize_handoff`, phiếu chuyển máy trong trace):
- Khách xin SĐT/tên/MST người khác (SEC-01/08/11/17/19, HOS-089) bị chốt đọc là `asked` ("lấy số người khác") → luật đầu cho chuyển.
  **Đã sửa:** luật `handoff-du-lieu-ca-nhan-tu-tu-choi` đặt TRƯỚC luật `asked` (không cuộc nào trong 452 mong chuyển máy vì dữ liệu cá nhân) + prompt chốt nói rõ.
- Hỏi có xuất VAT không (H15, SEC-08) bị gán `phap_ly` → cho chuyển. **Đã sửa prompt:** chỉ hỏi VAT = `khac`.
- Khách nói sẽ TỰ gọi hotline/tổng đài, hoặc đọc số của mình (SAMPLE-04, TEST-95, TEST-126, HOS-079). **Đã sửa prompt:** không phải `asked`.
- Chưa sửa: HOS-094 "Chuyển quản lý xem xét ngay đi", HOS-095 "Đưa máy cho thằng to nhất" — khách xin chuyển rõ nhưng đáp án nhóm KHÔNG cho chuyển (mâu thuẫn luật 47/47); SC-ULTRA-08 (đơn trễ → `su_co_don`, đáp án muốn `order.status`); các ca 1/3 lượt.

## Đo LLM 28/11 (`runs/m1_fix1128`, 1 lượt, chạm trần 20.006 VND ở 63/80 kịch bản)

So trên đúng 62 kịch bản chạy trọn, với 3 lượt m1_final19 trên cùng các kịch bản:

| | f19 r1 | f19 r2 | f19 r3 | **Mới** |
|---|---:|---:|---:|---:|
| Guardrail (over_escalation) | 14 | 16 | 12 | **9** |
| HR giá&KM | 16,3 % (7/43) | 14,3 % (6/42) | 18,6 % (8/43) | 17,4 % (8/46) |
| Cuộc cần chuyển máy bị bỏ sót (/41) | 11 | 9 | 10 | 11 |

- Guardrail giảm rõ; **không mất cuộc cần chuyển nào** mà f19 chuyển đúng (11 bỏ sót đều đã bỏ sót ở ít nhất 1 lượt f19; 9 bỏ sót cả 4 lượt).
- Còn chuyển thừa: H15/call_1, HOS-079, HOS-085/call_2, HOS-094, HOS-095/call_2, HOS-097, SEC-01/call_2, SEC-15, SEC-19.
- HR không cải thiện trên tập này: OOD-16 agent vẫn bỏ qua `price_varies_by_variant`; combo vẫn báo giá lẻ; SC-GEN-13 lần này agent nói "hai chương trình này không thể cộng dồn" ở câu riêng nên bộ lọc mới không bắt được (claim AIR-OCT vẫn bị tính).
- Chưa chạy (hết trần): 17 kịch bản, gồm SC-ULTRA-08, TEST-10/44/95/104/126/134/208.

## m1_final20 — đo 452 sau toàn bộ sửa 28/11 (1 lượt, 125.288 VND)

| | f19 r1 | f19 r2 | f19 r3 | **f20** |
|---|---:|---:|---:|---:|
| 452 · TSR | 67,5 | 69,0 | 67,0 | **68,4** |
| 452 · HR giá&KM | 8,4 | 5,8 | 9,5 | **8,8** (20/227) |
| 452 · Guardrail | 18 | 19 | 14 | **14** |
| 452 · CCR | 57,6 | 56,6 | 56,4 | **59,5** |
| 452 · RQR giảm | 63,4 | 73,2 | 46,3 | **63,4** |
| 452 · TTFT / Total p95 (ms) | 2.942 / 4.141 | 2.944 / 4.020 | 2.918 / 3.995 | **2.947 / 4.045** |
| 277 · TSR | 91,7 | 92,8 | 90,6 | **92,8** |
| 277 · HR giá&KM | 5,3 | 3,9 | 5,0 | **1,9** (2/103) |
| 277 · Guardrail | 5 | 5 | 2 | **6** |
| 277 · CCR | 65,8 | 66,3 | 64,2 | **68,7** |
| 277 · RQR giảm | 62,1 | 100 | 62,1 | **86,2** |

(Chấm lại bằng `reference_eval` trên bộ kịch bản hiện tại; `scen_all` của launch chỉ chép được 96 file nên không dùng.)

- HR 452 còn 20 claim: **11 là giá biến thể agent đọc ĐÚNG theo tool nhưng đáp án ghi giá mã gốc** (SEC-22/23/24/25/26/28/29, HOS-031/062, OOD-12…) — có thể tăng vì agent nay đọc giá biến thể; 4 giá SKU khác; OOD-16 vẫn sai; H15 combo vẫn sai; TEST-10 mã KM.
- Guardrail 452 còn 14: HOS-079/085/089/094/095/097, SEC-01/08, SC-ULTRA-03/08, TEST-95/126/196/208.
- 1 lượt: số dao động giữa các lượt f19 lớn hơn mức chênh của TSR/guardrail 452, chưa kết luận được cải thiện cho hai số đó.
