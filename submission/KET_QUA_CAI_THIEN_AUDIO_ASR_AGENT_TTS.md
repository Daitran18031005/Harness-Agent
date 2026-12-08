# Kết quả cải thiện luồng audio

Ngày thực hiện: 05/12/2026. Thay đổi cục bộ trong mã nguồn; chưa khởi động lại tiến trình ứng dụng đang dùng và chưa nghiệm thu bằng microphone/loa thực tế.

Luồng gồm [ASR - (Automatic Speech Recognition) - nhận dạng lời nói thành văn bản], agent xử lý và [TTS - (Text-to-Speech) - tổng hợp giọng nói từ văn bản].

## Những gì đã sửa

### 1. Giữ đúng dữ kiện trước khi chuyển cho agent

`canonical_products` chỉ thay đoạn ký tự khớp tên hàng. Phần còn lại của câu được giữ nguyên, gồm dấu phân cách số tiền và dấu câu. Đã kiểm tra cả câu chứa hai sản phẩm và hai giá khác nhau.

Ví dụ đã xác nhận:

| Đầu vào | Kết quả mới | Kiểm tra tiếp trong pipeline |
|---|---|---|
| “ngân sách của tôi năm triệu rưỡi mua ai pua y” | `ngân sách của tôi 5.500.000 mua AirPure Y` | Lưu được ngân sách 5.500.000 |
| “ngày mùng một tháng một năm hai nghìn không trăm hai mươi bảy” | `ngày 01/01/2027` | Không bị lượt chuẩn hóa tiếp theo đổi sai |
| “mùng một tháng một năm hai nghìn không trăm hai mươi bảy” | `ngày 01/01/2027` | Có xử lý cách nói không có từ “ngày” phía trước |
| “số điện thoại không chín tám bốn bảy hai sáu bảy một tư” | `số điện thoại 0984726714` | Lấy được thực thể số điện thoại |
| “giao về ba mươi bốn lê văn sĩ phú nhận” | `giao về 34 lê văn sĩ phú nhận` | Chuyển số nhà, giữ nguyên địa danh đã nghe |
| “mã đơn ô đê không không một hai ba bốn” | `mã đơn OD001234` | Giữ được hai số 0 đầu mã |

Luồng trực tiếp bổ sung chuẩn hóa có phân loại trường trước bộ luật chung. Ngày không hợp lệ hoặc cụm số điện thoại được phát hiện chưa rõ được đánh dấu để yêu cầu đọc lại, không tự bù chữ số hay đoán ngày.

Khi có dấu cần xác nhận, đường gọi hỏi lại bằng câu cố định và chưa chạy agent/công cụ cho lượt đó. Các dữ kiện khác trong câu vẫn nằm trong bản ghi hội thoại; chúng chưa được đưa vào hồ sơ ở lượt phải hỏi lại này. Không ghi thông tin từ bản nhận dạng chạy thử nếu khách nói tiếp và bản thử bị hủy.

Các tệp và hàm thuộc bộ luật đánh giá đã khóa không bị thay đổi; kiểm tra khóa vẫn đạt. Bộ luật trực tiếp mới cần được đo riêng nếu báo cáo chất lượng nhận dạng sau bản sửa.

Đường tải file ghi âm ở trang chat và đường nhận dạng file độc lập cũng dùng chung bước chuẩn hóa này. Văn bản gốc vẫn có trong kết quả nhận dạng để đối chiếu; bản chuẩn hóa được đưa vào ô nhập. Khi gửi một bản audio có dấu ngày/số cần hỏi lại, đường chat cũng chưa chạy agent/công cụ cho lượt đó.

### 2. Thu phần khách nói thêm khi agent đang bận

Đã thay nhánh bỏ âm thanh ở trạng thái bận bằng bộ thu liên tục và hàng đợi:

1. Vẫn nghe và giữ đoạn khách nói khi lượt trước đang xử lý.
2. Khách nói chen thì dừng phần phát cũ và không phát tiếp các đoạn âm thanh cũ đến muộn.
3. Đợi lượt máy chủ hiện tại hoàn tất, rồi xử lý lời nói thêm theo thứ tự.
4. Nếu có nhiều đoạn bổ sung đang chờ, gom vào lượt kế tiếp để giảm các lần xử lý rời rạc.
5. Khi cúp máy, bỏ phần âm thanh đang chờ và không để kết quả cuộc cũ phát sang cuộc mới.

