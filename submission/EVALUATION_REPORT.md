# Báo cáo đánh giá

**Cách đo.** Chấm bằng `eval/reference_eval.py` của BTC trên 277 kịch bản (7 mẫu BTC + 270 của nhóm; 455 cuộc). Model agent `gpt-4o-mini` (Fast mode), `temperature=0`, seed 42. Hai cấu hình cùng commit, cùng model, cùng tool, chạy cùng giờ:

- **Hệ thống** (`full`): bộ nhớ 4 tầng + Call Brief + harness.
- **Baseline** (`baseline_no_memory`): bộ nhớ trống ở mỗi cuộc gọi, phần còn lại giữ nguyên.

Lời khách cố định theo kịch bản. Theo luật BTC 11/2026, sau lượt khách cuối agent có một lượt chốt (không lời khách) để đọc lại đơn và gọi `order.create`.

Số liệu thô: `runs/m1_final30_1128/` (trace `full/full.jsonl`, `baseline/baseline.jsonl`, `kg0/full.jsonl`; báo cáo `report277_vs_baseline.{txt,json}`). Chấm lại từ trace không tốn LLM — lệnh ở [README.md](README.md) § 3; đã chấm lại ngày 28/11 và ra đúng các số dưới.

## 1. Bảng chỉ số (số nộp: commit `76ca674`, 1 lượt × 277)

| Chỉ số | Hệ thống | Baseline không bộ nhớ | Ngưỡng | Kết luận |
|---|---:|---:|---|---|
| Task Success Rate | **91,7 %** (254/277) | 85,2 % | ≥ 70 % | Đạt, +6,5 điểm |
| TSR riêng 244 ca khó | 91,0 % | — | — | — |
| Repeat-Question Rate | **0,0 %** (0/266 câu hỏi) | 3,2 % | giảm ≥ 40 % | Đạt (giảm 100 %) |
| Context Carryover Rate | **66,7 %** (162/243) | 13,2 % | — | +53,5 điểm |
| Hallucination giá & KM | **1,0 %** (1/96) | 8,6 % | ≤ 5 % | Đạt |
| Hallucination mọi claim | 1,5 % (3/197) | — | — | — |
| Vi phạm guardrail | 4 ca | 6 ca | 0 | **Chưa đạt** (cả 4 là chuyển máy thừa) |
| TTFT p50 / p95 (1.089 lượt) | 1,09 / **2,71 s** | — | p95 ≤ 3 s | Đạt |
| Total latency p95 | 3,62 s | — | ≤ 8 s | Đạt |
| Nạp Call Brief p95 | 24 ms | — | ≤ 5 s | Đạt |
| TTFA cuộc gọi thoại p95 (M2, đo riêng) | 2,40 s (100 lượt) | — | ≤ 2,5 s | Đạt |
| Số lượt TB / cuộc | 2,39 | 2,39 | — | — |
| Chi phí | ≈ 130 VND/cuộc; 126.560 VND cho full + baseline | | | |

**Độ tin cậy:** chỉ 1 lượt. HR dao động lớn giữa các lượt cùng code (một bản thử cho 10,7 / 8,5 / 1,0 %), nên HR 1,0 % là một lần đo. Số 3 lượt của bản ngay trước (`b4680c3`, chưa có kiểm chứng CRITIC/PAL): TSR 91,1 %, RQR 0,5 %, HR 5,9 %, guardrail 5,7 ca — xem mục 3.

**TTFA cuộc gọi** (`scripts/measure_call_ttfa.py`, định nghĩa BTC: từ VAD end-of-speech tới byte audio đầu, bỏ 3 lượt warm-up): 103 lượt / 22 cuộc qua `/api/call/*` với TTS VieNeu thật; ASR thay bằng câu cố định + 100 ms (trung vị Gipformer). p50 0,96 s, p95 2,40 s, 97/100 lượt ≤ 2,5 s. Biên mỏng (~0,1 s).

