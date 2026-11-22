# Kế hoạch chỉnh sửa — 16/11/2026 (hạn nộp 20/11)

Số nộp hiện tại: m1_final7 (616b3cc) — TSR 88,6 %, TTFT p95 5,76 s (chưa đạt 3 s), Total p95 7,46 s (đạt).
Mọi lời gọi LLM thật đều xin duyệt trước, kèm ước tính VND.

## Rút ra từ các lần đo 16/11

1. **TTFT p95 < 3 s không đạt được trong phạm vi đã duyệt.** 106/115 lượt > 3 s là lượt có vòng LLM gọi tool. Mỗi vòng gpt-4o-mini tốn khoảng 1,4 s (p95 2,5 s), nên chỉ một vòng là đã chạm khoảng 3 s. Tra trước đã chạm trần; lượt chính sách chỉ chiếm khoảng 8 % số lượt.
2. **Reranker / bỏ router: không dùng cho bản nộp.**
   - Truy vấn thật chỉ 2 chữ do LLM viết, nên kết quả đo offline không áp dụng được.
   - Bỏ router thì mất bước chọn phiên bản chính sách theo ngày mua.
   - Cần GPU.
3. **TSR "tụt" ở bộ 38 kịch bản phần lớn là nhiễu.** Hai lần chạy cùng cấu hình đã khác nhau 4 cuộc. Lỗi thật duy nhất lặp lại là tra trước chọn nhầm sản phẩm (SC-GEN-13, trượt 6/6 lần).

## Cần bạn quyết trước

| Lựa chọn cho TTFT | Hệ quả |
|---|---|
| A. Chấp nhận TTFT hiện tại (đề xuất nếu không đổi phạm vi) | Dồn thời gian vào TSR, nộp với p95 khoảng 5–6 s |
| B. Model nhanh hơn cho vòng gọi tool | Cần duyệt đổi model và chi phí đo; rủi ro TSR |
| C. Nói trước khi tra (câu đệm) | Cách duy nhất đưa lượt 1 vòng xuống dưới 3 s; trước đây bị loại khỏi phạm vi |

## Các bước

| # | Việc | Chi phí | Ngày |
|---|---|---|---|
| 1 | Sửa lỗi tra trước chọn nhầm sản phẩm (SC-GEN-13): không chọn sản phẩm cũ khách nói đã mua chỉ vì agent nhắc tên nó. Có test, chạy đủ bộ test, commit riêng | 0 đ, offline | 16–17/11 |
| 2 | Phân loại các cuộc trượt ≥ 2/3 lần của m1_final7 (đọc trace): lỗi hệ thống sửa được / lỗi đáp án / nhiễu. Chỉ sửa lỗi hệ thống, không vá theo kịch bản | 0 đ, offline | 17/11 |
| 3 | Chốt bộ cờ cho bản nộp. **Tắt:** `POLICY_NO_ROUTER`, `VECTOR_BACKEND`, `READER_PROMPT_SHORT`. **Chỉ bật** cờ không kéo TSR (các cờ này không làm p95 nhích; nếu nghi ngờ thì để tắt) | 0 đ | 17/11 |
| 4 | (Chỉ khi chọn B hoặc C) làm sau cờ riêng, đo trên 40 kịch bản, ước tính VND trước | chờ duyệt | 17–18/11 |
| 5 | Đo xác nhận 3×277 trên bản đã chốt, trần khoảng 55.000 VND. Thay số nộp khi TSR không thấp hơn 88,6 quá khoảng 2 điểm | chờ duyệt | 18/11 |
| 6 | Chốt số nộp và cập nhật `submission/` | 0 đ | 19/11 |

Đo bộ 40 kịch bản chỉ dùng để thăm dò. Chỉ kết luận dựa trên các cuộc trượt ở **mọi** lần bên này mà đạt ở **mọi** lần bên kia.

## Dừng tới sau hạn

- Giai đoạn B (RAG / reranker). Nếu làm lại thì cần: đưa lời khách gốc vào truy vấn, đo offline bằng chính các truy vấn có trong trace, giữ bước chọn phiên bản theo ngày mua, kiểm tra máy chấm có GPU.
- Giai đoạn C (Laya / ViSoBERT).