Ngưỡng mở tiếng được đổi từ 120 xuống 80 ms; tối thiểu lời nói từ 400 xuống 200 ms; ngưỡng nói chen từ 250 xuống 180 ms. Vẫn giữ khoảng im 700 ms để chốt câu, tránh tăng tốc bằng cách cắt câu sớm hơn. Các câu trả lời ngắn 240 ms đã được kiểm tra ở lớp thu.

Đây là xử lý nối tiếp nghiệp vụ. Nói chen không hủy một thao tác đặt/sửa đơn đã thực hiện ở máy chủ; lời sửa được chuyển sang lượt sau để xử lý theo trạng thái thực tế.

### 3. Đọc tiền, ngày và mã rõ hơn

Bổ sung bản văn bản dành riêng để đọc, tách khỏi câu chữ hiển thị và lưu hội thoại:

- `5.500.000 đồng` được đọc thành “năm triệu năm trăm nghìn đồng”.
- `01/01/2027` được đọc thành ngày, tháng, năm bằng lời.
- Số điện thoại và mã đơn đọc từng chữ số, giữ số 0 đầu.
- Một số đơn vị và chữ viết tắt được chuyển sang cách đọc tiếng Việt.
- Cùng bản văn bản đọc được dùng cho engine local và giọng trình duyệt khi cần dự phòng.

Đã tạo giọng nói thật cho câu **“Giá 5.500.000 đồng, giao ngày 01/01/2027.”**. File dài 4,08 giây, 48 kHz. Cho model nhận dạng nghe lại file này thu được:

> giá năm triệu năm trăm nghìn đồng giao ngày một tháng một năm hai nghìn không trăm hai mươi bảy

Bản chuẩn hóa thu lại đúng tiền và ngày. Đây là kiểm tra tính nhất quán giữa hai bộ máy, không thay thế chấm chất lượng giọng bằng tai người.

### 4. Giảm khoảng chờ giữa các đoạn đọc

Phần đầu vẫn ngắn để bắt đầu phát sớm. Các phần tiếp theo được chia theo dấu câu và độ dài, mặc định tối đa khoảng 110 ký tự, thay vì để toàn bộ phần còn lại thành một đoạn rất dài. Bộ chia giữ số đi liền đơn vị và tránh kết thúc cụm bằng một số từ nối thông dụng.

Trình duyệt nạp trước đoạn âm thanh kế tiếp trong lúc đoạn hiện tại đang phát. Mốc “bắt đầu nghe” được ghi ở sự kiện phát thực tế, thay vì tính ngay khi đưa đoạn vào hàng đợi.

Máy chủ chuẩn bị lời chào trước khi làm nóng các câu đệm, để các câu đệm không tranh khóa engine với lời chào đầu tiên.

## Kết quả đo trên một mẫu local

Đo cùng một câu trả lời dài, cùng engine đã làm nóng. Cách chia cũ được tái hiện từ thuật toán trước sửa; cả hai phía dùng cùng bộ chuyển văn bản đọc hiện tại để tập trung so sánh việc chia đoạn.

| Chỉ số | Cách chia cũ | Cách chia mới |
|---|---:|---:|
| Số đoạn | 2 | 5 |
| Tạo đoạn đầu | 0,54 giây | 0,58 giây |
| Tạo đoạn ngay sau đoạn đầu | 5,59 giây | 1,10 giây |
| Đoạn tiếp theo tạo lâu nhất | 5,59 giây | 2,22 giây |
| Tổng thời gian tạo giọng | 6,13 giây | 5,71 giây |

Đoạn đầu có thời lượng phát khoảng 1,5 giây. Ở mẫu này, cách chia mới tạo được đoạn kế tiếp trong thời gian đó, giảm nguy cơ phát hết đoạn đầu rồi phải chờ. Không suy rộng phép đo đơn này thành phần trăm tăng tốc toàn hệ thống.

Các số trên không gồm thời gian khách nói, nhận dạng, agent hay mạng. Nạp model từ trạng thái lạnh vẫn mất vài giây; lần tạo file mẫu có cả nạp engine mất khoảng 7,91 giây. Không cam kết độ trễ này biến mất nhờ bản sửa.

## Kiểm chứng

