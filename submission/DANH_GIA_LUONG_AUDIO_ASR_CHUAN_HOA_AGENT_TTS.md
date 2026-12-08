# Đánh giá luồng audio: nghe, chuẩn hóa, xử lý và đọc lại

> Đây là đánh giá trước bản sửa. Xem [kết quả cải thiện audio](KET_QUA_CAI_THIEN_AUDIO_ASR_AGENT_TTS.md) để biết các lỗi đã xử lý, kiểm thử và giới hạn hiện tại.

Ngày kiểm tra: 05/12/2026. Phạm vi: mã nguồn hiện tại, thử các câu chuẩn hóa và nhận dạng thật ba file giọng người có trong dự án. Không sửa mã xử lý trong lần đánh giá này.

## Kết luận

Hệ thống có chuẩn hóa lời nói sang dạng viết, nhưng chưa đầy đủ và có lỗi làm hỏng dữ kiện. Không nên quy toàn bộ hiện tượng nghe kém cho model nhận dạng. Có ít nhất ba nhóm nguyên nhân khác nhau: đoạn âm thanh đưa vào model không đầy đủ, model nghe sai từ, và hậu xử lý biến câu nghe đúng thành văn bản sai.

Lỗi có tác động nghiệp vụ rõ nhất đã tái hiện là bước sửa tên sản phẩm làm mất dấu phân cách số tiền, khiến bộ trích ngân sách không nhận được giá trị. Ngày tháng và biến thể cách đọc số điện thoại cũng còn lỗi. Phần đọc lại hiện chưa có lớp quy tắc của ứng dụng để kiểm soát cách phát âm dữ kiện nghiệp vụ.

## Luồng thực tế

| Bước | Thành phần đang chạy | Nhận xét |
|---|---|---|
| Thu âm | Trình duyệt lấy microphone mono, bật khử vọng, giảm nhiễu và tự điều chỉnh âm lượng | Có cấu hình đầu vào; chưa đo chất lượng microphone đang dùng |
| Tách lượt | [VAD - (Voice Activity Detection) - phát hiện đoạn có tiếng nói] theo năng lượng ở trình duyệt | Ngưỡng mở tiếng 120 ms, chốt sau im 700 ms, bỏ lượt ngắn dưới 400 ms |
| Đóng gói | Đưa về âm thanh mono 16 kHz trước khi gửi máy chủ | Lấy trung bình mẫu để hạ tần số; chưa kiểm chứng chất lượng bộ chuyển đổi này bằng phép đo âm học |
| Nhận dạng | [ASR - (Automatic Speech Recognition) - tự động chuyển âm thanh thành văn bản] Gipformer qua sherpa-onnx | Đường chính dùng nhận dạng từng đoạn hoàn chỉnh, giải mã greedy; chưa thấy cấu hình tăng trọng số từ chuyên ngành ở recognizer |
| Lọc tiếng lần hai | Silero kết hợp năng lượng khi dùng cấu hình auto và model Silero hiện có | Bỏ khoảng lặng và chia đoạn dài trước nhận dạng |
| Hậu xử lý | `clean_live_transcript` gọi `normalize_transcript`, rồi sửa tên hàng theo catalog | Có [ITN - (Inverse Text Normalization) - chuyển dạng đọc thành dạng viết như “năm triệu” thành “5.000.000”], nhưng bằng luật và còn lỗi |
| Chuẩn hóa đầu vào agent | `pipeline._process` gọi `RequestNormalizer.normalize` lần nữa | Không phải thiếu bước chuẩn hóa; hiện có nhiều lớp nối tiếp nhưng chưa giữ bất biến dữ kiện xuyên các lớp |
| Xử lý | Agent nhận văn bản đã qua các bước trên, đọc bộ nhớ và gọi công cụ theo chính sách | Agent không còn thấy âm thanh gốc để khôi phục từ đã bị cắt hoặc đoán chắc địa danh bị nghe sai |
| Phát giọng | Chia câu, gọi [TTS - (Text-to-Speech) - tổng hợp giọng nói từ văn bản] VieNeu; lỗi thì dùng giọng trình duyệt | Câu chữ được truyền vào bộ tổng hợp. Chưa thấy lớp riêng của ứng dụng đảm bảo cách đọc tiền, mã đơn và mã sản phẩm |

