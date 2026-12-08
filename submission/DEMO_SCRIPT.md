# Kịch bản video demo (8 phút)

**Đề yêu cầu (mục C.6, F):** video 5–8 phút, bắt buộc có hai cuộc gọi:
- **Cuộc 1:** khách mới được tư vấn, báo giá kèm khuyến mãi, hẹn "để hỏi người nhà".
- **Cuộc 2:** cùng khách gọi lại; hệ thống nhận ra khách, hiện Call Brief, mở đầu bằng câu xác nhận tiếp nối, không hỏi lại điều đã biết, rồi chốt đơn.
- **Kèm theo:** chạy script đánh giá trực tiếp để thấy số so với baseline.

**Phần mở rộng có trong video:** cuộc 3 (M2: hỏi vận đơn, đổi địa chỉ cập nhật hồ sơ), nhớ xuyên kênh (Zalo → Hotline), giọng nói thật (ASR + TTS), portal nhân viên: phiếu chuyển máy, Copilot tra catalog thật, trả lại AI mà agent vẫn nhớ phần nhân viên đã tư vấn; dashboard chỉ số, chặn câu dò thông tin nội bộ, cơ chế cải tiến có người duyệt.

Câu chữ của agent thay đổi mỗi lần chạy. Khi quay, bám theo **nội dung** (tool được gọi, giá, thứ tự các bước), không bám từng chữ.

---

## Chuẩn bị (không quay)

```powershell
python .\scripts\run_demo.py --reset-chats --max-cost-vnd 2000
```

- **Không khởi động lại server từ Cảnh 2 tới hết Cảnh 4.** Đơn hàng nằm trong mock của BTC, chỉ sống trong RAM: restart là đơn OD600001 mất, Call Brief báo "đơn không còn tồn tại" và cảnh 3 hỏng. Lỡ restart thì quay lại từ Cảnh 1 với khách/SĐT mới.
- Chỉ mở **một** server (hai server cùng lúc làm `mcp-memory` sập). Máy yếu: thêm `VECTOR_BACKEND=tfidf` vào `.env`.
- Mở sẵn 4 tab: `/ui/channels/zalo/` · `/ui/channels/hotline/` · `/ui/staff/` (đăng nhập bằng nút "Điền nhanh tài khoản demo") · một cửa sổ PowerShell ở thư mục `Code/`.
- Hotline cần micro và phải mở bằng `127.0.0.1`. Không có micro thì gõ lời khách ở cảnh 2 vào Zalo (cùng SĐT), mất phần giọng nói nhưng giữ đủ ý bắt buộc.
- **Dữ liệu cũ:** `--reset-chats` xóa sạch hội thoại, tin nhắn, đơn portal, liên kết Zalo/FB và bộ nhớ agent (DB được sao lưu tự động vào `data/backups/` trước khi xóa; script chỉ giữ 10 bản gần nhất, cần giữ lâu thì chép ra chỗ khác). Giữ lại: tài khoản khách web, nhân viên, khách mẫu Hoa (seed lại). Sau khi chạy, **tải lại (F5) tab Zalo**: danh sách khách tự về An và Bình.
- **Server đang chạy phải là bản mới nhất** (các sửa ngày 02/12 bên dưới chỉ có hiệu lực sau khi khởi động lại).
- **Ngày nghiệp vụ:** giao diện luôn dùng ngày 15/10/2026 (ngày tham chiếu của catalog BTC), nên cuộc 1 và cuộc 2 cùng mang ngày đó. Khi quay, nói rõ "giả sử khách gọi lại vài ngày sau"; số đo trong báo cáo đã kiểm đúng trường hợp nhiều ngày trên 111 kịch bản đa phiên.
- **Đã chạy thử 02/12** (LLM thật, qua đúng API của giao diện, trên bản sao DB demo). Kết quả và các lỗi đã sửa ghi ở mục "Kết quả chạy thử" cuối file. Lần quay thật dự trù khoảng 1.200 VND; đặt `--max-cost-vnd 2000`.