- **63 kiểm tra Python đạt**: chuẩn hóa trực tiếp và file tải lên, giữ dữ kiện qua lần chuẩn hóa tiếp theo, lưu ngân sách thật ở bộ xử lý cuộc gọi, sự kiện trả dần, hỏi lại dữ kiện không rõ, hủy bản thử không ghi tin nhắn, bảo vệ hồ sơ, khóa luật và các bộ trích liên quan.
- **5 kiểm tra JavaScript đạt**: giữ câu ngắn, thu trong khi agent bận, xếp lượt đúng thứ tự, giữ lời sửa, hủy hàng đợi khi cúp máy và nạp trước âm thanh với mốc bắt đầu phát thực tế.
- Kiểm tra cú pháp các tệp Python/JavaScript và kiểm tra khoảng trắng bản sửa đạt.
- Không gọi mô hình ngôn ngữ trả phí hoặc gửi tin ra kênh ngoài trong kiểm thử. Các bài bộ xử lý dùng cơ sở dữ liệu tạm và cổng công cụ nội bộ.

Chưa chạy toàn bộ bộ kiểm thử của dự án. Kiểm tra sự kiện gọi trực tiếp chạy hàm xử lý và bộ sinh sự kiện thật, thay lớp trả kết quả qua mạng bằng bộ thu đồng bộ; không phải một phiên trình duyệt hoàn chỉnh.

## Cách thử trên ứng dụng

Nạp bản mã mới một lần rồi tải lại trang Hotline. Không cần tài khoản web để gọi mới.

1. Nói **“Ngân sách của tôi năm triệu rưỡi, muốn mua ai pua y.”** Kiểm tra bản chữ có `5.500.000`, tên `AirPure Y`, và hồ sơ giữ đúng ngân sách.
2. Nói **“Hẹn gọi lại ngày mùng một tháng một năm hai nghìn không trăm hai mươi bảy.”** Kiểm tra phần nghe thành `01/01/2027`. Việc có được hẹn ngày đó hay không vẫn phải qua quy định lịch của hệ thống.
3. Đọc một số điện thoại đủ mười chữ số, dùng “tư” ở vị trí số 4; kiểm tra không bị che nhầm thành mã dữ liệu đã ẩn.
4. Thử cụm số thiếu: **“Số điện thoại không chín tám bốn bảy hai sáu bảy một.”** Hệ thống phải yêu cầu đọc lại, chưa tự thêm số hoặc chạy nghiệp vụ.
5. Trong lúc agent đang xử lý, nói **“Sửa lại ngân sách của tôi thành sáu triệu.”** Kiểm tra câu này được giữ, xuất hiện ở lượt tiếp theo và không bị bỏ mất.
6. Khi đang phát câu dài, nói **“Khoan đã, tôi muốn hỏi thêm.”** Kiểm tra phần đọc cũ dừng, lời khách được giữ để xử lý.
7. Cúp máy rồi gọi cuộc khác; kiểm tra không phát phần trả lời cũ sang cuộc mới.

Cần thử cả tai nghe và loa ngoài để kiểm tra tiếng vọng thực tế. Phát hiện nói chen vẫn dùng năng lượng âm thanh và cấu hình khử vọng của trình duyệt; chưa có số đo thực tế về nhận nhầm tiếng loa thành tiếng khách sau thay đổi ngưỡng.

## Giới hạn còn lại

Chưa đổi hoặc huấn luyện lại model nhận dạng. Tên riêng, địa danh và chữ số bị model nghe sai nhưng vẫn có dạng hợp lệ vẫn cần cơ chế đọc lại/xác nhận nghiệp vụ. Bộ chuẩn hóa không tự thay “phú nhận” thành “Phú Nhuận” để tránh đoán sai địa chỉ.

Chưa có điểm tin cậy âm học cho mọi từ ở đường gọi. Dấu yêu cầu xác nhận hiện dựa trên những dạng trường mà bộ phân tích nhận biết được, không bảo đảm phát hiện mọi câu thiếu hoặc mọi kiểu nói số.

## Tệp bằng chứng và lệnh chạy lại

- `runs/audio_improvements_2026-12-05/normalization_after.json`
- `runs/audio_improvements_2026-12-05/tts_chunk_benchmark.json`
- `runs/audio_improvements_2026-12-05/tts_probe.json`
- `runs/audio_improvements_2026-12-05/tts_roundtrip.json`
- `runs/audio_improvements_2026-12-05/tts_price_date.wav`

Đo lại các câu chuẩn hóa: `python scripts/probe_audio_improvements.py`.

Đo thêm bằng engine giọng nói local đã cài: `python scripts/probe_audio_improvements.py --tts`.

Kiểm tra phía trình duyệt bằng bộ thu mô phỏng: `node --test tests/test_voice_capture.cjs`.
