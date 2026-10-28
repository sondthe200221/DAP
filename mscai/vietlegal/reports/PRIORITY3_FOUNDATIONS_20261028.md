# Ưu tiên 3 — bổ sung văn bản nền và sửa kiểm kê, 28/10/2026

Đã nhập thêm **724 điều từ 9 công bố chính thức**, sửa kiểm kê nhầm thiếu luật và cập nhật ứng dụng. Tổng **69.878 bản ghi, 69.869 tìm kiếm được**; chín nhãn án lệ chưa xác minh vẫn bị chặn. Không huấn luyện, không chạy Qwen hoặc dùng GPU.

## Công bố nhập thêm

| Số hiệu / ngày công bố | Nội dung | Điều |
|---|---|---:|
| 100/VBHN-VPQH, 22/04/2026 | Các tổ chức tín dụng | 213 |
| 42/VBHN-VPQH, 16/03/2026 | Dữ liệu | 46 |
| 116/2025/QH15 | An ninh mạng | 45 |
| 124/2025/QH15 | Giáo dục nghề nghiệp | 45 |
| 74/2025/QH15 | Việc làm | 55 |
| 86/VBHN-VPQH, 27/03/2026 | Tài nguyên nước | 86 |
| 53/VBHN-VPQH, 23/03/2026 | Địa chất và khoáng sản | 115 |
| 20/2023/QH15 | Giao dịch điện tử | 53 |
| 14/2022/QH15 | Phòng, chống rửa tiền | 66 |

Đây là các bản công bố theo ngày, **không chứng nhận là phiên bản mới nhất đầy đủ đến ngày rà soát**. Bản hợp nhất không có ngày hiệu lực độc lập. Chưa nhập mọi phụ lục, biểu mẫu, chú thích hoặc sửa đổi sau ngày công bố.

Danh mục `official/foundation_sources_20261028.json` giữ URL, hash tệp, ngày lấy, số điều, vị trí trang/đoạn. Parser riêng nhận tiêu đề Unicode NFC/NFD và điều có hậu tố chữ, giữ nội dung nguồn ban đầu. Bao gồm đúng Điều 198a–198c trong luật tín dụng và 85a–85d trong luật địa chất, không nhập chúng chung vào điều trước. Thêm fonttools cho bộ đọc PDF; kiểm tra lại hash nội dung cho kết quả giống bản trích ban đầu.

Đã sửa hai trường `last_article` trong metadata danh mục: tín dụng 37 → 210; đăng ký doanh nghiệp 26 → 124. Số lượng và nội dung điều thực tế đã nhập đúng, các JSONL cũ không đổi byte. Ghi nhận tại `legal_data_20261028/source_catalog_corrections.json`; importer nay kiểm tra cả số điều và điều cuối, thay vì chỉ số lượng.

## Sửa thiếu hụt giả trong bảng kiểm kê

Một số ghi chú Pháp điển chỉ ghi “Luật số …”, nên tìm tên đầy đủ báo thiếu dù điều luật đã có. Đã đối chiếu **24 cặp số hiệu/tên với trang chính thức**, lưu hash trang và tiêu đề. Dùng cả số hiệu và loại văn bản trong ghi chú nguồn; không đồng nhất luật với nghị quyết có cùng số/năm/cơ quan. 2.973 bản ghi được gắn tên đã đối chiếu, **không gắn thêm xác nhận nội dung hay hiệu lực**.

Một số trang Công báo gọi luật Chăn nuôi, Trồng trọt, Phòng chống tham nhũng là “Nghị quyết” trong tiêu đề. Giữ cờ xung đột nhãn cổng, cảnh báo và ghi chú nguồn của bản ghi; không lấy nhãn cổng để đổi loại văn bản hàng loạt.

[Bảng kiểm kê mới](legal_data_20261028/COVERAGE_GAPS.md) khớp được **77 mục trong checklist văn bản nền cho 38 lĩnh vực**. Đây là checklist hữu hạn, không phải danh mục mọi quy định doanh nghiệp. Số điều trùng, bị bãi bỏ hoặc thiếu khỏi một phiên bản vẫn cần rà riêng. Cả 38 lĩnh vực tiếp tục hiển thị nguồn một phần, chưa được chứng nhận đầy đủ/hiện hành.

## Hiệu lực và quan hệ có chứng cứ

Sổ phiên bản mới `official/legal_registry_20261028.json` có **21 công bố và 25 quan hệ**. Giữ sổ ngày 27/10 riêng. Quan hệ từ VBHN bắt buộc ràng buộc ngày công bố và ID/hash điều chứng minh, tránh gắn nhầm số hiệu tái sử dụng.

