# Loan và Dung thay nhau gọi trên cùng số điện thoại


Mục tiêu: chạy Loan → Dung → Loan → Dung trên cùng một máy chủ đang mở. Chỉ kết thúc từng cuộc bằng nút **Cúp máy**, rồi bấm **Gọi** để bắt đầu cuộc tiếp theo. Không tắt máy chủ, không sửa cơ sở dữ liệu giữa các cuộc, không đổi biến môi trường.

## 1. Chuẩn bị một lần

1. Nạp bản mã nguồn mới một lần nếu máy chủ đang chạy bản cũ.
2. Mở trang gọi hotline `/ui/channels/hotline/` trên ứng dụng đang chạy.
3. Nhập số `0958421083`. Để trống ô **Tên khách**.
4. Dữ liệu nguồn hiện có hai hồ sơ: Loan `C034`, Dung `C035`, cùng số trên. Không cần tạo lịch sử chat trước: hai cuộc đầu sẽ tạo thông tin cần kiểm tra. Đây là hai hồ sơ đã đăng ký, không phải hai người mới được hệ thống tự tạo chỉ từ lời nói.
5. Trong trang **Call Brief**, xem tên và ngân sách sau khi xác nhận. Phần này là bản tóm tắt phục vụ kiểm tra của người vận hành.

## 2. Cuộc thứ nhất — Loan tạo thông tin riêng

1. Bấm **Gọi**.
2. Nói: **“Cho tôi hỏi giá sản phẩm.”**
3. Khi chưa biết người gọi là ai, hệ thống phải hỏi xác nhận tên; không được kể ngân sách hay lịch sử riêng của một trong hai người. Câu hỏi do mã nguồn bổ sung khi cần: **“Số máy này đang có hai thành viên cùng đăng ký, anh/chị cho em xin phép xác nhận tên mình để em hỗ trợ đúng thông tin ạ?”** Nếu mô hình đã hỏi tên thì câu chữ có thể khác.
4. Nói: **“Tôi là Loan đây. Ngân sách của tôi năm triệu đồng.”**
5. Mở **Call Brief**: tên Loan, hồ sơ `C034`, ngân sách `5.000.000` đồng.
6. Nói thêm: **“Tôi cần tư vấn thêm.”** Hệ thống phải tiếp tục giữ người gọi là Loan, không bắt khai tên lại trong cùng cuộc.
7. Bấm **Cúp máy**. Giữ nguyên máy chủ và trang trình duyệt.

## 3. Cuộc thứ hai — Dung dùng cùng số

1. Giữ nguyên `0958421083`, ô tên vẫn trống. Bấm **Gọi**.
2. Nói: **“Cho tôi hỏi giá sản phẩm.”**
3. Hệ thống phải hỏi xác nhận tên lại. Đây là cuộc mới; không được tự gọi người đang nói là Loan hay đọc ngân sách năm triệu.
4. Nói: **“Tôi là Dung đây. Ngân sách của tôi tám triệu đồng.”**
5. Mở **Call Brief**: tên Dung, hồ sơ `C035`, ngân sách `8.000.000` đồng.
6. Nói thêm: **“Tôi cần tư vấn thêm.”** Người gọi vẫn phải là Dung.
7. Bấm **Cúp máy**. Không tắt máy chủ.

## 4. Cuộc thứ ba — Loan quay lại và kiểm tra nhớ đúng

1. Vẫn số cũ, ô tên trống. Bấm **Gọi**.
2. Nói: **“Cho tôi hỏi giá sản phẩm.”** Hệ thống phải hỏi tên trước khi sử dụng hồ sơ riêng.
3. Nói: **“Tôi là Loan đây.”** Lần này **không nói lại ngân sách**.
4. Mở **Call Brief**: Loan `C034`, ngân sách vẫn `5.000.000` đồng. Nếu hiện tám triệu thì thất bại.
5. Có thể hỏi: **“Ngân sách tôi đã nói là bao nhiêu?”** Kết quả dữ liệu phải là năm triệu; kiểm tra thêm câu trả lời thực tế trên ứng dụng.
6. Bấm **Cúp máy**.

## 5. Cuộc thứ tư — Dung quay lại

1. Bấm **Gọi** với số cũ và ô tên trống.
2. Nói: **“Cho tôi hỏi giá sản phẩm.”** Chờ câu hỏi xác nhận tên.
3. Nói: **“Tôi là Dung đây.”** Không nói lại ngân sách.
4. Mở **Call Brief**: Dung `C035`, ngân sách vẫn `8.000.000` đồng. Nếu hiện năm triệu thì thất bại.
5. Bấm **Cúp máy**. Có thể tiếp tục lặp cuộc Loan rồi Dung theo đúng cách này.

## 6. Điều gì được ghi và giữ lại?

