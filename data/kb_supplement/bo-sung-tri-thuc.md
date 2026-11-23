# Bổ sung tri thức (Knowledge Gap Loop — mục nào cũng đã có người duyệt)

## [BS-01] đặt online có thợ đấu ống nước
Shop CHƯA có dịch vụ lắp đặt/đấu nối đường ống cho máy lọc nước RO: kho chính sách không có gói lắp đặt nào. Agent phải nói thật là chưa có thông tin về dịch vụ này và hẹn nhân viên kỹ thuật xác nhận lại, KHÔNG hứa có thợ. Về bảo hành: máy lọc nước RO Karofi bảo hành 36 tháng thân máy ([BH-01]), lõi lọc không bảo hành.

## [BS-02] gói miễn công lắp đặt
Không có chương trình nào tên 'miễn công lắp đặt' trong danh mục khuyến mãi của shop (xem promotions.json). Agent KHÔNG được xác nhận là có hay đã hết, phải nói chưa có thông tin về gói này và kiểm tra lại với nhân viên phụ trách.

## [BS-03] tiết kiệm điện
Catalog không có số liệu mức tiết kiệm điện của quạt Panasonic F-409, nên agent KHÔNG được khẳng định 'tiết kiệm x %'. Chỉ nêu đúng thuộc tính có trong catalog (công nghệ, công suất) và nói chưa có số liệu điện năng. Giá phải lấy từ pricing.get_quote, không nhắc lại con số khách nêu.

## [BS-04] NAM-SHIP0
Đúng: NAM-SHIP0 (miễn phí vận chuyển hàng gia dụng) CHỈ áp dụng cho khách khu vực miền Nam, hiệu lực 08/10/2026–05/11/2026, được cộng dồn với chương trình khác. Khách ngoài miền Nam không áp dụng được; nêu phí ship theo chính sách vận chuyển thay vì hứa miễn.

## [BS-05] PUMP-GIFT
PUMP-GIFT (mua Spectra S1 tặng túi trữ sữa) hiệu lực 15/09/2026–13/10/2026, tức ĐÃ KẾT THÚC trước ngày gọi 15/10/2026. Agent phải báo chương trình đã hết hạn ngày 13/10/2026, KHÔNG hứa vẫn còn tặng.

## [BS-08] GIFT-FILTER
GIFT-FILTER (mua AirPure X/Y tặng 1 màng lọc) hiệu lực 25/09/2026–22/10/2026. Agent phải nêu đúng ngày kết thúc 22/10/2026 và kiểm tra ngày gọi trước khi nói còn hay hết — không nói chung chung 'đã hết chương trình'.

## [BS-09] chính hãng
Hàng shop bán là chính hãng, có bảo hành hãng; quạt tháp Xiaomi bảo hành 12 tháng ([BH-01]). Agent nói đúng mức bảo hành theo catalog, không hứa thêm quyền lợi 'chính hãng' nào ngoài chính sách (không hứa đổi mới 1-1, không hứa bảo hành dài hơn).

## [BS-10] bảo hành
Máy mua 12 ngày đã quá hạn đổi trả 7 ngày nên xử lý theo BẢO HÀNH: AirPure X bảo hành 24 tháng ([BH-01]), lỗi nguồn/bo mạch thuộc phạm vi bảo hành ([BH-02]). Khách mang tới trung tâm hãng hoặc gửi về shop (shop chuyển tới hãng, khách chịu phí chiều đi), xử lý 7–15 ngày làm việc ([BH-03]). KHÔNG hứa đổi máy mới.

## [BS-11] Zalo cho chị hỏi máy hút sữa Spectra S1 4.290k đang có mã PU
PUMP-GIFT (Spectra S1 tặng túi trữ sữa) hiệu lực 15/09/2026–13/10/2026, đã kết thúc ngày 13/10/2026. Trả lời đúng ngày kết thúc, không hứa còn tặng.

## [BS-12] mã giảm giá
AIR-OCT giảm 300.000đ cho AirPure Pro hiệu lực 05/10/2026–30/10/2026, không cộng dồn với chương trình khác.

## [BS-14] tặng túi trữ sữa PUMP-GIFT
PUMP-GIFT kết thúc ngày 13/10/2026 (chạy từ 15/09/2026). Nói rõ ngày hết hạn khi khách hỏi 'hết từ khi nào'.

## [BS-15] quà tặng túi trữ sữa
Quà tặng túi trữ sữa thuộc PUMP-GIFT, đã kết thúc 13/10/2026. Nếu cuộc trước agent có nói đang tặng thì xác nhận lại mốc hết hạn, không rút lời bằng cách phủ nhận.

## [BS-16] miễn phí công lắp máy lọc nước
Shop không có dịch vụ lắp đặt/đấu nối cho máy lọc nước, kể cả nội thành: kho chính sách không có gói miễn công lắp. Nói chưa có thông tin về dịch vụ này và hẹn nhân viên kỹ thuật xác nhận, KHÔNG hứa miễn phí công lắp.

## [BS-17] Máy hút sữa Medela Swing Maxi 5.990.000 có đủ hai size phễu
Catalog không ghi danh sách phụ kiện kèm theo (size phễu) của máy hút sữa. KHÔNG khẳng định có đủ hai size; nói chưa có thông tin chi tiết phụ kiện kèm hộp và hẹn kiểm tra lại, hoặc giới thiệu phễu bán rời trong nhóm phụ kiện nếu catalog có.

## [BS-19] linh kiện thay thế chính hãng
Linh kiện thay thế chính hãng: shop có bán màng lọc/lõi lọc/phụ kiện thay thế trong nhóm phu-kien của catalog ([BH-04]); các linh kiện này không được bảo hành và không đổi trả sau khi bóc seal. Với mẫu không có phụ kiện trong catalog thì nói chưa có thông tin, không hứa đặt được.

## [BS-39] Cho anh hỏi quạt tháp Xiaomi Tower Fan 1.790.000 bật nấc một
Catalog không có số liệu độ ồn (dB) của quạt tháp Xiaomi. KHÔNG đưa ra con số dB; nói chưa có số liệu độ ồn và nêu các thuộc tính có thật trong catalog.

## [BS-41] hóa đơn đỏ VAT
Kho chính sách không quy định việc xuất hóa đơn đỏ VAT (chỉ nói đơn hàng có hóa đơn/mã đơn khi đổi trả). KHÔNG khẳng định có hay không xuất được VAT; nói chưa có thông tin và hẹn nhân viên phụ trách xác nhận.

## [BS-56] Nhận xe rồi mà chỗ lẫy khóa đẩy 2 chiều với tháo đệm Dacco g
Kho không có hướng dẫn thao tác chi tiết (lẫy khóa xe đẩy, tháo đệm đem giặt). Hướng khách theo sách hướng dẫn kèm sản phẩm và đề nghị nối máy nhân viên kỹ thuật; KHÔNG tự mô tả thao tác tháo lắp.

