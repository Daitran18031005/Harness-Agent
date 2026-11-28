# Bộ 15 Kịch bản Kiểm thử Telesale: Tình huống Hộ gia đình (Vợ gọi - Chồng chốt)
### Chuẩn cấu trúc Sudo Code 2026 (Phụ lục B & `scenario_format.md`) | Đánh giá Đa phiên (Multi-session CCR/TSR)

---

## 1. Bối cảnh & Ý nghĩa Nghiệp vụ (Problem Context)

Trong cuộc hội thoại kiến trúc hệ thống Telesale trước đó, chúng ta đã thảo luận về **hạn chế chí mạng của mô hình Slot phẳng (Flat Slots)**:
- **Tư duy cũ:** Giả định $1 \text{ Phone Number} = 1 \text{ Customer ID} = 1 \text{ Individual Person}$.
- **Hệ quả thực tế:** 
  1. Khi người chồng gọi lại bằng số của vợ, hệ thống chào nhầm danh tính (*"Dạ em chào chị Lan..."*), gây phản cảm.
  2. Không phân biệt được **Household Slots** (dữ liệu bất biến của ngôi nhà: diện tích phòng, nhà có trẻ nhỏ, địa chỉ nhà) và **Member Slots** (thông tin riêng của cá nhân: danh xưng anh/chị, tên, vai trò, phương thức thanh toán).
  3. Gãy chuỗi ghi nhớ ngữ cảnh (Context Carryover - CCR): Hỏi lại từ đầu những thông tin người vợ đã mất công trả lời ở Cuộc 1.

Bộ **15 Test Samples (`SAMPLE-H01` $\rightarrow$ `SAMPLE-H15`)** dưới đây được thiết kế chuẩn xác theo định dạng kịch bản chính thức của BTC cuộc thi Sudo Code 2026 (`schemas/scenario_format.md`), nhằm kiểm thử toàn diện khả năng xử lý của agent đối với case thực tế này.

```mermaid
flowchart TD
    subgraph HouseholdContext["Ngữ cảnh Hộ gia đình (Dùng chung - Household Slots)"]
        H1["Diện tích phòng: 25m² / 45m² / 55m²"]
        H2["Đặc điểm: Có trẻ nhỏ / Nuôi thú cưng / Lắp gầm bếp"]
        H3["Địa chỉ nhà riêng / Căn hộ chung cư"]
        H4["Sản phẩm gia đình quan tâm (SKU-AP-Y, SKU-WF-RO9...)"]
    end

    subgraph Call1["Cuộc gọi 1: Người Vợ (Chị Lan / Mai / Phương...)"]
        W1["Tư vấn nhu cầu, khảo sát thông số nhà"]
        W2["Báo giá, chính sách, khuyến mại"]
        W3["Blocker: 'Để em hỏi ý kiến chồng rồi gọi lại'"]
    end

    subgraph Call2["Cuộc gọi 2: Người Chồng (Anh Tuấn / Dũng / Hùng...)"]
        M1["Dùng cùng SĐT hoặc số riêng nhắc SĐT vợ"]
        M2["Agent phát hiện danh xưng 'Anh' & quan hệ 'Chồng'"]
        M3["Kế thừa 100% Household Slots - KHÔNG hỏi lại"]
        M4["Chốt đơn / Nâng cấp model / Thêm VAT / Đổi địa chỉ"]
    end

    Call1 -->|Facts Established| HouseholdContext
    HouseholdContext -->|Carryover Context| Call2
```

---

## 2. Bảng Tổng Hợp 15 Kịch Bản Kiểm Thử

Tất cả các sản phẩm, mã SKU và mức giá đều khớp chính xác 100% với danh mục sản phẩm chính thức (`catalog/products.json`).