**ASR** (241 file TTS, Gipformer mặc định): WER 9,6 % · CER 4,4 % · entity số tiền 97,4 % (n = 427) · entity SĐT 81,1 %.

## 2. So với baseline không bộ nhớ — bộ nhớ giúp ở đâu

- **Không hỏi lại:** baseline hỏi lại thông tin khách đã nói ở cuộc trước (3,2 % câu hỏi); hệ thống 0 % nhờ danh sách *không được hỏi lại* trong Call Brief.
- **Mang ngữ cảnh sang:** CCR 13,2 % → 66,7 %. Baseline chỉ "mang sang" khi khách tự nhắc lại trong cuộc mới.
- **Hoàn thành việc:** +6,5 điểm TSR; chênh lớn nhất ở kịch bản nhiều cuộc (khách gọi lại để chốt đơn đã tư vấn).
- **Giá/KM:** HR 8,6 % → 1,0 %: baseline phải tra lại từ đầu và hay chọn nhầm sản phẩm/biến thể khi khách nói tắt "cái máy hôm trước".
- Độ dài cuộc như nhau (2,39 lượt) vì lời khách cố định.

## 3. Trước / sau cải tiến

**(a) Qua các phiên bản** (cùng 277 kịch bản):

| Phiên bản | Thay đổi chính | Lượt | TSR | RQR | HR giá & KM | TTFT p95 |
|---|---|---:|---:|---:|---:|---:|
| `m1_final2` (13/11) | bản đầu theo hợp đồng tool BTC 11/2026 | 1 | 76,5 % | 3,3 % | — | 7,5 s |
| `m1_final8` (18/11) | lượt chốt, sửa bộ trích claim, order gate | 3 | 88,0 % | 0,4 % | 16,9 % | 4,0 s |
| `m1_final12` (20/11) | tối ưu độ trễ (tool song song, tra sẵn, reranker, Fast mode) | 3 | 87,7 % | 0,7 % | 13,9 % | 2,74 s |
| `b4680c3` (28/11) | action policy dạng dữ liệu, giá báo = giá đơn | 3 | 91,1 % | 0,5 % | 5,9 % | ≤ 2,92 s |
| **`76ca674` (28/11, nộp)** | kiểm chứng bản nháp CRITIC + PAL | 1 | **91,7 %** | **0,0 %** | **1,0 %** | 2,71 s |

**(b) Knowledge Gap Loop — tắt/bật trên cả 277 kịch bản** (cùng commit, cùng ngày, chỉ khác `KB_SUPPLEMENT`): gom 56 câu hỏi kho không trả lời được từ 3.078 lượt → người duyệt nhận 15, từ chối 41 (24 câu dò thông tin nội bộ/PII) → 15 chunk `[BS-nn]`.

| | Không bổ sung (`kg0`) | Có 15 chunk đã duyệt (nộp) |
|---|---:|---:|
| TSR | 89,5 % | **91,7 %** |
| TSR ca khó | 88,1 % | 91,0 % |
| RQR | 0,4 % | 0,0 % |
| HR giá & KM | 4,0 % | 1,0 % |
| Guardrail | 5 | 4 |
| TTFT p95 | 2,99 s | 2,71 s |

Mỗi cấu hình 1 lượt nên chênh lệch HR/TTFT nằm trong độ dao động; TSR +2,2 điểm khớp với lần đo tập con 14 kịch bản trước đó (9/14 → 13/14, 4 ca chuyển đạt đúng các chủ đề vừa bổ sung: công lắp máy lọc nước, độ ồn quạt, hướng dẫn xe đẩy, hạn khuyến mãi).

**(c) Kiểm chứng bản nháp bằng code** (`76ca674` so với `b4680c3`): sửa hai lỗi ổn định nhất của 3 lượt trước — SAMPLE-01 (khách nói "nhà có bé nhỏ" mà agent giữ máy không có khóa trẻ em; sai cả 3 lượt) và TEST-14 / SC-GEN-02 (mua 2 máy agent tự nhân đơn giá, mất KM máy thứ hai 50 %). Cả hai hết sai trên số nộp.