`turn_stream` là đường trả sự kiện và giọng nói theo phần. Nó không có nghĩa recognizer đang nghe liên tục từng khung âm thanh và cập nhật bản chép lời thời gian thực.

## Những lỗi đã tái hiện trực tiếp

### 1. Sửa tên hàng làm mất số tiền — mức ưu tiên cao nhất

Đầu vào không có tên sản phẩm:

> ngân sách của tôi năm triệu rưỡi

Kết quả: `ngân sách của tôi 5.500.000`; bộ trích ghi được `budget_vnd = 5500000`.

Chỉ thêm tên hàng ở cuối:

> ngân sách của tôi năm triệu rưỡi mua ai pua y

Kết quả: `ngân sách của tôi 5 500 000 mua AirPure Y`; bộ trích số tiền trả danh sách rỗng, không ghi được ngân sách.

Nguyên nhân: `canonical_products` dựng lại toàn câu từ các token đã bỏ dấu câu. Dấu chấm trong `5.500.000` cũng bị bỏ. Do đó bước sửa tên hàng làm thay đổi một dữ kiện không liên quan. Bộ chuẩn hóa chạy tiếp sau đó chưa sửa được chuỗi `5 500 000`.

Tệp liên quan: `src/channels/live_asr.py:41`, `src/channels/asr_entities.py:38`, `src/common/money.py`. Đây là lỗi hậu xử lý đã xác nhận, không phải bằng chứng model nghe sai số tiền.

### 2. Chuẩn hóa ngày tháng có thể tạo kết quả sai

Đầu vào:

> ngày mùng một tháng một năm hai nghìn không trăm hai mươi bảy

Kết quả thực tế: `ngày mùng 1 tháng 8.027`.

Kỳ vọng về ý nghĩa là ngày 01/01/2027. Luật xử lý số chưa phân biệt đủ vai trò “tháng”, “năm” trong ngày tháng với các từ thuộc cụm số. Không thể coi chuỗi sau chuẩn hóa là dữ kiện đáng tin chỉ vì đã đổi thành chữ số.

### 3. Cách đọc “tư” làm hỏng số điện thoại

Đầu vào:

> số điện thoại không chín tám bốn bảy hai sáu bảy một tư

Bước ghép chữ số tạo `098472671 tư`, vì bảng đọc chữ số điện thoại chưa nhận “tư” là 4. Bước che dữ liệu tiếp theo biến đoạn chín chữ số thành `<ID_1>`, kết quả cuối là `số điện thoại <ID_1> tư` và không có thực thể số điện thoại.

Cùng câu kết thúc bằng “bốn” được nhận đúng thành `0984726714`. Như vậy không chỉ là lỗi nghe; ngay một cách nói phổ biến được chép đúng bằng chữ cũng chưa được xử lý đúng.

### 4. Địa chỉ, mã đơn và chữ viết tắt chưa được chuyển đầy đủ

Các ví dụ thực tế:

| Dạng đọc đầu vào | Kết quả sau chuẩn hóa | Đánh giá |
|---|---|---|
| “số nhà mười hai phường bảy quận ba” | Vẫn giữ số bằng chữ | Chưa chuẩn hóa số trong địa chỉ |
| “mã đơn ô đê không không một hai ba bốn” | Vẫn giữ dạng đọc | Đường trực tiếp chưa đổi thành mã đơn dạng viết |
| “b hai b” | Vẫn `b hai b` | Chưa đổi về `B2B` |
| “bảo hành ba mươi sáu tháng” | `bảo hành 36 tháng` | Có xử lý đúng |
| “phòng hai mươi lăm mét vuông” | `phòng 25 mét vuông` | Có xử lý đúng, lấy được diện tích 25 |
| “ran lai hai pro …” | `RunLite 2 Pro …` | Có sửa tên hàng trong phạm vi alias |

`extract_hypothesis_entities` có một số quy tắc riêng cho đo đánh giá, như mã đơn. Không nên lấy việc bộ đánh giá trích được thực thể làm bằng chứng rằng văn bản đi qua luồng gọi trực tiếp đã được chuẩn hóa tương đương.

## Thử model thật trên giọng người