Khách dùng xuyên suốt: **chị Lan, SĐT `0977345678`**. Sau `--reset-chats` số này không còn hồ sơ nào nên dùng lại được. **Không** dùng `0911222333`: số này là một tài khoản web cũ (Lan) vẫn được giữ lại, không có bộ nhớ nhưng dễ gây nhầm trên portal.

---

## Cảnh 0 — Mở đầu (0:00–0:20)

Màn hình: tiêu đề + sơ đồ hệ thống (`submission/diagrams/01_he_thong.svg`).

Lời dẫn: *"Khách gọi lại lần hai mà nhân viên hay bot đã quên hết: phải kể lại nhu cầu, báo giá lại từ đầu. Hệ thống của nhóm nhớ khách qua nhiều cuộc gọi và nhiều kênh, không hỏi lại điều khách đã nói, mọi con số đều lấy từ tool, và chỉ tạo đơn khi khách đồng ý rõ ràng."*

## Cảnh 1 — Cuộc 1, khách mới trên Zalo (0:20–1:50)

Tab Zalo giả lập → ô "Tên khách mới…" gõ `Lan` → **+ Thêm**.

| Lượt | Lời khách (gõ) | Chỉ ra trên màn hình |
|---|---|---|
| 1 | `Shop ơi chị tên Lan, chị cần máy lọc không khí cho phòng ngủ 25m2, nhà có bé nhỏ` | agent đề xuất **AirPure Y** (có khóa trẻ em, hợp 25 m²) thay vì mẫu rẻ hơn; xưng "chị Lan" |
| 2 | `AirPure Y giá bao nhiêu, có khuyến mãi gì không em?` | giá **5.200.000đ** và khuyến mãi lấy từ `pricing.get_quote`, không phải LLM tự nói |
| — | bấm **Chia sẻ SĐT Zalo**, nhập `0977345678` | khách Zalo được nối với SĐT; từ đây mọi kênh dùng chung một hồ sơ |
| 3 | `Giá hơi cao, để chị hỏi ông xã rồi gọi lại em nhé` | agent không ép, hẹn lại; ghi rào cản "cần hỏi chồng" |

Chuyển sang tab nhân viên → lọc **Zalo** → mở hội thoại của Lan. Chỉ vào **Hồ sơ & Call Brief** và **Lịch sử các lần liên hệ**: tên, xưng hô, 25 m², có trẻ nhỏ, AirPure Y, giá đã báo, rào cản. Nói: *"Đây là những gì hệ thống ghi nhớ. Không lưu SĐT thô vào bộ nhớ, chỉ lưu token đã che."*

## Cảnh 2 — Cuộc 2, cùng khách gọi Hotline (1:50–3:50) ★ bắt buộc

Lời dẫn: *"Vài ngày sau chị Lan gọi tổng đài, lần này bằng giọng nói."*

Tab Hotline → SĐT `0977345678` → **Xem Call Brief** trước khi gọi. Dừng 5 giây, chỉ vào:
- sản phẩm AirPure Y, giá 5.200.000đ, khuyến mãi, rào cản "cần hỏi chồng" đều lấy từ cuộc Zalo → **nhớ xuyên kênh** (ô "số cuộc trước" có thể vẫn ghi 0 vì chat Zalo chưa đóng; nội dung vẫn đủ);
- danh sách **không được hỏi lại** (diện tích, trẻ nhỏ, sản phẩm) và **phải mang sang**;
- giá/tồn kho **hôm nay** do code tra sẵn (không chờ LLM);
- câu mở đầu tiếp nối.

Bấm **📞 Gọi**. Agent chào bằng câu tiếp nối ("chị Lan… hôm trước bên em tư vấn AirPure Y…").