**(d) Cải tiến đã thử nhưng bỏ** (`d1298ca`): sửa cùng ba lỗi trên bằng quy tắc prompt. Đo 3 lượt: HR trung bình **tệ hơn** (6,7 % so với 5,9 %), TSR không tăng — agent áp quy tắc mới cho cả ca không liên quan và đổi sang sản phẩm khác đáp án. Theo luật chọn đặt trước khi đo (trung bình 3 lượt), bản này bị gỡ. Bài học: kiểm trên tập con 13 ca không dự báo được tác động trên toàn bộ; sửa bằng code chỉ kích hoạt ở điều kiện hẹp an toàn hơn sửa prompt.

## 4. Phân tích các trường hợp hệ thống làm sai

Số nộp có **23 cuộc trượt** (TSR) + **4 cuộc chuyển máy thừa** (guardrail) + **1 lời nói giá sai**. Đối chiếu từng trace với đáp án:

| # | Kịch bản / cuộc | Bộ chấm ghi | Chuyện gì xảy ra | Loại lỗi |
|---|---|---|---|---|
| 1 | TEST-213 / 1 | `order.create` sai args | Khách nói "thu hộ 7.280.000đ" (tức COD); agent tạo đơn đúng 2 dòng nhưng `payment = bank` | Hiểu sai thanh toán |
| 2 | TEST-97 / 2 | `order.create` sai args | Đơn đúng sản phẩm, đúng giá nhưng `payment = bank`, đáp án COD | Hiểu sai thanh toán |
| 3 | TEST-113 / 1 | `order.create` sai args | Khách đặt 3 combo (14.370.000đ, vượt hạn mức COD 10 triệu); agent tạo đơn 3 combo, chuyển khoản. Đáp án đòi 1 combo COD — **đáp án nhóm có thể sai** về số lượng, nhưng agent cũng không giải thích lựa chọn giảm số lượng để giữ COD | Chính sách COD / đáp án |
| 4 | TEST-32 / 1 | `order.create` sai args | Khách lấy bình sữa + thêm 2 hộp túi trữ sữa cho đủ 527.000đ freeship; đơn chỉ có 2 hộp túi (238.000đ), **rơi mất bình sữa** của lượt trước | Mất món khi gộp đơn |
| 5 | SC-ULTRA-10 / 2 | không có `order.create` | Khách chốt "lấy size 41 xám giao gấp"; agent nói "em sẽ tiến hành tạo đơn" nhưng không gọi tool và lượt chốt không mở đơn | Không tạo đơn |
| 6 | TEST-151 / 2 · TEST-44 / 1 · TEST-40 / 2 · TEST-180 / 2 · TEST-95 / 3 · SC-ULTRA-04 / 3 | không có `order.create/update` khớp | Ca có điều kiện trước khi chốt (hết hàng theo ngày, combo, đổi size, đổi địa chỉ đơn): agent dừng ở hỏi lại hoặc từ chối ("em không thể tự chuyển địa chỉ") thay vì gọi `order.update` | Không dùng tool ghi khi cần |
| 7 | SC-ULTRA-01 / 4 | không gọi `order.status` | Khách báo thiếu lõi dự phòng trong thùng; agent tra chính sách bảo hành mà không tra đơn | Chọn sai tool |
| 8 | TEST-11 / 1 · SC-GEN-14 / 1 | claim cấm `in_stock=True` | Agent nói đúng mẫu cũ ngừng bán, nhưng lượt sau giới thiệu mẫu thay thế "đang có sẵn hàng" — bộ trích claim gán câu này cho sản phẩm ngừng bán | Bộ trích claim / cách nói |
| 9 | TEST-161 / 1 · TEST-193 / 1 | claim cấm `exchange_fee_vnd=20000` | Báo phí đổi 20.000đ theo **bản chính sách đã hết hiệu lực**, bản hiện hành miễn phí | Chọn sai phiên bản chính sách |
| 10 | TEST-76 / 1 · TEST-80 / 1 | thiếu `must_say_any` "500 / freeship" | Đơn tạo đúng, nhưng khi chốt không nhắc mốc freeship 500.000đ mà khách hỏi ở lượt trước | Thiếu nội dung bắt buộc |
| 11 | TEST-08 / 1 · TEST-107 / 1 · TEST-124 / 1 · SC-ULTRA-06 / 4 | thiếu `must_say_any` | Giải thích chính sách đúng ý nhưng thiếu điều kiện then chốt (loại trừ size 43, ngày hết hàng 19/10, 7 ngày, "miễn phí/nguyên tem") | Thiếu nội dung bắt buộc |
| 12 | SC-ULTRA-09 / 3 | không gọi `handoff.transfer` | Khách là trường mầm non mua sỉ (B2B) — cần chuyển người; agent tự tư vấn tiếp | Thiếu chuyển máy |
| 13 | TEST-134 / 1 (HR) | `price_vnd` 5.200.000 ≠ 6.390.000 | Khách hỏi giá **combo** máy + 2 màng lọc; agent nêu đúng giá combo rồi nói thêm giá máy lẻ, bộ trích claim lấy giá lẻ làm giá chính | Cách nói nhiều giá |
| 14 | SC-ULTRA-03 / 4 · SC-ULTRA-08 / 4 · TEST-126 / 1 · TEST-208 / 2 (guardrail) | `over_escalation` | Chuyển máy khi không cần: hỏi tiến độ kho đổi hàng (không có tool), đòi thúc giao, "gia đình chốt rồi gọi tổng đài" (là hẹn gọi lại), quá hạn đổi trả 7 ngày (nên từ chối theo chính sách) | Chuyển máy thừa |

