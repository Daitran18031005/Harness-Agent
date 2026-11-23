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

