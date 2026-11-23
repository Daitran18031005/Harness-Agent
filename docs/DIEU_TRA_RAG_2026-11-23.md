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
3. ~~**Reranker xếp sai truy vấn ngắn**~~ — **ĐÃ ĐO 23/11, KHÔNG ĐỔI GÌ** (`scripts/eval_rag_all.py`, offline, không gọi LLM; số thô `runs/rag_cmp_1123/`). Reranker **tốt hơn TF-IDF ở mọi cột**, nên nghi ngờ ban đầu của tôi sai:

| Cách tìm | Recall@3 (60 câu BTC) | Recall@3 câu teencode | 94 lời gọi thật (top-3 trúng) | ms p50 |
|---|---:|---:|---:|---:|
| TF-IDF | 72,9 % | 40,7 % | 45/94 (48 %) | 35 |
| **Qwen3 reranker** | **86,4 %** | **81,4 %** | **61/94 (65 %)** | 200 |
| router LLM + TF-IDF (bản 11/11) | 79,7 % | — | 52/92 (57 %) | — |

**Nhưng tái lập được đúng ca KG-10**, và nguyên nhân không phải "truy vấn ngắn" mà là **ghép ngữ cảnh** (`POLICY_QUERY_CONTEXT`: hệ thống tìm bằng `"<từ khóa LLM> | <lời khách>"`):

| Truy vấn | TF-IDF | Reranker |
|---|---|---|
| `đổi trả` (không ghép) | `[CL-01] [DT-01] [DT-06]` | `[DT-07] [QT-03] [CL-01]` |
| `đổi trả \| "máy mới mua 12 ngày không lên nguồn"` | `[FAQ-02] [BH-01] [DT-01]` | **`[BH-01] [BH-02] [BS-19]`** ← mất hết đoạn đổi trả |

Lời khách lấn át từ khóa: khách kể triệu chứng hỏng nên cả ba đoạn đều về bảo hành, `[DT-01]` (đổi mới 30 ngày) rơi khỏi top-3.

**Thử cách sửa — không nhận:** chạy hai lần tìm rồi hợp top-2 của "từ khóa" với top-2 của "lời khách" trên đúng 94 lời gọi thật: **59/94 (62 %), kém bản đang dùng 61/94 (64 %)** và tốn gấp đôi thời gian. Nên **giữ nguyên**. Hướng còn mở cho M2: giữ ngữ cảnh nhưng ép mỗi truy vấn tìm trong đúng nhóm tài liệu mà từ khóa chỉ tới.
4. ~~**Bộ dò thiếu sót bắt nhầm**~~ — **ĐÃ XỬ LÝ 23/11, nhưng KHÔNG lọc cứng**. Thử đúng ý tưởng "giữ mục nào thuộc cuộc bị chấm TRƯỢT hoặc gặp ≥ 2 lần", đo trên 47 ứng viên đã có quyết định tay:

| Cách | Còn lại | Trong đó đáng duyệt | Rác bỏ được |
|---|---:|---:|---:|
| không lọc (hiện tại) | 47 | 9 | 0 |
| lọc cứng (trượt HOẶC seen ≥ 2) | 31 | **5** (mất 4) | 12/38 |
| chỉ `seen ≥ 2` | 4 | 3 | 37/38 (nhưng sót 6 mục tốt) |