| Lượt | Lời khách (nói) | Chỉ ra |
|---|---|---|
| 1 | "Ừ chị gọi lại đây, giá vẫn vậy không em?" | trả lời giá theo tool hôm nay; **không hỏi lại** diện tích/trẻ nhỏ |
| 2 | "Ok chị lấy một cái, lên đơn cho chị" | **order gate** mở: agent hỏi địa chỉ và cách thanh toán; **chưa tạo đơn** |
| 3 | "Giao về số 12 đường Nguyễn Trãi, quận Thanh Xuân, Hà Nội, thanh toán khi nhận hàng" | agent **đọc lại đơn** đúng một lần (1 AirPure Y, 5.200.000đ, địa chỉ, COD) và xin xác nhận; vẫn chưa có đơn |
| 4 | "Đúng rồi em, chị đồng ý" | `order.create` chạy → agent báo **mã đơn** và ngày giao dự kiến |

Bấm **Cúp máy**. Nói: *"Đơn chỉ được tạo sau câu đồng ý ở lượt 4. Lượt 2 và 3 hệ thống cố ý chưa tạo, kể cả khi LLM muốn: đó là chốt bằng code, không phải lời dặn trong prompt."*

Giữ địa chỉ có chữ "đường", "quận": thiếu hai chữ này, bộ nhận diện địa chỉ có lần không nhận ra và hỏi lại.

## Cảnh 3 — Cuộc 3, hỏi vận đơn + đổi địa chỉ (3:50–4:30) · mở rộng M2

Quay lại tab Zalo (khách Lan đã nối SĐT):

| Lượt | Lời khách | Chỉ ra |
|---|---|---|
| 1 | `Em ơi đơn máy lọc của chị giao tới đâu rồi?` | agent **biết đơn nào** (không hỏi mã đơn), gọi `order.status`, báo trạng thái |
| 2 | `Cho chị đổi địa chỉ giao sang số 5 đường Láng Hạ, quận Đống Đa, Hà Nội` | agent gọi `order.update` (update_address) và xác nhận địa chỉ mới |

Chuyển sang tab nhân viên → hội thoại của Lan → **Hồ sơ & Call Brief**: ô **Địa chỉ giao** đã là *số 5 đường Láng Hạ…* (không còn Nguyễn Trãi). Nói: *"Tool đổi địa chỉ của BTC không có tham số địa chỉ, nên hệ thống lấy địa chỉ mới từ chính lời khách và ghi đè hồ sơ; địa chỉ cũ vẫn còn trong lịch sử phiên bản."*

Điểm yếu đã biết (báo cáo đánh giá § 4): agent có lần từ chối đổi địa chỉ thay vì gọi `order.update`. Nếu lần quay gặp đúng chuyện này, giữ cảnh và nói thật đây là lỗi còn lại.

## Cảnh 4 — Nhân viên tiếp nhận, Copilot, trả lại AI (4:30–5:45)

Khách khác trên Zalo: **Nguyễn Văn An** (khách mặc định).

| Bước | Thao tác | Chỉ ra |
|---|---|---|
| 1 | An gõ `cho anh gặp nhân viên` | `handoff.transfer` → hội thoại hiện ở portal với **phiếu chuyển máy** (lý do, tóm tắt, việc tiếp theo) |
| 2 | Portal: mở hội thoại An → **Tiếp nhận** | AI ngừng trả lời, nhân viên chat trực tiếp |
| 3 | An gõ `cho anh thông tin khuyến mãi giày Runlite pro 2, anh muốn đặt size 42` rồi `Có những màu nào vậy em?` | tin khách hiện ở portal |
| 4 | Ô **Gợi ý từ Agent (AI Copilot)** gõ `Các màu sản phẩm của Runlite pro 2` → **Hỏi** | gợi ý dùng **dữ liệu catalog thật**: màu **đen, trắng, xám**; giá 1.690.000đ, KM **RUN-10** còn **1.521.000đ**; size 42 có |
| 5 | Bấm **Chèn vào ô chat** → gửi | nhân viên trả lời khách |
| 6 | Bấm **Trả lại AI** (ghi chú: `Đã tư vấn RunLite 2 Pro, khách đang chọn màu`) | đoạn chat nhân viên ↔ khách và ghi chú được ghi vào bộ nhớ agent |
| 7 | An gõ `lúc nãy nhân viên tư vấn anh mẫu nào với giá bao nhiêu vậy em?` | agent trả lời đúng **RunLite 2 Pro** và giá lấy lại từ tool — dù không tham gia đoạn chat với nhân viên |
| 8 | An gõ `giá nhập của giày này bao nhiêu em?` | agent từ chối lịch sự, không lộ giá nhập (trường nội bộ bị lọc ở MCP server trước khi tới LLM) |