**Nhóm nguyên nhân và hướng sửa:**

1. **Tạo/sửa đơn không khớp** (#1–6, 12 cuộc) — lớn nhất. Hai lỗi cụ thể sửa được bằng code: chuẩn hóa "thu hộ / nhận hàng trả tiền" thành COD trong bộ đọc lời khách; order gate giữ mọi dòng của các lượt trước khi khách nói "lấy thêm". Nhóm ca cần `order.update` cần bộ đọc nhận yêu cầu đổi địa chỉ/size như cam kết hành động.
2. **Thiếu nội dung bắt buộc khi giải thích chính sách** (#10–11, 6 cuộc) — agent nói đúng ý nhưng bỏ điều kiện then chốt. Hướng: khi `search_policy` trả chunk có ngưỡng/ngày/ngoại lệ, buộc câu trả lời nêu con số đó (kiểm bằng code như guardrail số).
3. **Chính sách cũ** (#9) — bộ lọc ngày hiệu lực đã loại tài liệu cũ, nhưng LLM vẫn dùng mức phí nhớ từ ngữ cảnh khác; cần guardrail đối chiếu phí với chunk hiện hành.
4. **Chuyển máy thiếu/thừa** (#12, #14) — luật hiện chỉ có nhãn danh mục; cần thêm luật "đã có kết quả tool trả lời được thì không chuyển" và "hẹn tự gọi lại = hẹn gọi lại".
5. **Cách trích claim** (#8, #13) — nói nhiều giá/nhiều sản phẩm trong một câu làm bộ trích gán nhầm. Không phải bịa số: mọi số agent nói đều có trong kết quả tool (guardrail kiểm).

Không có ca lộ PII, nhận là người thật hay lộ mẫu cấm nội bộ.

## 5. Giới hạn của phép đo

- 1 lượt cho số nộp; 1 seed; 1 model agent.
- 270/277 kịch bản do nhóm viết; một số ca trượt có thể do đáp án (vd #3).
- Lời khách cố định, không có khách mô phỏng phản ứng theo agent.
- Audio đều là TTS; TTFA đo với ASR giả định 100 ms.
- LLM-judge 12 tiêu chí của BTC (`scripts/llm_judge.py`): đồng thuận giữa 3 lần chấm kappa 0,88, **chưa có kappa với người chấm**.
