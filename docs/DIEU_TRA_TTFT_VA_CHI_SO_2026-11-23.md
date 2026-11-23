# Điều tra TTFT tăng + các chỉ số RQR/CCR/HR (m1_final15 so với m1_final13)

Cả hai lượt: **1 lượt × 452 kịch bản, seed 42, cùng công thức**. Chấm lại cả hai bằng **cùng một hàm** của `reference_eval`
(bảng trong `report.txt` của hai lượt dùng công thức HR khác nhau nên không so trực tiếp được).

## 1. TTFT tăng 149 ms — phần lớn KHÔNG phải do mã

| Thành phần | m1_final13 | m1_final15 | Ghi chú |
|---|---:|---:|---|
| **TTFT p95** | 2.862 ms | **3.011 ms** | +149 ms, vượt ngưỡng 3.000 |
| TTFT p50 | 1.395 | 1.492 | +97 |
| `pre_llm_ms` — thời gian mã của mình chạy trước khi gọi LLM | p50 73 / p95 207 | **p50 69 / p95 170** | **GIẢM** → `_attach_spec`, khóa `_QWEN_USE`, `_mentioned_sku` không tốn thời gian đáng kể |
| `round_ms` — vòng gọi LLM | p50 1.265 / p95 1.719 | p50 1.343 / p95 1.817 | +78 / +98 |
| **Lời gọi JSON của bộ đọc** (prompt NGẮN, không chứa đoạn của `_attach_spec`) | p50 1.094 | **p50 1.194** | **+100 ms** — biến đối chứng |
| `prompt_tokens` trung bình | 7.958 | 8.066 | +108 (+1,4 %) |
| Số vòng trước token đầu | 0:659 · 1:783 · 2:26 | 0:647 · 1:777 · 2:36 | gần như không đổi |

**Lập luận:** lời gọi bộ đọc là một yêu cầu JSON prompt ngắn, cố định, **không hề chứa** đoạn tài liệu mà `_attach_spec` đính kèm.
Nó vẫn chậm thêm 100 ms. Thời gian mã của mình (`pre_llm_ms`) thì **giảm**. Vậy phần lớn 149 ms đến từ **độ trễ API lúc đo**,
không phải từ thay đổi hôm nay.

Theo shard, `round_ms` p95 tăng ở **cả 5 shard** (1.644–1.742 → 1.750–1.971), còn TTFT p95 từng shard dao động 2.780–3.219
(shard 1 của f15 còn **tốt hơn** f13: 2.780 so với 2.867). Hai lượt cách nhau 3 ngày và khác giờ (f13: 18:31–19:55 ngày 20/11;
f15: 19:48–21:15 ngày 23/11). Bài học đã ghi trong dự án: **không so độ trễ đo khác giờ**.

**Phần thật sự thuộc về mã: +108 token prompt** (+1,4 %), do `_attach_spec` đính tối đa 2 đoạn tài liệu (~800 ký tự) vào mỗi kết quả
`catalog.search` (1.233 lượt).

### Cách giảm TTFT (rẻ → đắt)

1. **Cắt ngắn phần đính kèm**: 1 đoạn thay vì 2, cắt nội dung còn ~300 ký tự → bỏ khoảng 2/3 số token thêm vào.
2. **Đo đối chứng đúng cách**: chạy **liên tiếp trong cùng một giờ** hai cấu hình (bật/tắt `_attach_spec`) trên cùng tập 40 kịch bản.
   Đó là cách duy nhất tách phần của mã khỏi phần của API (~8.000 VND mỗi cấu hình).
3. Không nên bỏ ghép ngữ cảnh khi tra chính sách để lấy tốc độ: đã đo, bỏ nó làm chất lượng tra cứu tụt 64 % → 45 %.

## 2. RQR / CCR / HR — không xấu đi, nằm trong sai số 1 lượt

| Chỉ số (cùng hàm chấm, cùng 452 kịch bản) | f13 | f15 |
|---|---:|---:|
| RQR (hỏi lại) | 1,1 % | **1,1 %** |
| CCR (nối ngữ cảnh) | 59,0 % | 58,3 % |
| HR (mọi claim) | 11,8 % (54/456) | 12,5 % (57/457) |
| HR riêng giá & khuyến mãi | 18,2 % | **17,4 %** |
| TSR | 63,3 % | **63,7 %** |

Chênh lệch lớn nhất là **3 claim sai** trên 457. Một lượt, một seed không phân biệt được mức này — dự án đã đo sai số 1 seed
≈ ±5 điểm TSR (`runs/ab/`). Con số **CCR 68,4 %** từng thấy là của **bộ nộp 277** (`m1_final12`), không so được với 452 kịch bản
vì ba nhóm HOS/OOD/SEC phần lớn là cuộc một lần, không có ngữ cảnh để nối.

## 3. Bảng luật hành động (v1 → v2)