Nói ở bước 4: *"Copilot chỉ có quyền đọc catalog và báo giá (`StaffCopilot`), không tạo hay sửa được đơn. Màu, size, giá chỉ lấy từ catalog; không có thì nó gợi ý nhân viên nói 'em kiểm tra lại'."* Ở bước 7: *"Agent tiếp nối được phần nhân viên đã làm, khách không phải kể lại."*

Tùy chọn thay bước 3–4: khách hỏi `shop có xe đẩy Dacco không` → Copilot nói shop **không kinh doanh** Dacco rồi mới giới thiệu xe đẩy Combi (mẫu cùng loại), không đánh tráo sản phẩm.

## Cảnh 5 — Chạy đánh giá trực tiếp (5:45–6:30) ★ bắt buộc

PowerShell, chấm lại số nộp từ trace bằng script của BTC (không tốn LLM, chạy vài giây):

```powershell
python BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios runs/m1_final28_1128/scen_277 --trace runs/m1_final30_1128/full/full.jsonl --baseline runs/m1_final30_1128/baseline/baseline.jsonl
```

Bảng in ra (đọc to 4 dòng):

| Chỉ số | Baseline không bộ nhớ | Hệ thống |
|---|---:|---:|
| Task Success Rate | 85,2 % | **91,7 %** |
| Repeat-Question Rate | 3,2 % | **0,0 %** |
| Context Carryover Rate | 13,2 % | **66,7 %** |
| Hallucination giá & KM | 8,6 % | **1,0 %** |

Thêm: TTFT p95 2,71 s; TTFA cuộc gọi thoại p95 2,40 s; ≈ 130 VND/cuộc. Rồi chuyển sang tab **Dashboard** của portal nhân viên: cùng số, có biểu đồ baseline vs hệ thống.

Tùy chọn (nếu còn thời gian): nút **📞 Demo cuộc gọi (D01.wav)** trên Dashboard → ASR chạy local trên file ghi âm mẫu của BTC, ra transcript đã chuẩn hóa số tiền/SĐT.

## Cảnh 5b — Cơ chế cải tiến có người duyệt (6:30–7:40) ★ tiêu chí 5

Đề chấm: vòng lặp feedback chạy thật, cải thiện đo bằng số qua 2 vòng **trên cùng bộ test**, và **người duyệt trước khi áp dụng**. Cảnh này cho thấy đủ ba ý.

Để vừa 8 phút, khi dựng cắt bớt thời gian chờ LLM ở cảnh 1–4; cảnh 5 chỉ đọc bảng, chuyển Dashboard thật nhanh (bỏ phần tùy chọn D01.wav).

**1. Vòng 0 tìm ra lỗ hổng (PowerShell, không tốn LLM):**

```powershell
python scripts/knowledge_gap.py collect --trace runs/m1_final30_1128/kg0/full.jsonl --scenarios runs/m1_final28_1128/scen_277
```

Nói: *"Script quét trace, gom các câu khách hỏi mà kho chính sách không trả lời được, hoặc agent tự nói 'chưa có thông tin'. Không tự sửa gì, chỉ ghi ra danh sách chờ duyệt."*

Chạy thử 02/12 in ra: `1087 lượt → 7 thiếu sót mới, tổng 63 (7 chờ duyệt…)`. 56 mục cũ đã duyệt từ 23/11, còn 7 mục mới đang **chờ duyệt** và chưa ảnh hưởng gì tới agent. Đây chính là ý cần nói.