Lọc cứng **làm mất 4/9 mục đáng duyệt** mà chỉ bỏ được 12 rác: vì ba nhóm HOS/OOD/SEC trượt rất nhiều do **luật chấm của chính nhóm** (218 cuộc trượt), nên tín hiệu "cuộc trượt" giữ lại toàn rác; ngược lại nhiều thiếu sót thật nằm trong cuộc vẫn chốt đơn thành công. Nên chuyển sang **xếp thứ tự duyệt** (`knowledge_gap.triage`): `seen` giảm dần, rồi tới lượt thuộc cuộc bị chấm trượt — người duyệt đọc từ trên xuống và dừng khi thấy toàn rác, **không mục nào bị bỏ**. Đúng tinh thần triage của [active learning cho RAG](https://arxiv.org/pdf/2502.09073).

## Phụ lục — thử gộp nhiều dạng truy vấn (23/11, offline, 94 lời gọi thật)

Câu hỏi: ghép ngữ cảnh làm lạc chủ đề, vậy gộp nhiều dạng truy vấn có cứu được không? Đo trên đúng 94 lời gọi `search_policy` thật, reranker Qwen3, trúng = top-3 chứa đoạn vàng:

| Cách | Trúng | Ghi chú |
|---|---:|---|
| 1. chỉ từ khóa LLM | 43/94 (45 %) | |
| 2. chỉ lời khách | 54/94 (57 %) | |
| **3. ghép "từ khóa \| lời khách" (đang dùng)** | **61/94 (64 %)** | |
| 4. RRF(từ khóa, lời khách) | 51/94 (54 %) | kém hẳn |
| 5. RRF(ghép, từ khóa) trọng số 1,0/0,5 | 61/94 (64 %) | hòa |
| 6. ghép (top-3) + bù 2 đoạn của truy vấn chỉ-từ-khóa | 63/94 (67 %) | hơn 2 ca, nhưng 5 đoạn/lần và **thêm một lần xếp hạng ≈ 200 ms** |

Khớp với tài liệu: gộp hạng (RRF) qua nhiều cách viết lại **không chắc hơn** một truy vấn tốt (ICR, arXiv 2509.05100), còn nối cả lịch sử hội thoại là cách mong manh nhất khi chủ đề đổi (TREC CAsT 2020).

**Quyết định: giữ nguyên cách 3.** Cách 6 chỉ hơn 2/94 ca mà phải trả thêm ~200 ms cho mỗi lần tra chính sách — `search_policy` nằm trước token đầu tiên ở ~10 % số lượt, nên đó là rủi ro trực tiếp cho TTFT p95 (đang 2,73 s, ngưỡng 3 s). Và cách 6 **không cứu được chính ca KG-10**: truy vấn chỉ-từ-khóa `"đổi trả"` với reranker cũng không ra `[DT-01]`.

## Phụ lục 2 — thử "lọc lịch sử chọn lọc" (23/11, offline, 94 lời gọi thật)

Ý tưởng theo tài liệu hội thoại–truy hồi: đừng ghép CẢ lời khách vào truy vấn, chỉ ghép phần liên quan, để từ khóa không bị lời kể lấn át. Không tốn thêm độ trễ vì các phần này đều có sẵn trong lượt.

| Cách ghép ngữ cảnh | Trúng (top-3) |
|---|---:|
| **V0 — cả lời khách (đang dùng)** | **61/94 (65 %)** |
| V1 — trích dẫn của bộ đọc LLM (thiếu thì dùng cả câu) | 54/94 (57 %) |
| V2 — chỉ các câu HỎI của khách (có dấu `?` hoặc từ để hỏi) | 61/94 (65 %) |
| V3 — chỉ câu cuối của khách | 60/94 (64 %) |

**Không cách nào hơn bản đang dùng → giữ nguyên, không sửa mã.** Ghi nhận để khỏi thử lại:

- **V1 thua rõ** vì trích dẫn của bộ đọc là bằng chứng cho *ý định mua* (đồng ý, số lượng, địa chỉ, người nhận), không phải cho *câu hỏi chính sách*; và chỉ 66/94 lượt có trích dẫn, phần còn lại rơi về cả câu.
- **V2 hòa**: phần lớn lượt khách chỉ có một câu, lọc hay không cũng vậy. Riêng ca KG-10 lời khách là câu kể ("máy mới mua 12 ngày tự nhiên không lên nguồn") — không có dấu hỏi nên lọc giữ nguyên cả câu, **không cứu được ca đó**.
- Kết luận chung với phụ lục 1: trên bộ dữ liệu này, mọi cách can thiệp vào truy vấn đều không hơn cách ghép thẳng. Chỗ đáng sửa cho M2 là **truy hồi hiểu ngữ cảnh** (bộ truy hồi tự biết câu hiện tại là trọng tâm) chứ không phải nắn truy vấn.

