# Ưu tiên 3 — phân biệt bảo hiểm và nhận biết phiên bản nguồn

Đã sửa ca BHXH bị nguồn BHTN cạnh tranh sau khi bổ sung nghị định, đồng thời làm rõ cảnh báo sửa đổi/thay thế trên giao diện. Corpus giữ **70.012 bản ghi / 70.003 đủ điều kiện tìm kiếm**, chỉ mục CPU v4 và các tệp nguồn không đổi. Không huấn luyện hoặc chạy Qwen/GPU.

## Thay đổi sử dụng được

- Câu nêu rõ BHXH/bảo hiểm xã hội tìm trong chủ đề 2 của corpus; câu nêu BHTN/bảo hiểm thất nghiệp/trợ cấp thất nghiệp tìm trong chủ đề 20. Viết tắt BHTN được nhận diện ưu tiên như BHXH để từ “người lao động” không lấn át ý định.
- Câu so sánh hai loại bảo hiểm tiếp tục dùng cả hai nhóm. Bộ lọc số hiệu/chủ đề của người dùng được giữ. Khi thiếu chủ đề tương ứng, trả thiếu nguồn thay vì tìm sang loại bảo hiểm khác. Đây là định tuyến nguồn, không xác định quyền hưởng hay pháp luật áp dụng cho một hồ sơ.
- Thẻ kết quả có nhãn rõ **có quy định thay thế/hết hiệu lực**, **có sửa đổi** hoặc **có văn bản hướng dẫn liên kết** trước đoạn trích. Danh mục bản gốc cũng dùng cùng nhãn.
- Liên kết quan hệ ghi loại quan hệ bằng tiếng Việt, số hiệu, điều làm chứng cứ, ngày bản hợp nhất nếu có và mốc hiệu lực của quan hệ. Khi chưa xác định mốc riêng thì ghi rõ. Nội dung sao chép/tải kết quả giữ thêm các liên kết và ghi chú này.

Nhãn dựa trên sổ chứng cứ đang có, không gắn “còn hiệu lực” hoặc “mới nhất” cho văn bản. Không xóa nguồn lịch sử, không tự hợp nhất sửa đổi, không tự suy ra điều khoản nào áp dụng cho tình huống.

## Kiểm chứng

- **183 test Python đạt**, gồm ý định BHXH/BHTN có dấu/không dấu, câu so sánh, không khớp viết tắt trong từ dài, bộ lọc tường minh, thiếu nhóm nguồn và nhãn phiên bản không biến thành chứng nhận hiệu lực. Một cảnh báo deprecation Starlette/httpx.
- Build production Next.js thành công. Trình duyệt thật hiển thị nhãn nguồn cũ 23/2021 trước đoạn trích và liên kết đến Điều 27 Nghị định 352, mốc 01/01/2026, lưu ý Điều 28 chuyển tiếp. Danh mục 165 hiển thị nhãn có sửa đổi. Nút sao chép hiện thông báo thành công; chưa đọc đối chiếu được nội dung clipboard ảo bằng công cụ UI.
- [Kiểm tra HTTP](insurance_routing_20261028/deployed_verification.json): bốn câu BHXH/BHTN đúng chủ đề, câu so sánh giữ rộng, bộ lọc số hiệu được tôn trọng, nhãn sửa đổi/thay thế nhất quán giữa API và danh mục. Không chỉ kiểm tra bằng fixture.
- [Hồi quy cuối qua ứng dụng thật](insurance_routing_20261028/http/main_evaluation.json): **40/52** câu có điều tham chiếu trong top 5, phục hồi từ 39/52. Ca `enterprise-v1-009` tìm lại điều neo; không sửa nhãn hoặc câu hỏi. Bộ bổ sung **12/12**, fresh cũ **12/16**. Đây là chẩn đoán AI, không phải độ chính xác pháp lý; bộ fresh đã dùng trước và chỉ còn giá trị hồi quy.
- Ba báo cáo trực tiếp trong `insurance_routing_20261028/` là lần đo trung gian trước bổ sung ưu tiên viết tắt BHTN; báo cáo trong `http/` là lần cuối trên dịch vụ đã khởi động lại. Phép đo HTTP gồm thời gian qua proxy, không đo thời gian khởi động backend và không chạy phép đo raw.
- p95 HTTP lần cuối: chính **2,42 giây**, bổ sung **2,68 giây**, fresh cũ **2,74 giây**. Không đạt mọi bộ dưới 2,5 giây; đây không phải phép kiểm thử tải. Hash mã định tuyến/phạm vi trong cả ba báo cáo cuối đã đối chiếu với nguồn đang bàn giao. [So sánh với đợt trước](insurance_routing_20261028/comparison.json) chỉ có ca BHXH nêu trên đổi từ lỗi sang đạt; không có ca đổi chiều thành lỗi.
- Hash mã trong kết quả đo là hash byte tệp chạy trên Windows. Git chuẩn hóa xuống dòng của `domains.py` và `pipeline.py`; đã kiểm tra nội dung trùng hoàn toàn sau chuẩn hóa LF, lưu riêng hash runtime/Git tại [provenance mã triển khai](insurance_routing_20261028/implementation_provenance.json). Các tệp dữ liệu pháp lý có manifest byte riêng không thay đổi.
- Smoke UI/proxy/SSE/đọc nguồn/sáu tình huống đạt. Ảnh local `data/runtime/insurance-version-proof.png`. Dịch vụ đã nạp bản sửa tại `http://127.0.0.1:5273/vietlegal`.

## Phần chưa hoàn tất

Nguồn cũ vẫn có thể đứng trước nguồn mới; nhãn giúp nhận biết, chưa giải quyết chọn phiên bản theo ngày. Bộ chính còn 12 trường hợp thiếu điều neo top 5 và một trường hợp đoạn trích không chứa phần neo; bộ fresh còn hai lỗi phạm vi. Chưa kiểm thử tải, chứng nhận đầy đủ hiệu lực corpus hay thẩm định pháp lý độc lập.

Ưu tiên 3 còn mở: tiếp tục đối chiếu sửa đổi, bản hợp nhất và hiệu lực theo điều; bổ sung hướng dẫn/xử phạt/thủ tục/phụ lục cho các lĩnh vực khác. Danh mục bản gốc chưa phải kho biểu mẫu có cấu trúc. Qwen/training vẫn hoãn.

```powershell
.venv/Scripts/python.exe eval/run_http_regression.py --output-dir reports/insurance-http-repeat
```

Chọn thư mục kết quả mới; lệnh gọi ứng dụng đang chạy qua proxy và giữ nguyên bộ câu hỏi đã khóa.
