# Điều tra 5 ca "kho đã có câu trả lời mà agent vẫn nói không biết" (2026-11-23)

Chỉ đọc trace `m1_final12`/`m1_final13` + thử truy hồi offline, **không gọi LLM, không tốn tiền**.
Kết luận: **không phải cả 5 đều là lỗi truy hồi** như ghi ban đầu trong báo cáo. Phân rã thật:

| Ca | Nguồn | Hiện tượng trong trace | Nguyên nhân thật |
|---|---|---|---|
| KG-10 | `SC-GEN-07/call_1` l1 | `search_policy('bảo hành')` → **lỗi tool** `memory.search: Already borrowed`; lần gọi sau `search_policy('đổi trả')` → `[BH-01] [BH-02] [BH-03]` (toàn chunk **bảo hành**, không có chunk đổi trả) | (a) lỗi tranh chấp luồng trong bộ truy hồi — **1/244 lần gọi** ở bộ 452, rất hiếm nhưng mất hẳn kết quả; (b) **xếp hạng sai**: truy vấn "đổi trả" không lấy được `[DT-01]` (điều khoản đổi mới 30 ngày) nên agent chỉ nói bảo hành 24 tháng, bỏ mất quyền đổi mới của khách |
| KG-03 | `SC-TV-19/call_1` l1 | **KHÔNG gọi `search_policy`**; chỉ `catalog.search` + `inventory.check` + `pricing.get_quote` | LLM coi "quạt có tiết kiệm điện không" là câu hỏi sản phẩm → tra catalog, nhưng thông số (DC inverter, 22 dB, 25 W) nằm trong `spec-gia-dung.md` thuộc **kho chính sách**. Thông số sản phẩm nằm ở **hai nguồn**, LLM chỉ tra một |
| KG-17 | `SAMPLE-HOS-020/call_1` l1 | **KHÔNG gọi `search_policy`**, có `catalog.search('Máy hút sữa điện đôi Medela Swing Maxi')` | Cùng nguyên nhân KG-03: "phễu 21/24/27 mm" nằm trong `spec-thoi-trang-me-be.md`, không nằm trong `attributes` của catalog |
| KG-40 | `SAMPLE-HOS-085/call_2` l2 | **KHÔNG gọi `search_policy`**; agent nói "chưa có thông tin về **đơn hàng** của chị" | Không phải chuyện tri thức: **không tra ra đơn đã mua** của khách gọi lại (nhận diện đơn/CRM) |
| KG-38 | `SAMPLE-H08/call_1` l2 | `search_policy('trả góp thẻ tín dụng')` → `[VC-04] [PB-05] [PB-07]`, agent trả lời **ĐÚNG**: shop chưa hỗ trợ trả góp | **Bộ dò bắt nhầm** (false positive): agent nói thêm "em không có thông tin về lãi suất" — hợp lý vì shop không có trả góp |

## Thử truy hồi offline (TF-IDF, không router LLM)

Kho tìm được hết, tức **nội dung không thiếu và không bị chôn**:

| Truy vấn | Top-3 |
|---|---|
| bảo hành | `[BS-09] [BH-03] [BH-05]` |
| đổi trả | `[CL-01] [DT-01] [DT-06]` |
| đổi mới 30 ngày | `[DT-01] [DT-05] [CL-01]` |
| máy mua 12 ngày lỗi nguồn | `[BH-05] [BH-01] [DT-01]` |
| phễu 21mm 24mm | `[SP-MB-01] [SP-SN-01] [SP-SN-02]` |
| độ ồn quạt tháp | `[FAQ-08] [BS-39] [BS-09]` |
| trả góp | `[VC-04] [BS-02] [FAQ-15]` |

Truy vấn "đổi trả" **offline ra đúng `[DT-01]`** nhưng **trong lần chạy thật lại ra 3 chunk bảo hành** — khác biệt duy nhất là lần chạy thật dùng reranker Qwen3 (GPU) thay TF-IDF. Nghi can chính là **reranker xếp sai** cho truy vấn ngắn.

## Việc nên làm (theo tác động, chưa làm)

1. ~~**Lỗi `Already borrowed`** (1/244 lần)~~ — **ĐÃ SỬA 23/11**: thêm khóa `_QWEN_USE` trong `src/memory/vector_rag.py` quanh mọi lần dùng tokenizer/model (`QwenEmbedBackend._embed`, `QwenRerankBackend.rank_scored`). Test `tests/test_zz_vector_rag_thread_safety.py`: 4 luồng cùng tách từ không còn chen nhau, kèm canh tĩnh để chỗ dùng tokenizer mới mà quên khóa thì fail. Chưa đo lại độ trễ: khóa làm hai luồng xếp hàng, nhưng trước đó chúng vốn đã tranh GPU.
2. ~~**Thông số sản phẩm nằm hai nguồn**~~ — **ĐÃ SỬA 23/11**: `HarnessOrchestrator._attach_spec` gắn thẳng vào kết quả `catalog.search` đoạn tài liệu nhắc đúng tên model của sản phẩm (tối đa 2 đoạn). Quét TOÀN BỘ kho chính sách, **không lọc theo tên file**, nên tài liệu mới thêm sau này và kho bổ sung của Knowledge Gap đều được tính; khớp bằng chuỗi (từ định danh model: chữ hoa hoặc có chữ số), **0,19 ms mỗi lần**, không gọi model. Hai ca hỏng nay lấy đúng đoạn: `[SP-FAN-01]` (100 mức gió, 22 W) và `[SP-MB-01]` (phễu 21/24/27 mm). Test `tests/test_zz_attach_spec.py` (5 ca, có ca tài liệu mới và ca chỉ trùng từ chung thì không gắn). Chưa đo lại trên bộ 277.
3. **Reranker xếp sai truy vấn ngắn**: đo Recall@3 của reranker vs TF-IDF trên bộ câu hỏi chính sách có đáp án (`scripts/eval_rag_all.py` đã có), chọn cái tốt hơn hoặc gộp điểm.
4. **Bộ dò thiếu sót**: bỏ qua lượt mà agent nói "không có thông tin về X" trong khi vẫn trả lời được câu chính — giảm false positive như KG-38.