- Thêm các quan hệ về an ninh mạng, giáo dục nghề nghiệp, việc làm, giao dịch điện tử, rửa tiền, tín dụng, tài nguyên nước và khoáng sản. Ngoại lệ/chuyển tiếp được giữ trong ghi chú, không xóa mọi nguồn lịch sử.
- Luật 116/2025 quy định Luật An toàn thông tin mạng 86/2015 và Luật An ninh mạng 24/2018 hết hiệu lực; checklist nền hiện tại không tiếp tục báo thiếu luật cũ như một yêu cầu luật hiện hành độc lập.
- Trang thuộc tính Luật Giao dịch điện tử ghi hiệu lực **22/06/2023**; khoản 1 Điều 52 PDF quy định **01/07/2024**. Đã render/đối chiếu trang gốc và lưu bất đồng. Runtime dùng mốc trong điều khoản, hiển thị cả giới hạn và điểm bất đồng.
- Bản hợp nhất Luật Dữ liệu và Luật Tài nguyên nước lập trước sửa đổi tại Điều 43 Luật 116/2025; có cảnh báo phiên bản kèm ID/hash điều chứng minh. Luật 116 còn sửa Luật Giao dịch điện tử và Luật Thuế thu nhập doanh nghiệp; các quan hệ này được lưu riêng. Chưa tự tích hợp câu chữ sửa đổi vào văn bản gốc.
- Tất cả 68.032 bản ghi luật vẫn có `current_validity=not_fully_verified`. Có 1.126 điều thuộc công bố đã đối chiếu mốc, 740 có quan hệ được đối chiếu và 66.166 chưa đối chiếu hiệu lực ở các đợt này. Không quy đổi số điều thành số văn bản đã thẩm định.

## Tra cứu và hồi quy

Thêm cách hỏi về môi giới/sàn dữ liệu, dịch vụ việc làm, địa chất/khoáng sản và nước dưới đất. Đây là nhận diện lĩnh vực có nguồn, không suy ra câu trả lời pháp lý từ từ khóa.

Lỗi hải quan được xử lý bằng chính sách định tuyến: khi câu hỏi nêu rõ “hải quan/thông quan”, ưu tiên chủ đề hải quan 26 thay vì trộn ngay nguồn thuế chung 33. Câu xuất nhập khẩu chung vẫn giữ phạm vi rộng; câu có thuế vẫn đi nhánh thuế; bộ lọc số hiệu/chủ đề tường minh của người dùng không bị ghi đè.

| Bộ chẩn đoán giữ nhãn | Đợt 27/10 | Đợt này |
|---|---:|---:|
| Chính: Hit@5 ID tham chiếu | 40/52 | 40/52 |
| Bổ sung: Hit@5 | 11/12 | 12/12 |
| Fresh cũ, chỉ còn dùng hồi quy | 12/16 | 12/16 |

Bộ chính MRR@5 0,650; bổ sung 0,799; bộ fresh cũ 0,672. Trạng thái ngoài pháp lý/bộ lọc trống giữ đúng; hai ca sai nhận diện của bộ fresh cũ vẫn còn. Đây là các bộ chẩn đoán AI đã sử dụng, **không phải gold độc lập hay tỷ lệ đúng pháp luật**. Bộ hồi quy chạy trước khi gắn thêm metadata tên chuẩn và một số cảnh báo phiên bản; nội dung, chỉ mục và thuật toán truy xuất giống bản phục vụ. Các metadata này không tham gia xếp hạng.

p95 đo theo từng bộ khoảng **2,44 / 2,67 / 2,37 giây** trên máy hiện tại, có công việc kiểm kê chạy cùng lúc. Bộ bổ sung vượt mốc mục tiêu cũ 2,5 giây; chưa kiểm thử tải hoặc tuyên bố mọi lượt dưới 2,5 giây.

## Bàn giao kỹ thuật

- Chỉ mục mới `data/cpu-dense-v3-foundations`: **194.885 đoạn**, xác minh và giữ 193.375 vector đoạn của bản trước, thêm 1.510 đoạn cùng model/revision. Cả hai chỉ mục cũ được giữ; không ghi đè.
- **167 kiểm thử Python đạt**, gồm cấu trúc điều có chữ, dấu Unicode, ràng buộc ngày VBHN, phân biệt luật/nghị quyết, cảnh báo phiên bản và bộ lọc hải quan.
- Kiểm tra qua proxy thực tế: đủ **724 điều giữ nguyên hash**, chín truy vấn lọc số hiệu và bốn tình huống; xác nhận metadata hiệu lực, tên chuẩn và sửa hải quan. Xem `legal_data_20261028/deployed_verification.json`.
- Smoke HTTP/UI/proxy/SSE/đọc nguồn/sáu tình huống đạt. Giao diện giữ bản production hiện có; metadata mới hiển thị qua thẻ nguồn và lưu trong kết quả.

Tái lập từ thư mục profile, dùng Python `.venv` và extra `ingest`:

```powershell
.venv/Scripts/python.exe scripts/prepare_foundation_sources.py
.venv/Scripts/python.exe scripts/import_foundations.py
.venv/Scripts/python.exe scripts/build_foundation_registry.py
.venv/Scripts/python.exe scripts/audit_legal_data.py --output-dir reports/inventory-repeat
# Thư mục đầu ra phải chưa tồn tại:
.venv/Scripts/python.exe scripts/build_cpu_dense_index.py --output data/cpu-dense-repeat --extend-from data/cpu-dense-v2-legal-updates
```

## Phần tiếp tục của ưu tiên 3

Đối chiếu lịch sử sửa đổi/phiên bản và mốc theo từng điều; kiểm kê hướng dẫn, xử phạt, thủ tục, phụ lục và biểu mẫu theo lĩnh vực. Đặc biệt phải phân biệt nội dung bản hợp nhất, thời điểm sửa đổi có hiệu lực và thời điểm tình huống. 77 mục đã khớp không đóng những việc này. Chưa có bộ máy tự quyết định luật áp dụng theo ngày hay thẩm định pháp lý độc lập; Qwen và training vẫn hoãn.
