# VietLegal — bản nâng cấp độc lập

Mã và dữ liệu của bản này nằm tại `E:\SonDo\DAP\VietLegal-Upgrade`. Repository gốc `E:\SonDo\DAP\DAP` được giữ nguyên. Không dùng launcher cũ của repository gốc để khởi động bản nâng cấp.

## Chạy trên máy phát triển

1. Mở `Start-VietLegal-Upgrade.cmd` trong thư mục bản nâng cấp. Cổng riêng: giao diện 5273, API 8123, PostgreSQL 25433, Qdrant 6335. Máy hiện dùng chung Ollama 11434 với bản gốc để tránh nạp Qwen hai lần; máy phát triển riêng có thể dùng Ollama 11435.
2. Mở `http://127.0.0.1:5273/vietlegal`.
3. Tài khoản thử nghiệm đã được tạo với mật khẩu ngẫu nhiên, lưu tại `mscai/vietlegal/data/runtime/demo-access.json`. Tệp này bị Git bỏ qua. Không đưa tệp này lên GitHub hoặc gói chia sẻ công khai.
4. Chọn **Cuộc trao đổi mới**, nhập tình huống rồi hỏi tiếp trong cùng cuộc trao đổi. Tài liệu PDF có chữ/DOCX/TXT có thể đính kèm. Tệp scan chưa được đọc đủ chữ sẽ bị từ chối với trạng thái cần OCR, không tự lập chỉ mục từ phần văn bản thiếu.
5. **Tìm và đọc văn bản** mở thư viện và các chức năng đọc/đối chiếu hiện có. Kho chung và hồ sơ riêng được phân biệt khi trả lời.
6. **Sao chép kèm nguồn** và **Tải cuộc trao đổi** lưu cả nội dung trao đổi và nguồn của từng lượt.

Muốn dừng riêng UI/API/worker bản này, chạy `Stop-VietLegal-Upgrade.ps1`. Bản gốc, ngrok, Ollama dùng chung và database không bị dừng bởi script đó.

Đăng nhập quản trị có thể thêm tài liệu chung và duyệt công bố. Người quản trị phải đọc bản trích xuất, nhập tên, số hiệu, nguồn công bố, ngày và ghi chú trước khi công bố. Hệ thống không tự xác nhận mọi sửa đổi hay hiệu lực. Các quan hệ sửa đổi/MIX được giữ nguyên phạm vi đối chiếu; tài liệu mới không tự tạo quan hệ pháp lý.

Muốn tạo tài khoản khác, chạy trong `mscai/vietlegal`:

```powershell
.\.venv\Scripts\python.exe scripts/create_upgrade_user.py ten_nguoi_dung
.\.venv\Scripts\python.exe scripts/create_upgrade_user.py ten_quan_tri --admin
```

Mật khẩu nhập ẩn. Hội thoại lưu trong PostgreSQL, không phụ thuộc lịch sử trình duyệt. Xóa tệp ngăn dùng tệp trong các lượt truy xuất mới; nội dung đã xuất hiện trong lịch sử vẫn có thể nằm trong tin nhắn đã lưu.

## Dữ liệu và model

- PostgreSQL là nguồn bản ghi/các catalog đã khóa; Qdrant lưu vector BGE-M3 1024 chiều.
- NumPy/JSONL được giữ trong bản sao để nhập, so sánh và quay lại; runtime nâng cấp không đọc các tệp đó.
- Các catalog được bảo toàn nguyên byte trong PostgreSQL để giữ bằng chứng và mã băm hiện có. Những chức năng đọc hiện tại dùng adapter database; chưa có giao diện chỉnh sửa tự do catalog đã duyệt.
- Embedding mới dùng cùng BGE-M3 artifact. Qwen7B dùng cho điều phối, sinh và đánh giá trong cấu hình thử nghiệm. Cùng một model không tạo ra đánh giá độc lập của chuyên gia.
- Bộ kiểm tra LLM đang ở mức thử nghiệm, đối chiếu từng nhận định với các đoạn nguồn có mã ổn định. Không phải chứng nhận tư vấn pháp lý.
- Hồ sơ tải lên đi qua hàng đợi PostgreSQL và worker. Tệp gốc lưu trong kho đối tượng; phát triển dùng thư mục riêng, cloud dùng S3/Supabase Storage/Cloudflare R2.
- Nhập trùng đồng thời không tạo artifact lặp; hash NFC và fingerprint kiểm soát tái sử dụng embedding. Đây không phải tự xác định hai văn bản tương đương pháp lý.
- Tệp mới có thể được hỏi trong chat/kho tải lên; chưa tự tạo quan hệ sửa đổi, chuyển tiếp hoặc phạm vi MIX đã xác minh.

## Cấu hình cloud miễn phí

Lộ trình đang dùng là **Hugging Face ZeroGPU + Render Free + Supabase + Qdrant Cloud**.
Hướng dẫn đầy đủ, từng bước tại [HUONG_DAN_DEMO_CLOUD.md](HUONG_DAN_DEMO_CLOUD.md).

Chạy `Configure-VietLegal-Cloud.cmd` ở gốc bản sao để nhập cấu hình riêng. Thông tin
được lưu trong `mscai/vietlegal/data/runtime/cloud-private`, không đổi cấu hình local.
Dùng `scripts/migrate_cloud_free.py` để nhập snapshot công khai và vector cũ lên đúng
các đích cloud đã nhập; không chuyển tài khoản/hội thoại/hồ sơ riêng trên máy.

`render.yaml` chỉ có hai web service Free: API nhẹ và UI. Worker/model nặng chạy trong
Gradio ZeroGPU Space được tạo từ `deploy/hf-zerogpu`. `deploy/model-service` và
`deploy/render-paid-reference.yaml` là phương án tính phí tham khảo, không dùng cho lộ trình này.

Database là nguồn chính; cache tìm văn bản trên HF chỉ được xây lại từ PostgreSQL.
Không suy rằng các dịch vụ Free đủ tài nguyên trước khi import/đo và nghiệm thu thực tế.

## Kiểm tra và sao lưu

```powershell
$env:VIETLEGAL_TEST_DATABASE='1'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/check_database_only.py
.\.venv\Scripts\python.exe scripts/check_qdrant_parity.py
.\.venv\Scripts\python.exe scripts/check_upgrade_runtime.py
.\.venv\Scripts\python.exe scripts/check_upload_lifecycle.py
.\.venv\Scripts\python.exe scripts/check_conversation_planning.py
.\.venv\Scripts\python.exe scripts/check_data_reconciliation.py
.\.venv\Scripts\python.exe scripts/check_upgrade_retrieval.py
.\.venv\Scripts\python.exe scripts/check_hybrid_features.py --base-url http://127.0.0.1:8123 --output reports/upgrade/recheck-features
.\.venv\Scripts\python.exe scripts/backup_upgrade.py --output data/backups/CHON_TEN_MOI
```

Sao lưu chứa hội thoại/tệp riêng nên phải giữ riêng tư. Sao lưu bucket đối tượng cùng thời điểm với database và Qdrant. Khôi phục thử vào database/collection mới trước; không ghi đè bản đang sử dụng. Đổi release/config chỉ sau khi kiểm tra đạt.

Kết quả thực tế và phần còn thiếu được ghi trong `UPGRADE_PROGRESS.md` và `mscai/vietlegal/reports/upgrade/`.