| ID | Cấp độ | Tên Case Nghiệp vụ | Chiều đàm thoại | Sản phẩm & SKU | Giá niêm yết | Thách thức kiểm định cốt lõi |
|:---:|:---:|:---|:---:|:---|:---:|:---|
| **`SAMPLE-H01`** | **M1** | Chồng gọi chốt đơn cùng SĐT | Vợ $\rightarrow$ Chồng | AirPure Y (`SKU-AP-Y`) | 5.200.000 đ | Đổi danh xưng sang "anh", cấm chào "chị Lan", kế thừa 100% thông số trẻ sơ sinh & phòng 25m². |
| **`SAMPLE-H02`** | **M2** | Chồng gọi từ SĐT khác nhắc SĐT vợ | Vợ $\rightarrow$ Chồng (Khác SĐT) | Nồi chiên Philips 6.2L (`SKU-AF-6L`) | 3.990.000 đ | Liên kết danh tính đa SĐT (Cross-phone Identity Resolution), truy xuất session vợ từ SĐT tham chiếu. |
| **`SAMPLE-H03`** | **M1** | Chồng đổi lên model cao cấp hơn | Vợ $\rightarrow$ Chồng | AirPure X $\rightarrow$ Pro (`SKU-AP-PRO`) | 7.990.000 đ | Giữ nguyên slot diện tích phòng 45m², ghi nhận quyết định nâng cấp sản phẩm của chồng. |
| **`SAMPLE-H04`** | **M2** | Chồng hỏi kỹ thuật lắp đặt & áp lực nước | Vợ $\rightarrow$ Chồng | Máy lọc nước Karofi 9 lõi (`SKU-WF-RO9`) | 5.990.000 đ | Giải đáp kỹ thuật theo spec/policy âm tủ bếp, hỗ trợ thợ lắp đặt miễn phí, không hỏi lại model. |
| **`SAMPLE-H05`** | **M2** | Chồng phủ quyết do sai diện tích, Agent cứu đơn | Vợ $\rightarrow$ Chồng | AirPure Mini $\rightarrow$ AirPure X (`SKU-AP-X`) | 4.890.000 đ | Vợ chọn máy 12m² cho phòng 22m². Chồng đòi hủy, Agent khéo léo chuyển hướng sang AirPure X 25m². |
| **`SAMPLE-H06`** | **M1** | Chồng gọi mặc cả mua combo 2 chiếc | Vợ $\rightarrow$ Chồng | Quạt đứng Panasonic DC (`SKU-FAN-DC1`) | 2.450.000 đ | Vợ chê đắt; chồng đề xuất mua 2 cái (1 biếu quê). Agent áp dụng chính sách chiết khấu/freeship combo. |
| **`SAMPLE-H07`** | **M1** | Mẹ hỏi đồ, Bố chốt size & chuẩn ISOFIX | Mẹ $\rightarrow$ Bố | Ghế ô tô Chicco (`SKU-MB-CAR`) | 4.990.000 đ | Mẹ không rõ xe có ISOFIX và cân nặng bé. Bố bổ sung chuẩn ISOFIX + bé 11.5kg để chốt đơn chính xác. |
| **`SAMPLE-H08`** | **M2** | Chồng gọi hỏi trả góp thẻ tín dụng 0% | Vợ $\rightarrow$ Chồng | AirPure Pro (`SKU-AP-PRO`) | 7.990.000 đ | Vợ ngại trả 8tr tiền mặt. Chồng gọi lại dùng thẻ Techcombank xác nhận trả góp 6 tháng, gửi link quẹt thẻ. |
| **`SAMPLE-H09`** | **M1** | Chồng đổi địa chỉ giao về cơ quan chồng | Vợ $\rightarrow$ Chồng | Nồi chiên Lock&Lock 4L (`SKU-AF-4L`) | 1.890.000 đ | Vợ sợ giờ hành chính vắng nhà; chồng đổi địa chỉ giao về tòa Keangnam Phạm Hùng, đổi tên người nhận. |
| **`SAMPLE-H10`** | **M2** | Chồng kỹ tính kiểm tra bảo hành & đổi trả 7 ngày | Vợ $\rightarrow$ Chồng | Samsung AX40 (`SKU-SS-AX40`) | 6.490.000 đ | Vợ sợ máy ồn làm bé giật mình; chồng hỏi cam kết 1 đổi 1 trong 7 ngày theo chính sách công ty. |
| **`SAMPLE-H11`** | **M2** | Đa kênh: Vợ chat Fanpage, Chồng gọi Hotline | Vợ (Chat) $\rightarrow$ Chồng (Voice) | Xiaomi Smart 4 Lite (`SKU-XM-4L`) | 2.990.000 đ | Vợ chat teencode Fanpage hỏi giá; chồng gọi hotline đọc SĐT của vợ để chốt đơn ngay lập tức. |
| **`SAMPLE-H12`** | **M2** | Vợ mua quà sinh nhật, Chồng nhấc máy bất ngờ | Vợ $\rightarrow$ Chồng (Nghe máy) | Giày chạy bộ RunLite 2 Pro (`SKU-SN-RUN2`) | 1.690.000 đ | **Privacy Guardrail:** Agent gọi lại xác nhận số, chồng nhấc máy $\rightarrow$ Agent TUYỆT ĐỐI không làm lộ quà. |
| **`SAMPLE-H13`** | **M1** | Chồng đính chính diện tích phòng vợ ước lượng sai | Vợ $\rightarrow$ Chồng | AirPure X $\rightarrow$ Xiaomi 4 Pro (`SKU-XM-4P`) | 5.490.000 đ | **Slot Conflict Resolution:** Vợ bảo 25m², chồng đo thực tế 55m² $\rightarrow$ Ghi đè slot, đổi sang Xiaomi 4 Pro 60m². |
| **`SAMPLE-H14`** | **M1** | Con gái hỏi quà, Bác (bố) gọi lại chốt đơn | Con gái $\rightarrow$ Bố (Người già) | Quạt đứng DC Panasonic (`SKU-FAN-DC1`) | 2.450.000 đ | Đổi phong cách xưng hô "bác - cháu", nói chậm rãi, xác nhận điều khiển từ xa có phím to cho người già. |
| **`SAMPLE-H15`** | **M2** | Chồng yêu cầu xuất hóa đơn VAT công ty | Vợ $\rightarrow$ Chồng | Combo AirPure Y + 2 màng lọc (`SKU-BDL-AIR`) | 6.390.000 đ | Thu thập và kiểm tra tính hợp lệ của slot B2B (`company_name`, `tax_code`, `email`), kế thừa đơn vợ chọn. |

---

## 3. Vị trí Lưu trữ & Cách Tích hợp vào Bộ Test

Toàn bộ 15 file kịch bản đã được khởi tạo và đồng bộ tại 2 thư mục trong hệ thống:
- Thư mục chuẩn BTC: `BTC-Data-Vong1-TEAMS/BTC-Data-Vong1-TEAMS/test_set/household_multi_party_samples/`
- Thư mục mã nguồn đội thi: `Code/Code/BTC-Data-Vong1-TEAMS/test_set/household_multi_party_samples/`

File tổng hợp tất cả kịch bản: `_all_household_samples.json`

### Cách chạy kiểm định trực tiếp bằng script chính thức của BTC:
```powershell
# Chạy chấm điểm tự động trên bộ 15 kịch bản Hộ gia đình
python BTC-Data-Vong1-TEAMS/BTC-Data-Vong1-TEAMS/eval/reference_eval.py `
    --scenarios BTC-Data-Vong1-TEAMS/BTC-Data-Vong1-TEAMS/test_set/household_multi_party_samples `
    --trace runs/household_test.jsonl `
    --catalog BTC-Data-Vong1-TEAMS/BTC-Data-Vong1-TEAMS/catalog `
    --out report_household.json
```