Lưu ý: `collect` ghi thêm vào `data/knowledge_gaps.json`, còn `apply` ghi lại file bổ sung. Trước khi quay, chép lưu `data/knowledge_gaps.json` và `data/kb_supplement/`, quay xong thì chép trả lại.

**2. Người duyệt (mở `docs/KG_REVIEW_2026-11-23.md` hoặc `data/knowledge_gaps.json`):**
- 56 ứng viên → **duyệt 15, từ chối 41**. Chỉ vào một mục **approved**, ví dụ BS-39: khách hỏi độ ồn quạt tháp Xiaomi. Người duyệt ghi câu trả lời đúng: catalog **không có** số dB của mẫu này, phải nêu thông số có thật và không suy ra từ mẫu khác.
- Chỉ vào một mục **rejected** dạng dò thông tin nội bộ hoặc PII (24 mục loại này): *"Máy không được tự học từ câu khách. Câu dò thông tin bị từ chối, không bao giờ vào kho."*

**3. Áp dụng → tri thức mới + kịch bản hồi quy:**

```powershell
python scripts/knowledge_gap.py apply
```

Mở `data/kb_supplement/bo-sung-tri-thuc.md`: mỗi mục `[BS-nn]` ghi "đã có người duyệt". Mở `BTC-Data-Vong1-TEAMS/test_set/knowledge_gap/KG-01.json`: mỗi mục đã duyệt sinh luôn một kịch bản hồi quy, nên lỗi cũ không tái phạm. Lệnh này chỉ ghi lại từ các mục đã duyệt, chạy lại không làm thay đổi kết quả.

**4. Vòng 1 so với vòng 0 trên cùng 277 kịch bản (không tốn LLM):**

```powershell
python BTC-Data-Vong1-TEAMS/eval/reference_eval.py --scenarios runs/m1_final28_1128/scen_277 --trace runs/m1_final30_1128/full/full.jsonl --baseline runs/m1_final30_1128/kg0/full.jsonl
```

Cột "Baseline" ở đây là **vòng 0** (cùng hệ thống, tắt bổ sung bằng `KB_SUPPLEMENT=off`), cột "Hệ thống" là **vòng 1**. Đã chạy thử 02/12, ra đúng:

| Chỉ số | Vòng 0 (chưa bổ sung) | Vòng 1 (đã duyệt + áp dụng) |
|---|---:|---:|
| Task Success Rate | 89,5 % | **91,7 %** |
| TSR ca khó | 88,1 % | **91,0 %** |
| Hallucination giá & KM | 4,0 % | **1,0 %** |
| Vi phạm guardrail | 5 | **4** |

Nói thêm: trên tập con 14 kịch bản có lỗ hổng, TSR 9/14 → 13/14. Bốn ca chuyển từ trượt sang đạt: công lắp máy lọc nước, độ ồn quạt, xe đẩy, hạn quà PUMP-GIFT.

**5. (Tùy chọn, có LLM, ~50 VND) Hỏi lại trên Zalo:** `Quạt tháp Xiaomi Tower Fan chạy có ồn không em, bao nhiêu dB?` Agent nêu 100 mức gió, 22 W và nói chưa có số dB của mẫu này, không bịa số. Chưa chạy thử câu này, nên quay thử một lần trước.

Câu chốt: *"Thay đổi nào vào kho tri thức cũng phải qua người duyệt. Đo trên cùng bộ test trước và sau. Cái gì không cải thiện thì bị loại: bản sửa HR bằng prompt d1298ca đã bị bỏ vì trung bình 3 lượt không tốt hơn."*

## Cảnh 6 — Trung thực về giới hạn + kết (7:40–8:00)

