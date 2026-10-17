# Thẩm định trước khi train/benchmark

- Đối chiếu toàn văn và nguồn chính thức, không suy ra tính chất pháp lý chỉ từ nhãn dataset.
- 9 dòng is_precedent chỉ có 8 precedent_number khác nhau. Dòng 44/2021/AL mở đầu bằng quyết định 10/2021/KDTM-GĐT: cần kiểm tra liên hệ văn bản/án lệ trước khi gán đáp án chuẩn.
- Đối chiếu Điều 301, điều kiện áp dụng, phần nghĩa vụ vi phạm và ngoại lệ; không thay bằng toàn bộ giá trị hợp đồng.
- Kiểm tra record ID, nội dung evidence, hiệu lực tại thời điểm vụ việc và ngữ cảnh bị cắt.
- Review 100% trap, SFT liên quan Điều 301/44 và ít nhất 15% phần còn lại theo runbook. Mã train hiện yêu cầu mọi dòng được ghi nhận reviewed/reviewer: đây là cổng bảo thủ hơn; không tự gán reviewed=true cho phần chưa kiểm tra.
- Tách train/validation/test theo câu hỏi; nhóm trap NLI dành cho test. Pilot không dùng làm validation train; held-out không dùng để chọn ngưỡng.
- Mỗi quyết định giữ/loại ghi reviewer, ngày, lý do. Không biến model tự chấm thành thẩm định chuyên môn.
- Sau review pilot: lưu bản mới eval/pilot_30_questions.jsonl. Tạo 15 câu held-out độc lập, kiểm tra trùng bằng validate_splits và lưu SHA256 cạnh file (.sha256). Chưa có held-out được soạn/thẩm định trong lần triển khai này.
