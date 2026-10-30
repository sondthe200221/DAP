# Thư viện và màn hình đọc văn bản — 30/10/2026

Đã bổ sung tab [MIX thử nghiệm](CONTROLLED_MIX.md) cho bốn điều đã mapping; những phạm vi khác vẫn đọc nguyên văn, không tự ghép.

Reader hiện có thêm [hướng dẫn thi hành và đọc song song](GUIDANCE_READER.md), cạnh các tab nguồn, lịch sử và so sánh. Quan hệ cấp văn bản và viện dẫn tới điều cụ thể được ghi riêng.

Đợt đầu của lộ trình tham khảo LuatVietnam đã triển khai tại `/vietlegal/documents`. Có tìm số hiệu/tên, lọc nguồn/loại, phân trang, mục lục điều, đọc nguyên văn từng bản ghi, đi tới đoạn đánh số, đánh dấu cụm từ, permalink và bản gốc. Trích dẫn AI và thẻ nguồn mở reader theo đúng record ID; thư viện Công báo cũng có liên kết đọc.

## Phạm vi dữ liệu

Reader tổ chức 70.417 bản ghi đủ điều kiện thành các nhóm nguồn trong snapshot local đang kiểm tra; số nhóm thực tế được ghi trong báo cáo API. Đây không phải tổng số văn bản duy nhất đã được xác minh. Một văn bản có thể xuất hiện ở nhiều đề mục Pháp điển; các nhóm đó giữ riêng. Số hiệu thiếu năm, chưa nhận diện được loại hoặc VBHN thiếu ngày không tự được gom. Luật/nghị quyết cùng số hiệu cũng được tách. Bản công bố chính thức được phân biệt theo số hiệu, ngày và URL công bố, không trộn với nhóm Pháp điển.

39 bản công bố chính thức có 3.042 điều đang dùng. Hai bản nhập cũ bị dính phụ lục không xuất hiện trong mục lục; permalink trỏ vào ID cũ được chuyển sang bản sửa và có thông báo. Nguồn án lệ chưa xác minh vẫn bị loại. Bản án và trích đoạn án lệ được giữ ở phạm vi từng nguồn, không gọi là văn bản luật hoàn chỉnh.

Màn hình đọc ghi rõ “nội dung đã nhập”. Chưa chứng nhận đầy đủ toàn văn, phụ lục, hiệu lực hoặc tính áp dụng. Các khoảng số điều là tín hiệu kiểm tra, không phải bằng chứng thiếu hoặc bãi bỏ. Các đoạn khoản/điểm được nhận diện theo bố cục dòng và có offset/hash; chưa là mapping pháp lý độc lập.

## API mới

- `GET /api/v1/legal/documents?q=...&source=...&doc_type=...&offset=0&limit=20`: tìm nhóm nguồn, tối đa 50 kết quả/trang.
- `GET /api/v1/legal/documents/by-record/{record_id}`: xác định đúng nhóm đọc và bản sửa nếu ID cũ đã được thay.
- `GET /api/v1/legal/documents/{document_id}`: thông tin nhóm, mục lục, phạm vi, bản gốc và quan hệ đã có.
- `GET /api/v1/legal/documents/{document_id}/sections/{record_id}`: nguyên văn, hash và anchor bố cục. Record ngoài nhóm trả 404.

Catalog chỉ đọc snapshot; không cần khởi tạo embedding hay LLM. Nếu sau đó người dùng mở chat, pipeline có thể tái dùng snapshot đã nạp. Endpoint `/records/{id}` cũ giữ tương thích.

## Chạy trên máy local hiện tại

Cấu hình BGE/Qwen của nhánh `codex/vietlegal-runtime-readiness` được giữ nguyên. Corpus nhập và index BGE được nhánh đó tham chiếu chưa có trong checkout này. Để nghiệm thu reader bằng dữ liệu canonical local, đã dùng profile BM25 không cần model:

```powershell
# Chỉ chạy nếu ứng dụng chưa phục vụ ở các cổng này.
.venv/Scripts/python.exe scripts/run_local.py --config config.bm25.yaml --backend-port 8123 --ui-port 5273
```

Mở `http://127.0.0.1:5273/vietlegal/documents`. Đây là profile chạy phiên kiểm thử, không phải thay cấu hình mặc định hoặc dựng lại model BGE. Khi có đủ asset, reader dùng cùng API trên profile BGE.

## Kiểm chứng

- Toàn bộ suite Python: **236 test đạt**. Bảy ca mới kiểm danh tính bản công bố, loại/năm văn bản, phân tách đề mục, chuyển bản sửa, nguồn bị chặn, sắp xếp, URL an toàn, Unicode/CRLF, phân trang và không tải model cho API reader.
- Build Next.js production đạt, gồm route mới.
- `scripts/check_document_reader.py`: **203 kiểm tra** qua proxy production; đọc mục lục 39 công bố, đối chiếu nguyên văn/hash hai đầu mỗi công bố, resolve ID, các đầu vào sai và trích đoạn án lệ. [Kết quả](../reports/reader_20261030/deployed_verification.json).
- Smoke chat BM25 → record được chọn → reader: nội dung giữ nguyên.
- Kiểm tra trình duyệt: tìm 44/VBHN-VPQH, mở Điều 3, đánh dấu 32 vị trí cụm từ, nguồn/thành phần hợp nhất, refresh permalink, cuộn trang, mobile 390px không tràn ngang. Ảnh ở `data/runtime/reader-desktop.png` và `reader-mobile.png`, không đưa dữ liệu runtime vào Git.

## Các bước sau

Đã bổ sung [lịch sử và so sánh nguyên văn](DOCUMENT_CHANGES.md), tiếp đó là [chỉ dẫn thay đổi trong nội dung](INLINE_INSTRUCTIONS.md): 1.358 vị trí theo chú thích XML gốc, trên 602 điều của 17 bản công bố. Chưa hoàn tất lịch sử đầy đủ cấp khoản, mapping pháp lý giữa các bản đánh số lại hoặc MIX. Nhãn theo chú thích không thay thế việc đối chiếu phạm vi tác động và tính áp dụng.