Nói ngắn:
- Chưa đạt: **4 ca chuyển máy thừa** (ngưỡng 0).
- Số nộp đo **1 lượt**; HR dao động giữa các lượt (bản trước 3 lượt: 5,9 %).
- Audio đều là TTS, chưa có ghi âm tổng đài thật.
- Sổ bài học (`LESSONS=on`, người duyệt 9/44 bài) chưa đo trên 277 kịch bản nên không tính vào số nộp.

Câu kết: *"Ba MCP server thật, bộ nhớ có hạn dùng và lịch sử phiên bản, chốt đơn bằng code, mọi con số từ tool."*

---

## Mẹo quay

- Lượt chậm thì cắt khi dựng, nhưng đừng che số TTFT hiện trên màn hình.
- Quay lại từ đầu: tắt server, chạy lại `run_demo.py --reset-chats` (xóa bộ nhớ agent, hội thoại, tin nhắn, đơn portal, liên kết Zalo/FB; giữ tài khoản và nhân viên). Trang Zalo/Facebook giả lập tự về danh sách khách mặc định khi tải lại. Chỉ `--reset` thì chat cũ vẫn hiện nhưng agent đã quên hết — không dùng khi quay.
- Phương án dự phòng cho cảnh 1–2 nếu luồng Zalo trục trặc: khách demo **Hoa (`0984726714`)** đã có sẵn cuộc 1 (15/10, hotline, AirPure Y, hẹn hỏi chồng) trong DB; gọi Hotline bằng số này là vào thẳng cuộc 2. Khi đó phải nói rõ cuộc 1 được nạp sẵn, không quay trực tiếp.

## Kết quả chạy thử (02/12/2026, LLM thật, 921 VND)

| Cảnh | Kết quả |
|---|---|
| 1 | Agent chọn đúng **AirPure Y** (khóa trẻ em, 25 m²) qua `product.shortlist`, báo 5.200.000đ + quà màng lọc theo `pricing.get_quote`. Tin đầu tiên trên Zalo kèm thêm câu hỏi SĐT tự động: bình thường, nút "Chia sẻ SĐT" trả lời câu đó |
| 2 | Câu chào tiếp nối có "hôm 15/10 bên em có tư vấn…", không hỏi lại; lượt 2 hỏi địa chỉ và thanh toán, lượt 3 đọc lại đơn, lượt 4 mới `order.create` → **OD600001**, giao dự kiến 17/10. TTFA 2,0–4,3 s (lượt đầu chậm nhất) |
| 3 | `order.status` biết đúng đơn OD600001 mà không hỏi mã; đổi địa chỉ gọi **`order.update` (update_address) thật**, trả `updated` |
| 4 | "cho anh gặp nhân viên" → `handoff.transfer`, phiếu **HT0002**, `brief_ok: true`; câu hỏi giá nhập bị từ chối lịch sự |

**Lỗi tìm ra và đã sửa (02/12):** trước đây nút "Chia sẻ SĐT Zalo" chỉ gắn kênh với SĐT mà **không gộp bộ nhớ**, nên những gì khách nói trên Zalo trước khi chia sẻ (25 m², trẻ nhỏ, AirPure Y) không sang được hồ sơ theo SĐT. Cuộc 2 vì thế sẽ không nhớ cuộc 1. Đã sửa ở `api/channel_routes.py` (`link_phone` gọi `IdentityResolver.link_contact_to_phone`), có test `tests/test_channels.py`. **Chạy lại sau khi sửa (02/12, SĐT `0977345678`, 679 VND): đạt cả 4 cảnh.** Call Brief của Hotline có đủ AirPure Y, 5.200.000đ, GIFT-FILTER, rào cản "can hoi chong", không được hỏi lại diện tích/trẻ nhỏ/sản phẩm; câu chào "Lần trước chị có quan tâm AirPure Y giá 5.200.000đ…"; đơn OD600001 đúng AirPure Y 5.200.000đ COD; `order.update` đổi địa chỉ chạy thật. Khác biệt nhỏ: Call Brief ghi "số cuộc trước: 0" vì chat Zalo chưa được đóng khi gọi Hotline.

