# Kịch bản video demo (5–8 phút) — một khách, hai cuộc gọi

> **Trạng thái:** video **chưa quay**. **Chạy lại 27/11 qua API, LLM thật:** cuộc 1 (Lan, 3 lượt) và cuộc 2 (Hoa C001 có sẵn cuộc 1 trong DB seed, 5 lượt) đều đúng kịch bản; cuộc 2 tốn 253,7 VND. **Trước khi quay: chỉ mở MỘT server demo** — mỗi server nạp reranker Qwen3 ở cả tiến trình API lẫn `mcp-memory` (≈ 16 GB bộ nhớ ảo); hai server cùng lúc làm máy cạn bộ nhớ và `mcp-memory` sập (`Connection closed`). Máy yếu: đặt `VECTOR_BACKEND=tfidf`. Ở cuộc 1 agent không chủ động hẹn gọi lại khi khách nói "hỏi ông xã". Kịch bản đã **chạy thử một lần với LLM thật** (2026-10-28, `gpt-4o-mini`, qua giao diện, trần 500 VND; tốn **168 VND** cho cả hai cuộc, 10 lượt). Cột "điểm cần chỉ ra" dưới đây là điều quan sát được ở lần chạy thử đó; câu chữ của agent thay đổi mỗi lần nên khi quay hãy dựa vào nội dung (tool, số liệu, thứ tự), không dựa vào từng chữ. Không có `OPENAI_API_KEY` thì chỉ chạy được nhánh rule-based.

## Chuẩn bị

```bash
python scripts/run_demo.py --reset --max-cost-vnd 500     # DB demo sạch, mở http://127.0.0.1:8000/ ; trần chi phí cứng, chi phí hiện ở đầu trang
```

Mở trình duyệt toàn màn hình, tab **Call Brief** ở bên phải. Bảng bên dưới là thứ tự quay.

## Cảnh 0 — Giới thiệu (0:00–0:30)

Nói: bài toán (khách gọi lại mà agent quên hết), ba thứ hệ thống làm: *nhớ qua cuộc và kênh*, *không hỏi lại*, *không bịa giá và không tạo đơn khi khách chưa đồng ý*. Chỉ nhanh vào khung chat, Call Brief, dòng thời gian bộ nhớ.

## Cảnh 1 — Cuộc gọi 1 (0:30–2:45): khách mới, chưa chốt

Chọn mẫu **Khách mới (cuộc 1)** (SĐT `0911222333`, hotline, 15/10) → **Bắt đầu cuộc gọi**. Call Brief: chưa biết khách, câu mở đầu chung.

| Lượt | Lời khách (gõ) | Điểm cần chỉ ra |
|---|---|---|
| 1 | `Chị tên Lan, chị hỏi máy lọc không khí cho phòng 25m2, nhà có bé nhỏ` | tab *Lượt vừa rồi*: tool `product.shortlist`; agent giới thiệu AirPure Y (khóa an toàn trẻ em, hợp 25 m²) và hỏi ngân sách; "Đã ghi bộ nhớ": tên, xưng hô, diện tích, có trẻ nhỏ, sản phẩm |
| 2 | `AirPure Y giá bao nhiêu, có khuyến mãi gì không em?` | `pricing.get_quote` → 5.200.000 đ, tặng màng lọc, miễn phí vận chuyển — khớp tool; ghi `price_quoted_vnd`, `promo_code`; TTFT ≈ 4–5 s |
| 3 | `Giá cao quá, để chị hỏi ông xã đã rồi gọi lại nhé` | không gọi tool; agent hẹn lại, không ép; ghi `blocker` và `objection` |

Bấm **Kết thúc cuộc gọi** → "Đã kết thúc và chốt bộ nhớ". Mở tab **Dòng thời gian bộ nhớ**: một episode `hen_goi_lai` (AirPure Y, 5.200.000 đ, rào cản "can hoi chong") và các sự thật hồ sơ (tên Lan, chị, 25 m², có trẻ nhỏ, KM GIFT-FILTER, phản đối "Giá cao quá") kèm nguồn `call_1#lượt`.

## Cảnh 2 — Cuộc gọi 2 (2:45–6:00): cùng khách, hai ngày sau

Đổi **Ngày cuộc gọi** thành 17/10, giữ nguyên SĐT `0911222333` → **Bắt đầu cuộc gọi**. **Trước khi khách nói gì**, chỉ vào Call Brief:

- "Số cuộc gọi trước: 1", sản phẩm đã tư vấn, giá đã báo, rào cản "cần hỏi chồng";
- danh sách **Không được hỏi lại** (diện tích, trẻ nhỏ…) và **Phải mang sang**;
- **Số liệu code đã tra sẵn hôm nay** (tồn kho, giá cuối, ưu đãi đang áp);
- **Câu mở đầu gợi ý** tiếp nối ("hôm 15/10 bên em có tư vấn…"). Quan sát khi chạy thử: "Số cuộc gọi trước: 1", "Không được hỏi lại: diện tích, trẻ nhỏ, sản phẩm", còn hàng 15, giá cuối 5.200.000 đ, bảo hành 24 tháng.

