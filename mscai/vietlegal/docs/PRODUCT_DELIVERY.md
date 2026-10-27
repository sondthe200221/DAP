# Mốc bàn giao sản phẩm

Cập nhật 26/10/2026 theo yêu cầu của người dùng: hoàn thiện ứng dụng trước; hoãn tải/chạy Qwen 7B và huấn luyện model. Không dùng việc thẩm định thêm từng án lệ làm điều kiện chặn phát triển sản phẩm.

## Mốc 1 — Ứng dụng tra cứu dùng được từ đầu đến cuối

- Một lệnh mở backend + UI; kiểm tra dữ liệu/dependency/cổng trước khi chạy, có log rõ ràng và dừng đúng các tiến trình đã tạo.
- Hỏi đáp theo phạm vi có dữ liệu (38 nhóm pháp lý liên quan đến doanh nghiệp và án lệ được xác minh; xem bảng độ phủ); lọc nguồn; phân biệt tìm thấy đoạn nguồn, không có căn cứ, ngoài phạm vi, model lỗi và trích dẫn bị chặn. Nếu corpus thiếu nguồn chuyên ngành thì trả thông báo thiếu căn cứ, không đánh đồng với câu hỏi ngoài nghiệp vụ.
- Đọc đoạn trích hoặc toàn bộ bản ghi; mở URL gốc; mã trích dẫn liên kết tới nguồn.
- Lịch sử 20 lượt lưu tại trình duyệt; xóa lịch sử, sao chép và tải kết quả kèm nguồn.
- Kiểm thử qua HTTP thật, trình duyệt desktop/mobile; build production.

Được nghiệm thu khi các ca này chạy trên bản production và không còn trạng thái giả, số lượng hoặc thời gian giả. Chế độ hiện tại là **tra cứu đoạn nguồn**, chưa phải sản phẩm trả lời tổng hợp chất lượng cao.

## Mốc 2 — Chất lượng tìm kiếm và câu trả lời

Đã có đường cơ sở 68 tình huống và bản sửa tiếng Việt: [kết quả trước/sau](../reports/VIETNAMESE_RETRIEVAL_IMPROVEMENT.md). Luồng thực tế tìm được điều tham chiếu tăng từ 29/52 lên 36/52; không dấu/viết tắt từ 3/12 lên 9/12. Bộ bổ sung có nguồn khác đạt 11/12 so với 6/12 trước sửa. Đây là các bộ chẩn đoán/hồi quy do AI soạn, chưa là kiểm định pháp lý độc lập. Còn phải cải thiện xếp hạng, nhiều nguồn hợp lệ và đủ ngữ cảnh.


- Đánh giá câu hỏi tình huống tự nhiên, mã điều luật, thiếu dữ kiện, nguồn không liên quan; tách bộ kiểm định khỏi câu đã dùng sửa thuật toán.
- Khi phần model được tiếp tục: chạy baseline model gốc trước, đo tốc độ/chất lượng thực tế; dùng model embedding phù hợp hoặc xác minh Nemotron cũ, không ghép vector khác không gian.
- Bật hybrid/reranker/sinh câu trả lời sau khi có số đo; kiểm tra câu trả lời có được nội dung nguồn hỗ trợ hay chỉ có mã trích dẫn hợp lệ.
- Fine-tune trên Colab/Kaggle là bước thử nghiệm sau baseline, chưa thực hiện trong giai đoạn hiện tại.

## Mốc 3 — Bản bàn giao có thể cài lại

- Chạy setup từ môi trường mới, kiểm tra nhập dữ liệu và khởi động lại; xác định rõ yêu cầu máy.
- Kiểm thử mất kết nối, hủy yêu cầu, model không có, bản ghi không tồn tại, lịch sử đầy và dữ liệu nguồn thay đổi.
- Hướng dẫn sử dụng, danh sách giới hạn đã biết, kịch bản demo và báo cáo kết quả đo thực tế.

Các mốc được báo cáo theo tính năng sử dụng được và bằng chứng kiểm thử, không theo số lượng file hoặc script đã tạo.