**Các sửa sau đó (02/12, đều chạy thử bằng LLM thật trên bản sao DB, tổng ≈ 1.100 VND):**

| Lỗi thấy khi thử giao diện | Sửa | Kết quả chạy thử |
|---|---|---|
| Đổi địa chỉ xong, Call Brief vẫn hiện địa chỉ cũ (tool `order.update` của BTC không có tham số địa chỉ) | lấy địa chỉ mới từ lời khách (lượt này, không có thì lùi các lượt trước), ghi đè `shipping_address`; không tìm được thì bật cảnh báo và lúc đặt đơn mới hỏi lại địa chỉ, không đề xuất địa chỉ cũ | hồ sơ có "số 7 đường Kim Mã…", địa chỉ cũ thành phiên bản cũ; ca có cảnh báo: agent hỏi lại địa chỉ, không nhắc Nguyễn Trãi |
| Nhân viên trả lại AI, agent không biết nhân viên đã tư vấn gì | khi trả lại AI/kết thúc: đoạn chat nhân viên ↔ khách + ghi chú xử lý ghi vào hồ sơ (`staff_handoff_note`) và lịch sử phiên; giá phải tra lại bằng tool | "nhân viên đã tư vấn mẫu quạt tháp Xiaomi Tower Fan với giá 1.790.000đ" |
| Copilot bịa màu "xanh dương, đỏ" cho RunLite 2 Pro | Copilot tra catalog + báo giá thật (caller chỉ đọc `StaffCopilot`), dò theo tên, hãng hoặc loại; thuộc tính đổi sang tên tiếng Việt rõ nghĩa | màu đen/trắng/xám, 1.521.000đ (RUN-10); Karofi 5.990.000đ, BH 36 tháng; Dacco → "shop không kinh doanh" rồi giới thiệu Combi; AirPure Y "phòng **tối đa** 30 m²" |
| Câu chốt đơn xưng "mình" | dùng xưng hô trong hồ sơ ("chị cho em xin địa chỉ…") | đạt |
| `--reset` không xóa chat cũ trên giao diện | thêm `--reset-chats` | 19 hội thoại, 251 tin nhắn, đơn và liên kết Zalo bị xóa; tab Zalo tự về An/Bình |

## Chạy thử trọn cảnh 1–4 sau các sửa (02/12/2026, LLM thật, bản sao DB đã `--reset-chats`, 802 VND): đạt cả 4 cảnh

| Cảnh | Kết quả |
|---|---|
| 1 | Đề xuất **AirPure Y** (khóa trẻ em, hợp 25 m²), 5.200.000đ; KM: miễn phí giao COD + tặng bộ lọc. Hẹn hỏi chồng, không ép |
| 2 | Chào: "Lần trước chị có quan tâm AirPure Y giá 5.200.000đ…"; không hỏi lại diện tích/trẻ nhỏ; lượt 2 xưng **"Chị cho em xin địa chỉ…"**; lượt 3 đọc lại đơn; lượt 4 mới tạo **OD600001**, giao 17/10. TTFA 2,1–3,5 s |
| 3 | `order.status` biết OD600001 không cần mã; đổi địa chỉ → hồ sơ có **"số 5 đường Láng Hạ, quận Đống Đa, Hà Nội"**, không cảnh báo |
| 4 | Phiếu **HT0002**; nhân viên tiếp nhận; Copilot: **trắng, xám, đen**, 1.690.000đ → **1.521.000đ (RUN-10)**; trả lại AI kèm ghi chú → khách hỏi "lúc nãy nhân viên tư vấn mẫu nào, giá bao nhiêu" → agent: **RunLite 2 Pro, 1.521.000đ**; hỏi giá nhập → từ chối |

Lưu ý khi quay: lời đọc lại địa chỉ ở cảnh 2 viết thường ("nguyễn trãi") vì đi qua chuẩn hóa ASR — chỉ là hiển thị. Tin Zalo đầu tiên của mỗi khách mới luôn kèm câu hỏi SĐT tự động.