| Lượt | Lời khách | Điểm cần chỉ ra |
|---|---|---|
| 1 | `Alo em, chị gọi lại đây` | agent chào đúng câu tiếp nối của Call Brief (chị Lan, 15/10, AirPure Y, còn hàng, giá 5.200.000 đ, quà, bảo hành 24 tháng), **không hỏi lại** diện tích/trẻ nhỏ; không gọi tool vì số liệu đã tra sẵn |
| 2 | `Giá vẫn như hôm trước đúng không em?` | trả lời đúng 5.200.000 đ từ số liệu hôm nay (17/10), không hỏi lại sản phẩm; nếu khuyến mãi đã đổi, agent nói theo tool, không theo trí nhớ |
| 3 | `Ok chị lấy, lên đơn cho chị nhé` | **order gate** mở bằng code: agent xác nhận tên và SĐT nhận, xin địa chỉ và hình thức thanh toán; **chưa tạo đơn**, tab *Đơn hàng* còn trống |
| 4 | `Giao về số 12 đường Nguyễn Trãi, quận Thanh Xuân, Hà Nội, thanh toán COD` | agent **đọc lại đơn** (1 AirPure Y, 5.200.000 đ, giao cho Lan, SĐT, địa chỉ, COD) và xin xác nhận; vẫn chưa có đơn. **Giữ nguyên chữ "đường", "quận"**: lần chạy thử đầu gõ "số 12 Nguyễn Trãi, Thanh Xuân, Hà Nội" thì bộ nhận diện địa chỉ không nhận ra, agent hỏi lại địa chỉ rồi báo "chưa ghi nhận được" (hạn chế đã biết, xem cuối file) |
| 5 | `Ok đúng rồi, đồng ý` | `order.create` chạy (`price_vnd` 5.200.000, COD); tab *Đơn hàng* hiện đơn OD600001; agent báo mã đơn, tổng, ngày giao dự kiến và "nhân viên sẽ gọi xác nhận" (đơn COD trên 2 triệu) |

Nhấn mạnh: tại lượt 3–4 hệ thống **cố ý chưa tạo đơn** cho tới khi khách đồng ý rõ ràng. Độ trễ quan sát khi chạy lại 27/11 (cấu hình số nộp, khách Hoa C001): TTFT 1,1–2,3 s mỗi lượt, cuộc 1 lượt đầu 3,1–3,3 s. Lần chạy 27/11 cho kết quả đúng từng điểm ở bảng trên: Call Brief nhận ra khách, mở đầu tiếp nối, không hỏi lại, lượt 3–4 chưa tạo đơn, lượt 5 `order.create` → OD600001, giao dự kiến 20/10.

## Cảnh 3 — Kết quả đo và giới hạn (6:00–7:30)

Chiếu slide 9–14 hoặc `EVALUATION_REPORT.md` (277 kịch bản, 3 lượt, 1 seed — `runs/m1_final12/cmp`): TSR **87,7 %** so với baseline 79,9 %; CCR **68,4 %** so với 12,8 %; RQR **0,7 %** so với 2,9 % (giảm ~76 %, vượt ngưỡng 40 %); TTFT p95 **2,74 s** (ngưỡng 3 s); khách gọi 4–5 lần (SC-ULTRA) 75,6 %. ASR: 241 file audio, gipformer local WER **9,6 %**, entity số tiền **97,4 %**. Chạy trực tiếp một lệnh chấm để thấy bảng in ra: `python BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios runs/m1_final12/scen_all --trace runs/m1_final12/cmp/r1/full.jsonl` (chấm lại bằng script của BTC, không tốn LLM, không ghi đè gì). **Nói rõ chưa đạt**: Hallucination giá 13,9 % theo script (45/54 claim bị tính sai là giá đúng của sản phẩm khác đáp án), guardrail còn 10 ca chuyển máy thừa, vòng 1 của cơ chế cải tiến chưa đo, audio toàn bộ là TTS nên chưa có ghi âm thật.

## Cảnh 4 — Kết (7:30–8:00)

Ba MCP server thật, bộ nhớ có TTL và lịch sử phiên bản, order gate, guardrail; việc còn lại (dataset, ASR nhiều giọng, LLM-judge).

## Mẹo quay

- Nếu một lượt chậm (mạng), cắt bớt khi dựng; giữ nguyên `TTFT` hiển thị để không che số đo.
- Muốn quay lại từ đầu: dừng máy chủ, chạy lại `python scripts/run_demo.py --reset` (số cuộc `call_n` đếm trong tiến trình).
- Cuộc gọi 2 có thể thay bằng mẫu **Hoa quay lại — cuộc 2 (17/10)** (khách Hoa C001 có sẵn cuộc 1 trong DB demo; AirPure Y, 5.200.000đ, rào cản hỏi chồng) nếu muốn bỏ cảnh 1.

## Hạn chế thấy khi chạy thử (nên biết trước khi quay)

- **Địa chỉ viết thiếu "đường/phường/quận"** (vd "Giao cho Lan, số 12 Nguyễn Trãi, Thanh Xuân, Hà Nội") ở lần chạy thử không được nhận ra là địa chỉ: agent hỏi lại và có lần trả lời "chưa ghi nhận được địa chỉ". Đã sửa ở `src/privacy/pii_vault.py` (§ 11.100 CHECKING; có test offline, **chưa chạy lại với LLM thật**). Vẫn chỉ nhận khi địa chỉ có dấu phẩy và kết thúc bằng tên tỉnh/thành; câu demo vẫn giữ "đường", "quận" cho chắc.
- Mở lại cùng SĐT trong cùng tiến trình thì số `call_n` tăng tiếp — khởi động lại bằng `--reset` để quay lại từ đầu.
- Mới chạy trên trình duyệt tích hợp của công cụ làm việc, bằng cách gõ tự động; chưa thử trên điện thoại hay trình duyệt khác.
