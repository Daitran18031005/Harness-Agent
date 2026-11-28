# Hướng dẫn chạy hệ thống để quay video demo

Nhánh: **`ci-tests`**. Không dùng `main` vì nhánh này chậm hơn hơn 120 commit.

## 1. Lấy code và cài đặt (Windows, Python 3.12)

```powershell
git clone -b ci-tests https://github.com/Daitran18031005/Harness-Agent.git
cd Harness-Agent
conda create -n nlp_env python=3.12 -y
conda activate nlp_env
pip install -r requirements.txt
pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121   # chỉ máy có GPU NVIDIA; không GPU thì bỏ, đặt VECTOR_BACKEND=tfidf
copy .env.example .env             # mở .env, điền OPENAI_API_KEY của bạn
```

## 2. Model không có trong git, phải chép tay

| Thư mục | Dung lượng | Lấy ở đâu |
|---|---|---|
| `model_ASR/` (Gipformer + Silero VAD) | khoảng 141 MB | `huggingface-cli download g-group-ai-lab/gipformer1.5-68M-rnnt --local-dir model_ASR`, rồi tải `silero_vad.onnx` theo README mục ASR. Cách nhanh hơn: xin chủ dự án chép cả thư mục |
| `model_TTS/vieneu-tts-v3-turbo-int8/` | khoảng 313 MB | Xin chủ dự án chép cả thư mục, đặt đúng đường dẫn này (code nạp offline, không tải mạng) |

Nếu thiếu `model_TTS`, cuộc gọi vẫn chạy nhưng dùng giọng đọc của trình duyệt. Nếu thiếu `model_ASR`, hệ thống tự chuyển sang whisper và kém hơn.

## 3. Chạy

```powershell
python .\scripts\run_demo.py
```

Lệnh này mở http://127.0.0.1:8000/. Lần đầu chạy, hệ thống tự tạo `data/team4shop.db` và các tài khoản demo.

- Tài khoản demo nằm trong `api/staff_routes.py`: `DEMO_STAFF_CREDS` cho nhân viên, `DEMO_CUSTOMER_CREDS` cho khách.
- Đặt trần chi phí LLM: `python .\scripts\run_demo.py --max-cost-vnd 2000`.
- Bắt đầu lại từ đầu: `--reset` chỉ xóa bộ nhớ Agent, không xóa tài khoản và chat.

**Chỉ mở MỘT server.** Mỗi server nạp reranker hai lần. Hai server cùng lúc sẽ làm máy cạn RAM và `mcp-memory` báo lỗi `Connection closed`. Máy yếu thì thêm `VECTOR_BACKEND=tfidf` vào `.env`.

## 4. Các trang

| Trang | Dùng cho |
|---|---|
| `/ui/customer/` | khách chat web |
| `/ui/staff/` | nhân viên: Call Brief, phiếu chuyển máy, lọc kênh Web / Zalo / Facebook / Hotline |
| `/ui/channels/` | chọn kênh giả lập |
| `/ui/channels/facebook/` | Messenger giả lập (nhiều khách) |
| `/ui/channels/zalo/` | Zalo OA giả lập |
| `/ui/channels/hotline/` | gọi điện: nhập SĐT → Gọi → nói (VAD tự bắt, hoặc giữ Space) → Cúp máy. Cần micro, mở bằng `127.0.0.1`, không qua ngrok |

Khi chưa đặt token Zalo/FB trong `.env`, các kênh này chạy ở chế độ giả lập và không gửi gì ra ngoài. **Để quay demo trên máy khác, dùng chế độ giả lập này.** Messenger thật của Fanpage chỉ gửi webhook tới một URL duy nhất, và URL đó đang trỏ vào máy chủ dự án. Muốn chuyển Messenger thật sang máy khác thì phải có token, mở ngrok trên máy đó và đăng ký lại webhook trong Meta App. Làm vậy máy chủ dự án sẽ thôi nhận tin (xem `docs/KET_NOI_ZALO_FB.md`).

## 5. Kịch bản quay

Xem `submission/DEMO_SCRIPT.md` (5–8 phút):
- **Cuộc 1:** khách mới được tư vấn, báo giá kèm khuyến mãi, rồi hẹn "hỏi người nhà".
- **Cuộc 2:** cùng khách, vài ngày sau. Hệ thống hiện Call Brief, mở đầu bằng câu xác nhận tiếp nối, không hỏi lại, rồi chốt đơn.

Câu chữ của agent thay đổi mỗi lần chạy, nên khi quay hãy bám theo nội dung (tool được gọi, giá, thứ tự các bước), không bám từng chữ.

## 6. Lỗi hay gặp

- `mcp-memory` báo `Connection closed`: đang mở hai server hoặc thiếu RAM. Tắt bớt server, hoặc đặt `VECTOR_BACKEND=tfidf`.
- Cuộc gọi không có tiếng: chưa cài `vieneu`, hoặc thiếu `model_TTS/`. Trường hợp này trình duyệt sẽ tự đọc.
- Trả lỗi 402: đã chạm trần chi phí `--max-cost-vnd`.
