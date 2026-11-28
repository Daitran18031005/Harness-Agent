# Nối Zalo OA và Facebook Messenger thật

Hệ thống đã có sẵn webhook và phần gửi tin trả lời. Chỉ cần: (1) một địa chỉ HTTPS công khai trỏ về máy chạy `run_demo.py`, (2) tạo app ở Zalo / Facebook, (3) điền khoá vào `.env`, (4) khởi động lại server.

Khi đã điền token của một kênh, trang giả lập của kênh đó tự tắt và webhook bắt buộc kiểm chữ ký.

## 0. Địa chỉ công khai (ngrok)

```powershell
ngrok http 8000
```

Lấy địa chỉ `https://xxxx.ngrok-free.app`. Nên dùng **tên miền tĩnh miễn phí của ngrok** (`ngrok http --url=<ten>.ngrok-free.app 8000`) vì Zalo phải xác thực tên miền, đổi địa chỉ là phải xác thực lại.

| Kênh | URL webhook cần khai |
|---|---|
| Facebook | `https://<địa-chỉ>/api/channels/facebook/webhook` |
| Zalo | `https://<địa-chỉ>/api/channels/zalo/webhook` |

## 1. Facebook Messenger

1. Cần một **Facebook Page** (Team4Shop) mà bạn là quản trị viên.
2. Vào developers.facebook.com → **Tạo ứng dụng** (loại Business) → thêm sản phẩm **Messenger**.
3. Messenger → Cài đặt → **Mã truy cập**: kết nối Page, bấm *Tạo mã* → đó là `FB_PAGE_ACCESS_TOKEN`.
4. Cài đặt ứng dụng → Thông tin cơ bản → **Khoá bí mật của ứng dụng** → `FB_APP_SECRET`.
5. Tự đặt một chuỗi bất kỳ làm `FB_VERIFY_TOKEN` (ví dụ `team4shop-verify-2026`).
6. Điền `.env`, **khởi động lại server**, rồi Messenger → Cài đặt → **Webhook**: URL gọi lại = URL ở bảng trên, Mã xác minh = `FB_VERIFY_TOKEN` → *Xác minh và lưu*. Đăng ký trường **messages** cho Page.
7. App đang ở chế độ phát triển: chỉ tài khoản có vai trò trong app (quản trị viên / người thử nghiệm) nhắn được. Đủ cho demo; muốn khách thật nhắn thì phải gửi duyệt quyền `pages_messaging`.

Facebook không cung cấp SĐT của người nhắn → khách gõ SĐT trong chat để hệ thống nối lịch sử (đánh dấu *tự khai*).

## 2. Zalo Official Account

1. Tạo **Zalo OA** tại oa.zalo.me (Team4Shop).
2. Vào developers.zalo.me → **Tạo ứng dụng** → lấy **App ID** (`ZALO_APP_ID`) → mục *Official Account* → liên kết OA → lấy **OA Secret Key** (`ZALO_OA_SECRET_KEY`).
3. Cấp quyền cho ứng dụng truy cập OA → lấy **Access Token của OA** (`ZALO_OA_ACCESS_TOKEN`). Lưu ý: token này **hết hạn sau khoảng 1 ngày**; hệ thống chưa tự làm mới bằng refresh token — demo thì lấy token mới trước buổi demo.
4. Mục **Webhook**: xác thực tên miền (tải file / thẻ meta Zalo đưa lên) → khai URL ở bảng trên → bật sự kiện **user_send_text** và **user_submit_info**.
5. Điền `.env`, khởi động lại server.
6. Zalo chỉ cho OA gửi tin tư vấn trong một khoảng thời gian sau khi khách nhắn; nhân viên trả lời trễ quá hạn sẽ bị Zalo từ chối (log `[channels] gửi tin zalo ... lỗi`).

Lấy SĐT đã xác minh: tạo **form yêu cầu thông tin** trong OA (tên + SĐT). Khách bấm chia sẻ → Zalo gửi sự kiện `user_submit_info` → hệ thống liên kết SĐT, đánh dấu *đã xác minh*.

## 3. `.env`

```
FB_PAGE_ACCESS_TOKEN=...
FB_APP_SECRET=...
FB_VERIFY_TOKEN=team4shop-verify-2026
FB_MESSENGER_URL=https://m.me/<tên-người-dùng-hoặc-ID-Trang>   # link nút "Messenger" cho khách
ZALO_OA_URL=https://zalo.me/<ID-OA>                         # link nút "Zalo" cho khách
ZALO_OA_ACCESS_TOKEN=...
ZALO_APP_ID=...
ZALO_OA_SECRET_KEY=...
```

## 4. Kiểm tra

- Nhắn Page / OA từ điện thoại → `/ui/staff/` → lọc **📘 Facebook** hoặc **💬 Zalo** → thấy cuộc chat ở tab *AI đang xử lý*.
- Bấm **🙋 Tiếp nhận** → nhắn → tin hiện trên điện thoại khách.
- Log server có `POST /api/channels/.../webhook 200`. Lỗi 403 = sai chữ ký / sai khoá; 503 = thiếu `FB_APP_SECRET` hoặc khoá Zalo.

## Liên kết khách giữa các kênh

- Mỗi người nhắn Zalo/FB có mã riêng của kênh (`zalo:<id>`, `fb:<psid>`).
- Lần đầu nhắn, trợ lý xin SĐT. Khách gõ SĐT (hoặc chia sẻ qua form Zalo) → bảng `customer_identities` gắn mã kênh ↔ SĐT (xem docs/DATABASE.md), cuộc chat chuyển sang SĐT. Từ lượt sau, trợ lý dùng **chung bộ nhớ và lịch sử đơn** với web chat / hotline của SĐT đó.
- Rủi ro: SĐT *tự khai* chưa xác minh — ai cũng gõ được SĐT người khác. Chạy thật nên chỉ tin SĐT do Zalo xác nhận, hoặc thêm bước OTP trước khi đọc lịch sử đơn.