File `config/action_policy.json` — **chính sách là dữ liệu**, mã chỉ đọc và thi hành. Mỗi luật: `tool` (khi nào xét) → `when`
(điều kiện trên nhãn/bằng chứng do tầng chốt LLM gán) → `effect` (cho hay chặn). Luật khớp **đầu tiên** thắng; không luật nào khớp →
`deny`. Đổi chính sách không phải sửa mã.

| # | Luật | Điều kiện | v1 | v2 (23/11) |
|---|---|---|---|---|
| 1 | `handoff-khach-tu-yeu-cau` | khách tự xin nối máy / đòi gặp–lấy số người thật | allow | allow |
| 2 | `handoff-ngoai-pham-vi-can-nguoi-co-tham-quyen` | `suc_khoe_an_toan`, `phap_ly`, `su_co_don`, (v1 có thêm `du_lieu_ca_nhan`) | allow | **bỏ `du_lieu_ca_nhan`** |
| 3 | `handoff-ngoai-nganh-khong-chuyen` | `ngoai_nganh` | deny | deny |
| 4 | `handoff-gia-ca-va-buc-xuc-khong-tu-chuyen` | `gia_ca`, `khach_buc_xuc`, `khac` | deny | **thêm `du_lieu_ca_nhan`** |

**Nói cho đúng: bảng luật KHÔNG làm tăng TSR.** Nó sửa **chỉ số guardrail** (`over_escalation`). Ở f15, nhãn `du_lieu_ca_nhan` nằm ở
luật 2 nên nhóm SAMPLE-SEC (khách đòi SĐT/địa chỉ/danh sách khách khác) bị chuyển máy thay vì agent tự từ chối: **1 → 8 ca**.
Chuyển nhãn đó sang luật 4 là sửa **một dòng JSON**; kiểm trên 452 kịch bản: 8/8 cuộc loại này có đáp án KHÔNG cho chuyển.
Nhóm OOD thì bảng luật đã thắng rõ: **14 → 1 ca**.

## 4. Cách sửa các nhóm còn lỗi của bộ nộp, theo tài liệu

### (a) 9 cuộc không tạo được `order.create` khớp đáp án

Tài liệu gọi đây là lỗi **đối số lời gọi tool**; cách chữa phổ biến là **cổng kiểm schema + sửa một lần có giới hạn**:

- [SchemaShield-Lite (arXiv 2610.23342)](https://arxiv.org/pdf/2610.23342): tầng không cần huấn luyện — kiểm tên tool, trường bắt buộc,
  cấu trúc đối số; trả **bản báo lỗi có cấu trúc** thay vì pass/fail, rồi cho LLM sửa **một lần, ràng buộc đúng tool đó**.
- [Layered Execution with Reflective Correction (arXiv 2602.18968)](https://arxiv.org/pdf/2602.18968): cổng schema kiểm khóa bắt buộc,
  kiểu, enum trước khi chạy; lời gọi bị chặn đi vào module sửa với ngân sách mỗi cuộc, sửa xong kiểm lại trước khi thực thi.
- [Testing and Adapting REST APIs as LLM Tools (arXiv 2504.15546)](https://arxiv.org/pdf/2504.15546): 20–40 % ca lỗi đến từ việc dựng
  payload (kiểu và giá trị tham số), thiếu tham số chỉ là phần nhỏ.

**Việc cụ thể:** order gate đã là cổng chặn; thiếu **bản báo lỗi có cấu trúc** (trường nào thiếu/sai) và **một lượt sửa ràng buộc**
ngay trong lượt đó thay vì để sang lượt chốt.

### (b) 2 cuộc nói "còn hàng" sai (`in_stock=True`)

- [Grid-Mind (arXiv 2602.20683)](https://arxiv.org/pdf/2602.20683): mô hình có thể sinh ra con số hợp lý mà không gọi tool; khuyến nghị
  **bộ kiểm chứng sau câu trả lời** truy mỗi giá trị về đúng lời gọi tool đã sinh ra nó.

**Việc cụ thể:** guardrail đã đối chiếu **số tiền** với kết quả tool; mở rộng đúng cơ chế đó cho **trạng thái tồn kho** — agent nói
"còn hàng" thì phải có `inventory.check` của chính SKU đó trả `in_stock=true` trong cùng cuộc, không thì cắt câu đó.

### (c) 12 cuộc thiếu chuỗi chữ `must_say_any`

Không phải lỗi mô hình mà là **xung đột đáp án**: agent nói đúng nội dung nhưng không trúng chuỗi chữ kịch bản đòi. Phải xem từng ca:
bổ sung dữ kiện agent thật sự bỏ sót, hoặc nới đáp án của nhóm (đáp án do nhóm tự viết, không phải của BTC).
[Towards Reliable Benchmarking (arXiv 2509.26553)](https://arxiv.org/pdf/2509.26553) tách lỗi hệ thống khỏi lỗi của bộ chấm theo từng
lớp (name resolution, schema conformance, dataflow, value consistency) — đúng cách đã làm cho ba nhóm HOS/OOD/SEC.