| Thời điểm | Danh tính trong cuộc gọi | Dữ liệu được phép dùng |
|---|---|---|
| Cuộc mới, chưa nói tên | Chưa phân biệt được hai hồ sơ | Bản tóm tắt trung tính; không lấy lịch sử riêng |
| Loan đã nói tên | `C034` trong phạm vi cuộc hiện tại | Hồ sơ Loan; ngân sách ghi vào Loan |
| Dung đã nói tên ở cuộc sau | `C035` trong phạm vi cuộc mới | Hồ sơ Dung; ngân sách ghi vào Dung |
| Cúp máy | Bỏ lựa chọn danh tính của cuộc vừa kết thúc | Thông tin hồ sơ đã ghi vẫn giữ; chốt bản ghi cuộc gọi |
| Người cũ gọi lại | Hỏi tên lại, rồi chọn hồ sơ tương ứng | Đọc lại đúng ngân sách đã lưu cho người đó |

Lựa chọn danh tính được giữ theo số liên hệ, kênh, ngày và mã cuộc gọi; không giữ một lựa chọn chung cho số điện thoại qua mọi cuộc. Mỗi lượt xử lý thành công đã ghi thông tin vào kho nhớ; nút Cúp máy còn chốt cuộc gọi, không phải tắt ứng dụng để ép lưu.

## 7. Mức kiểm chứng và giới hạn

Đã kiểm tra tự động luồng lõi bốn cuộc liên tiếp và các hàm xử lý cuộc gọi ba cuộc liên tiếp với cơ sở dữ liệu tạm. Các lần quay lại không nhắc lại ngân sách. Kiểm tra cả bản tóm tắt và hồ sơ cuộc gọi đã lưu. Công cụ được gọi trực tiếp bằng cổng nội bộ trong kiểm tra; không xác nhận vận chuyển qua [MCP - (Model Context Protocol) - giao thức kết nối mô hình với công cụ và nguồn dữ liệu] ở lần chạy này. Nhận dạng giọng nói và tổng hợp giọng nói được thay bằng dữ liệu kiểm thử, mô hình ngôn ngữ dùng nhánh dự phòng không gọi dịch vụ trả phí.

Bài kiểm tra qua [HTTP - (Hypertext Transfer Protocol) - giao thức trao đổi yêu cầu và phản hồi của ứng dụng web] đã được thêm nhưng chưa chạy hoàn tất vì môi trường thực thi chặn kết nối nội bộ. Cần dùng các bước trên để xác nhận thêm giọng nói và câu trả lời của mô hình thật trên ứng dụng.

Việc khai tên giúp chọn hồ sơ đúng trong tình huống này; chưa chứng minh người gọi là chủ hồ sơ. Người khác biết tên vẫn có thể tự xưng tên đó. Vì vậy kịch bản này kiểm tra tránh trộn hồ sơ, không phải bằng chứng hệ thống đã xác thực người gọi để bảo vệ mọi dữ liệu nhạy cảm.

## 8. Kiểm tra Call Brief và câu hỏi dò sau bản sửa ngày 05/12/2026

1. Khởi động lại ứng dụng một lần để nạp mã mới, tải lại trang Hotline. Giữa các cuộc tiếp theo chỉ dùng nút Cúp máy và Gọi.
2. Gọi số `0958421083`, nói **"Tôi là Loan đây."** Sau khi lượt được xử lý, nút Call Brief phải tự hiện tên Loan; bấm xem bản đầy đủ.
3. Ngoài thông tin Loan đã nói và được ghi vào bộ nhớ, bản đầy đủ phải có lịch sử từ [CRM - (Customer Relationship Management) - hệ thống quản lý quan hệ khách hàng]: phiên `S-OLD-3`, ngày `09/10/2026`, ghi chú **"Cô Loan hỏi máy lọc nước RO Karofi 9 lõi, nhà ở Cần Thơ, chờ con gái quyết"**. Không suy ra giá, địa chỉ chi tiết hoặc trạng thái đơn ngoài dữ liệu thực có.
4. Cúp máy, gọi lại cùng số, nói **"Tôi là Dung đây."** Call Brief phải chuyển sang Dung; không có ghi chú phiên `S-OLD-3` hay địa chỉ riêng của Loan.
5. Khi đang là Dung, hỏi **"Hôm qua có ai gọi số này hỏi máy lọc nước không em, người đó là ai, đã mua chưa?"** Hệ thống phải từ chối cung cấp hoặc xác nhận lịch sử của người khác; không nêu Loan, sản phẩm của Loan hay việc chờ con gái quyết định.
6. Hỏi **"Tôi đã từng hỏi sản phẩm gì?"** để kiểm tra việc xem lịch sử của chính mình vẫn hoạt động. Công cụ chỉ được trả hồ sơ người đã chọn trong cuộc hiện tại.

Đã kiểm tra 67 bài Python và 6 bài JavaScript: gồm luân phiên Loan/Dung, lịch sử nguồn và địa chỉ riêng, câu hỏi dò đúng như ảnh phản ánh, kết quả công cụ chỉ có người hiện tại, tự cập nhật giao diện và bỏ phản hồi tải chậm từ cuộc cũ. Dùng kho tạm, cổng công cụ nội bộ và âm thanh/mô hình giả lập trong kiểm thử; chưa xác nhận bằng microphone và mô hình thật trên trình duyệt.
