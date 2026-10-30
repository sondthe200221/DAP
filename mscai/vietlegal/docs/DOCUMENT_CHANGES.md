# Lịch sử có chứng cứ và so sánh nguyên văn — 30/10/2026

Mở `/vietlegal/documents`, chọn một nguồn rồi mở tab **Lịch sử và so sánh**. Tính năng dùng snapshot hiện có; không cần GPU, LLM hay dữ liệu thời gian thực.

## Cách sử dụng

1. Chọn mục bên A. Lịch sử hiển thị ngày bản công bố, mốc chung, thành phần hợp nhất, quan hệ và lưu ý phiên bản đã có trong danh mục. Nếu mục có ghi chú Pháp điển hoặc quy tắc thời điểm riêng, chúng xuất hiện kèm phạm vi/chứng cứ. Các mốc chưa biết ngày được giữ riêng cuối danh sách.
2. Chọn bên B từ nhóm phiên bản đã đối chiếu, hoặc tìm bằng số hiệu/tên. Nhóm chỉ dùng `family_id` trong catalog, không đoán theo tên gần giống.
3. Chọn rõ mục bên B. Hệ thống không tự coi hai điều cùng số là tương đương pháp lý. Có thể chọn toàn bộ mục hoặc một đoạn đánh số theo bố cục dòng ở mỗi bên.
4. Bấm **So sánh hai phần đã chọn**. Kết quả phân biệt giống câu chữ, khác câu chữ, chỉ có bên A/B. Có thể ẩn phần giống nhau, giữ ngữ cảnh quanh phần thay đổi; UI nhận diện riêng trường hợp chỉ khác khoảng trắng/ngắt dòng. Mỗi bên giữ permalink, ngày bản công bố, URL gốc và SHA256 của phần đã chọn.

Các cột gọi là A/B vì người dùng có thể chọn theo bất kỳ thứ tự nào, kể cả nguồn chưa biết ngày. Ghi chú Pháp điển được gắn nhãn chưa đối chiếu độc lập. Ngày trong tương lai không bị loại khỏi lịch sử.

## API và giới hạn

- `GET /api/v1/legal/documents/{document_id}/history?record_id=...`: các sự kiện theo chứng cứ hiện có, sắp theo ngày và danh sách các bản cùng nhóm trong catalog. `record_id` tùy chọn, phải thuộc nhóm; thiếu nguồn hoặc sai nhóm trả 404. Không có sự kiện không chứng minh không có sửa đổi.
- `POST /api/v1/legal/documents/compare`: JSON gồm `left` và `right`, mỗi bên có `document_id`, `record_id`, `anchor_id` tùy chọn. ID sai nhóm trả 404; anchor không tồn tại hoặc phạm vi quá dài trả 422.
- Tối đa 30.000 ký tự và 4.000 token bố cục mỗi bên, 1.500 vùng kết quả. Không cắt âm thầm. Khi vượt giới hạn, UI yêu cầu chọn đoạn ngắn hơn. Khoản theo bố cục gồm các điểm con đến khoản tiếp; chọn điểm dừng ở anchor đánh số tiếp theo.
- Diff giữ nguyên Unicode, CRLF, khoảng trắng và dấu câu; các đoạn kết quả ghép lại đúng hai chuỗi nguồn. Offset là Unicode code point; hash nguồn và hash phần chọn tách riêng.
- Các API dùng reader catalog độc lập với model. Đổi lựa chọn hoặc rời tab hủy yêu cầu trên trình duyệt và xóa kết quả cũ. Thao tác so sánh không ghi vào corpus hoặc tạo văn bản hợp nhất.

## Ý nghĩa pháp lý của kết quả

Đây là lịch sử **theo chứng cứ đã nhập** và diff **câu chữ**. Chưa chứng nhận toàn bộ lịch sử sửa đổi, chưa ánh xạ điều/khoản giữa các lần đánh số lại, chưa xác định tác động sửa đổi hoặc bãi bỏ. Không suy ra hai phần tương đương pháp lý, không sinh bản MIX, không kết luận quy định đang áp dụng cho hồ sơ.

Chứng cứ hiệu lực/quan hệ từ registry đã ghim nguồn được phân biệt với lời dẫn hợp nhất và ghi chú nguồn. Mốc chung không thay thế các ngoại lệ, chuyển tiếp và thời điểm riêng. Đồng bộ nguồn định kỳ là công việc riêng trong tương lai.

## Kiểm chứng

Toàn bộ suite Python **250 test đạt**; build Next.js production đạt; **165 kiểm tra API mới** và **203 kiểm tra reader** qua proxy đạt. Desktop và mobile 390px không tràn ngang; đã kiểm tra tìm kiếm, đoạn đánh số, xóa kết quả cũ, đoạn trùng và khác biệt bố cục.

- `tests/test_document_changes.py`: khôi phục chính xác hai bên, Unicode/CRLF, thêm/xóa/thay chữ, hash, đoạn có điểm con, anchor sai, bản nhập đã thay, giới hạn, nhóm phiên bản, lịch sử tương lai/chưa rõ ngày, chứng cứ và API không tải model.
- `scripts/check_document_changes.py`: kiểm tra qua proxy production; lịch sử 39 bản Công báo, chứng cứ/hash, so sánh bản trong ít nhất ba nhóm catalog, kiểm tra đoạn đánh số và đầu vào lỗi. Kết quả trong [báo cáo API](../reports/document_changes_20261030/deployed_verification.json).
- Kết quả build, suite và QA giao diện ghi trong [báo cáo bàn giao](../reports/document_changes_20261030/verification.json).