Đã chạy Gipformer local, hai luồng xử lý, auto chọn Silero kết hợp năng lượng. Mỗi vùng chọn file đầu tiên tồn tại trong manifest có câu đối chiếu dài 8–38 từ. Đây là kiểm tra điểm, không phải phép đo đại diện cho ba vùng.

| File | Nhận dạng quan sát được | Chuẩn hóa quan sát được |
|---|---|---|
| `Customer_human/North_female/id_T06_Luot_2.m4a` | Khớp câu đối chiếu về yêu cầu nối bộ phận kỹ thuật | Câu giữ nguyên, phù hợp |
| `Customer_human/Middle_male/id_T04_Luot_2.m4a` | Ra “b hai b” trong câu chuyển chuyên viên dự án | Vẫn “b hai b”, chưa về `B2B` |
| `Customer_human/South_female/id_T05_Luot_2.m4a` | Có “đồng ơn” thay vị trí câu đối chiếu “luôn”, “lê văn sĩ”, “phú nhận” thay “Lê Văn Sỹ, Phú Nhuận” | Tiền đổi được thành `600.000`, nhưng địa chỉ vẫn sai và “ba mươi bốn” chưa thành 34 |

Ba file dài lần lượt khoảng 4,69 s, 9,98 s và 8,64 s. Thời gian giải mã quan sát được khoảng 0,07–0,13 s; con số này không bao gồm toàn bộ thời gian thu câu, truyền mạng, agent và đọc ra tiếng. Không dùng nó để kết luận độ trễ toàn cuộc gọi.

Văn bản đối chiếu của bộ giọng người được lấy từ kịch bản mẫu; lần này chưa nghe và gán lại nhãn thủ công cho từng bản thu. Có thể có khác biệt giữa lời người thu thực sự nói và lời trong kịch bản. Không tính tỷ lệ lỗi đại diện từ ba mẫu này.

## Các vấn đề của luồng nghe theo mã nguồn

1. **Bỏ phần nói khi đang xử lý:** `onFrame` trả ngay nếu `callState === "busy"`. Nếu khách nói sửa thông tin lúc agent đang xử lý, các khung đó không được giữ lại cho lượt sau. Đây là hành vi thấy rõ trong mã; chưa đo trên microphone của người dùng.
2. **Ngắt lời còn phụ thuộc trạng thái:** có nhánh phát hiện nói chen và dừng phát âm, nhưng nhánh `busy` nằm trước nó. Trong lúc luồng trả lời còn đang nhận, không thể mặc định mọi thời điểm đang phát giọng đều ngắt lời được.
3. **Câu ngắn dễ bị loại:** yêu cầu tối thiểu 400 ms có thể bỏ những câu ngắn như “dạ”, “không”, “đúng”. Chưa đo xác suất mất câu trên microphone thực tế nên đây là rủi ro từ thiết kế, không phải số lỗi đã đo.
4. **Tách tiếng hai lần:** trình duyệt đã cắt theo im lặng, máy chủ lại lọc và chia đoạn. Cấu hình này cần kiểm tra phần đầu/cuối âm tiết, tiếng nhỏ và các khoảng ngập ngừng trong một số điện thoại dài.
5. **Thiếu thông tin độ tin cậy ở đường gọi:** đường chính lấy chuỗi từ `transcribe_audio`; dữ liệu đoạn và mốc từ của `transcribe_detail` không được dùng để quyết định hỏi lại ở đường này. Không có cổng rõ ràng kiểu “số chưa chắc thì chưa cập nhật slot”.

## Đánh giá phần đọc ra

Phần tổng hợp có engine local, có phương án dự phòng và có chia câu để phát dần. Tuy nhiên, lớp ứng dụng chuyển câu sang `engine.infer` mà chưa có một bản “văn bản dành để đọc” riêng với quy tắc cho số tiền, mã đơn, mã sản phẩm, đơn vị và chữ viết tắt.

Không khẳng định VieNeu hoàn toàn không chuẩn hóa bên trong; lần này chưa đánh giá phần xử lý nội bộ của thư viện hoặc nghe thử giọng sinh ra. Kết luận giới hạn ở việc ứng dụng chưa kiểm soát và kiểm chứng riêng cách đọc các dữ kiện nghiệp vụ. Vì vậy cũng không được coi “có tiếng đọc ra” là đã đọc đúng số.

