> LƯU TRỮ — Tính năng mã bảo mật đã được gỡ theo yêu cầu ngày 05/12/2026. Tài liệu này mô tả bản cũ, không dùng để kiểm thử bản hiện tại. Xem KICH_BAN_LOAN_DUNG_GOI_LIEN_TUC.md để kiểm thử luồng đã khôi phục.

# Kết quả bổ sung định danh và luồng audio

## Hành vi đã triển khai

- Khách mới bấm Gọi và nói chuyện ngay, không tạo tài khoản web. Mỗi cuộc chưa nhận diện có hồ sơ riêng; thông tin liên hệ tự khai không được dùng để mở dữ liệu của hồ sơ cũ.
- Khi tạo cuộc gọi mới, giao diện hiển thị mã hồ sơ thoại và mã bảo mật. Mã bảo mật chỉ được lưu dưới dạng băm bằng scrypt. Nhập hai mã ở phần tùy chọn để nhận lại lịch sử khi gọi sau; không nhập thì vẫn gọi được với hồ sơ mới.
- Đường thu âm, nhận dạng lời nói, xử lý và phát giọng nói được giữ. Mã bảo mật nằm ở trường riêng, không chuyển vào nội dung hội thoại/mô hình.
- Có thể liên kết hồ sơ thoại sang Zalo/Facebook bằng hai mã, không cần tài khoản web. Đường xác nhận bằng tài khoản web vẫn là lựa chọn khác.
- Link liên kết gắn với cuộc trò chuyện, dùng một lần, có hạn 5 phút. Kênh chưa liên kết có thể nhắn thêm để nhận link mới khi link cũ hết hạn. Kênh đã có chủ không được tự nhận lại bằng hồ sơ khác.
- Tên và số điện thoại tự khai không còn là bằng chứng để nhận hồ sơ cũ hoặc gộp bộ nhớ. Các dữ kiện trước xác nhận được giữ ở hồ sơ tạm, không tự gộp vào hồ sơ chính.
- Tài khoản web mới có tên đăng nhập riêng, mã người riêng và được phép trùng tên/số liên hệ. Migration phiên bản 3 giữ mã tài khoản và phiên đăng nhập cũ khi bỏ ràng buộc một số chỉ có một tài khoản.
- Các đường xem, xóa, kết thúc, chuyển tiếp hội thoại và đọc đơn của khách kiểm tra mã người thay vì chấp nhận cùng số. Bản tóm tắt cho nhân viên cũng lấy đúng người của cuộc trò chuyện.
- Câu hỏi dò rõ ràng bị từ chối sớm. Yêu cầu đọc lại hồ sơ/lịch sử cũ khi chưa xác nhận không được đưa qua đường trả lời tự do.
- Cổng công cụ chặn tra hồ sơ theo số, đoán đơn người khác và truy cập bộ nhớ bằng mã người khác trong lượt khách. Kiểm tra còn áp dụng cho luồng chạy công cụ song song, nơi ngữ cảnh của luồng gọi không tự truyền qua.
- Mỗi cuộc gọi có quyền điều khiển riêng; không thể lấy quyền của cuộc mình rồi kết hợp với số người khác để xem bản tóm tắt.
- Đường quản trị và kênh giả lập dùng phiên nhân viên hiện có. Đây là ranh giới của công cụ vận hành, không phải yêu cầu đăng ký đối với khách gọi audio.
- Đã bỏ danh sách tên/số mẫu ở trang đăng nhập khách; bước kiểm tra trước đăng nhập không công bố số có tài khoản/lịch sử hay không.

## Kiểm chứng

| Nhóm | Kết quả | Phạm vi |
|---|---|---|
| `tests/test_identity_privacy.py` và `tests/test_shared_phone_calls.py` | 23 đạt | Bộ xử lý thật, kho SQLite tạm, công cụ nội bộ, kiểm tra quyền ở lớp trung gian |
| `tests/test_identity_brief.py` | 7 đạt | Hồi quy bộ phân giải nội bộ, dùng cổng công cụ gọi trực tiếp |
| Kiểm tra cú pháp Python/JavaScript và khoảng trắng bản sửa | Đạt | Các tệp đã chỉnh trong đợt này |

Các tình huống chính đã kiểm tra: hai khách mới trùng tên/số, gọi quay lại luân phiên không nhắc lại ngân sách, audio không tạo tài khoản, nối hồ sơ thoại sang Zalo, giả danh bằng tên/số, hỏi dò đúng/sai, đoán mã đơn/hội thoại, dùng sai mã bảo mật, giới hạn thử mã, chống dùng lại link, hết hạn và cấp lại link, chống đổi chủ kênh, giữ dữ liệu sau khi mở lại kho, migration giữ phiên cũ và tư vấn sản phẩm thông thường không bị chặn nhầm.

Kiểm thử đã thay phần nhận dạng và phát giọng nói bằng dữ liệu kiểm thử, không gọi mô hình trả phí và không nhắn ra kênh thật. Cổng công cụ ở chế độ gọi trực tiếp, không xác nhận vận chuyển qua [MCP - (Model Context Protocol) - giao thức kết nối mô hình với công cụ và nguồn dữ liệu] trong lần chạy này.

Chưa chạy hết bộ kiểm thử của toàn dự án và chưa nghiệm thu qua trình duyệt với microphone/mô hình thật. Bài kiểm tra qua [HTTP - (Hypertext Transfer Protocol) - giao thức trao đổi yêu cầu và phản hồi của ứng dụng web] trước đó bị môi trường thực thi chặn kết nối nội bộ; các kết quả nêu trên là kiểm tra trực tiếp bộ xử lý và lớp kiểm tra quyền, không được gọi là kiểm thử toàn tuyến qua mạng.

Các thay đổi và kiểm thử được thực hiện cục bộ. Không commit, push hoặc triển khai lên máy chủ ngoài; chưa thay dữ liệu ứng dụng đang dùng bằng dữ liệu kiểm thử.

## Cách nghiệm thu trên ứng dụng

Nạp phiên bản mới một lần rồi tải lại trang. Thực hiện [kịch bản đầy đủ](KICH_BAN_DINH_DANH_DA_KENH_VA_CHONG_HOI_DO.md). Kịch bản lấy audio không cần tài khoản làm luồng chính, gồm lời thoại và kết quả cần thấy cho từng bước.

## Giới hạn

Quyền kiểm soát hai mã chứng minh quyền dùng hồ sơ trong ứng dụng, không xác minh danh tính ngoài đời hoặc quyền sở hữu số điện thoại. Chưa có khôi phục mã mất, tổng đài thật hay nhập mã bằng bàn phím điện thoại thật. Hồ sơ cũ trong dữ liệu nền cần xác minh riêng trước khi cấp quyền, không tự cấp bằng tên/số.

Người lấy được mã bảo mật hoặc lừa chủ hồ sơ xác nhận liên kết có thể chiếm quyền tương ứng. Vì vậy giao diện yêu cầu xác nhận chủ động và cảnh báo chỉ nối kênh/cuộc gọi của chính mình. Không khẳng định bản sửa chống được mọi hình thức giả mạo hoặc mọi cách hỏi dò.
