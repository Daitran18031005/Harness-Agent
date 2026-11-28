# Database của Team4Shop

Toàn bộ demo dùng **một file SQLite**: `data/team4shop.db` (WAL, khoá ngoại bật). Đường dẫn đổi được bằng `HARNESS_DB_PATH`.

| Nhóm | Bảng | Ai ghi |
|---|---|---|
| Khách thống nhất | `customers` (SĐT = khoá của khách, `customer_id` của CRM/bộ nhớ, tên, xưng hô) · `customer_identities` (tài khoản web / Zalo / Facebook → SĐT, cờ `verified`) | portal (`api/customer_store.py`) |
| Tài khoản | `customer_accounts`, `auth_sessions`, `staff_accounts`, `staff_sessions` | portal |
| Hội thoại | `conversations` (mọi kênh; `external_ref` = `zalo:<id>` / `fb:<psid>`), `messages`, `conversation_tool_logs`, `conversation_turn_traces`, `conversation_knowledge_gaps` | portal |
| Đơn trên web | `portal_orders` | portal |
| Bộ nhớ Agent | `customer_profiles`, `episodic_records`, `working_sessions`, `identity_links` | **chỉ** `mcp-memory` (`src/memory/sqlite_store.py`) |
| Phiên bản schema | `schema_version` (portal) · `PRAGMA user_version` (bộ nhớ) | migration tự chạy khi mở DB |

Không nằm trong DB: dữ liệu đề bài của BTC (`BTC-Data-Vong1-TEAMS/catalog/*.json`: CRM, sản phẩm, tồn kho, khuyến mãi) — chỉ đọc.
Chấm điểm (`run_eval.py`, `src/eval`) dùng DB riêng (`data/harness_memory.db` hoặc DB tạm) để số đo không lẫn dữ liệu demo.

## Một khách, nhiều kênh

```
customers(phone='0938611825', customer_id='C009')
 ├─ customer_identities(kind='web_account', value='acc_…', verified=1)
 ├─ customer_identities(kind='zalo',        value='<zalo user id>', verified=1)   ← khách chia sẻ SĐT qua Zalo
 └─ customer_identities(kind='facebook',    value='<psid>',         verified=0)   ← khách tự gõ SĐT
conversations(contact_id='0938611825', channel='zalo', external_ref='zalo:<id>')
```

Nhân viên xem các danh tính ở mục "Danh tính liên kết" trong Call Brief.

## Vận hành

- Lần đầu chạy `python scripts/run_demo.py`: tự gộp `customer_portal.db` + `demo.db` cũ sang `team4shop.db` (file cũ giữ nguyên), rồi tự sao lưu.
- Sao lưu tay: `python scripts/backup_db.py` → `data/backups/` (giữ 10 bản). Chạy được khi server đang bật.
- Khôi phục: tắt server, chép bản sao lưu đè `data/team4shop.db`, xoá `team4shop.db-wal` / `-shm`.
- `run_demo.py --reset`: chỉ xoá bộ nhớ Agent rồi seed lại; tài khoản, chat, nhân viên giữ nguyên.
- Thêm cột / bảng cho portal: viết hàm `_portal_mN_…` và thêm `(N, hàm)` vào `PORTAL_MIGRATIONS` trong `api/customer_store.py`.

## Giới hạn đã biết

- Bộ nhớ Agent giữ khoá ghi suốt một lượt (kể cả lúc chờ LLM); thao tác ghi của nhân viên trong lúc đó chờ tối đa 30 s thay vì báo lỗi.
- `customer_accounts.phone` chưa có khoá ngoại tới `customers.phone` (SQLite phải dựng lại bảng mới thêm được); hai bảng được ghi cùng lúc trong `create_account` / `update_account`.
- `identity_links` của bộ nhớ lưu băm của SĐT (riêng tư), không nối thẳng với `customers`; khớp qua `customers.customer_id`.