## Vì sao kết quả đánh giá cũ có thể khác cảm nhận khi dùng?

Báo cáo `docs/ASR_WER_2026-11-22.md` ghi bộ chính 241 file đều được sinh bằng giọng tổng hợp, với [WER - (Word Error Rate) - tỷ lệ lỗi từ] của Gipformer auto là 9,6% và độ đúng thực thể số tiền 97,4%. Đây là số lịch sử trên bộ đó, không phải số vừa đo lại trên microphone hoặc bộ giọng người.

Ngay báo cáo đó cũng ghi điểm yếu số điện thoại giọng Trung là 1/6, với cỡ mẫu nhỏ. Không nên dùng độ đúng số tiền trên bộ tổng hợp để khẳng định mọi dữ kiện như địa chỉ, tên riêng hoặc số điện thoại đều nghe tốt trong cuộc gọi trực tiếp.

Sáu kiểm tra có sẵn về hậu xử lý, khóa luật và công cụ đánh giá giọng người chạy đạt trong lần rà soát. Chúng chưa bắt được các lỗi tiền kèm tên hàng, ngày tháng và biến thể số điện thoại vừa tái hiện. Việc kiểm tra đạt không chứng minh độ bao phủ hiện tại đã đủ.

## Thứ tự cải thiện đề xuất

| Ưu tiên | Việc cần làm | Mục đích |
|---|---|---|
| 1 | Sửa tên hàng bằng vị trí ký tự, giữ nguyên phần ngoài đoạn thay; kiểm tra tiền, số điện thoại và ngày không bị đổi sai giữa các lớp | Ngăn dữ kiện nghe đúng bị hậu xử lý làm hỏng |
| 2 | Tách luật theo loại số: tiền, số điện thoại, ngày tháng, địa chỉ, mã đơn; cách đọc mơ hồ phải để chờ xác nhận | Tránh dùng một bộ ghép số cho mọi ngữ cảnh |
| 3 | Giữ/buffer phần nói khi agent đang xử lý; kiểm tra câu xác nhận ngắn và nói chen | Tránh mất âm thanh trước khi tới model |
| 4 | Giữ bản chép lời thô, bản chuẩn hóa, các đoạn thay đổi và lý do thay; kiểm tra slot quan trọng trước khi ghi | Truy tìm được lỗi nằm ở nghe hay sửa chữ, không để agent đoán âm thầm |
| 5 | Đo trên bộ giọng người mới và bản thu từ đúng đường microphone hiện tại, chấm riêng tiền/số/ngày/địa chỉ/tên hàng | Có căn cứ quyết định điều chỉnh hoặc thay recognizer |
| 6 | Tạo văn bản dành riêng cho đọc ra và kiểm thử cách đọc dữ kiện của engine hiện dùng | Khách nghe đúng thông tin đã được kiểm tra |

Chưa có đủ bằng chứng để kết luận phải thay model ngay. Nên sửa các lỗi tiền/ngày/số đã tái hiện và đo lại trước; nếu bỏ qua chúng thì model nghe tốt hơn vẫn có thể bị cùng hậu xử lý làm hỏng.

## Bằng chứng lưu lại

- `runs/audio_audit_2026-12-05/actual_asr_samples.json`: ba kết quả nhận dạng thật, văn bản đối chiếu và thời gian.
- `runs/audio_audit_2026-12-05/normalization_probes.json`: các câu thăm dò chuẩn hóa, đầu vào agent và kết quả trích ở ca tiền kèm sản phẩm.
- Các điểm mã chính: `api/call_routes.py:341`, `src/channels/live_asr.py:41`, `src/channels/asr_entities.py:38`, `src/channels/normalizer.py:451`, `ui/channels/hotline/app.js:468`, `src/channels/offline_asr.py:279`, `src/channels/tts.py:81`.

Không gọi mô hình ngôn ngữ trả phí, không gửi tin ra kênh ngoài và không sửa dữ liệu khách trong lần đánh giá này. Chưa kiểm tra microphone trực tiếp, chất lượng phát giọng bằng nghe thủ công hoặc phiên ứng dụng đang chạy; cấu hình của tiến trình ứng dụng có thể khác cấu hình phép thử local này.
