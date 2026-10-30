# Đọc và kiểm tra nguồn ngay trong hỏi đáp

Ngày triển khai: 30/10/2026. Tích hợp các công cụ đang có vào một luồng sử dụng: hỏi tình huống → chọn căn cứ → đọc và đối chiếu nguồn cạnh kết quả.

## Cách sử dụng

1. Mở `/vietlegal`, nhập câu hỏi và tra cứu như trước.
2. Bấm mã `[E1]`, `[E2]` trên thẻ căn cứ hoặc nút **Đọc và kiểm tra nguồn**. Nếu có câu trả lời tổng hợp, mã trích dẫn trong câu trả lời cũng mở khung này.
3. Dùng các mục **Nội dung đã nhập**, **Nguồn và quan hệ**, **Lịch sử và so sánh**, **Hướng dẫn thi hành**, **MIX thử nghiệm** ngay trong khung đọc.
4. Bấm mã nguồn khác ở đầu khung để chuyển căn cứ. Các liên kết điều luật và chứng cứ trong công cụ mở tiếp trong khung; liên kết tới trang gốc vẫn mở trang nguồn.
5. Bấm **Đóng ×** hoặc Escape để trở về kết quả. **Mở nguồn toàn trang** mở thư viện trong tab khác khi cần đọc độc lập.

Desktop rộng hơn 1.050px hiển thị hai cột. **Mở rộng** cho phép đọc toàn màn hình. Điện thoại dùng khung toàn màn hình với nền bị khóa thao tác, vòng Tab nằm trong khung và nút đóng luôn ở đầu. Mục lục mặc định thu gọn trong khung để dành chỗ cho nội dung; thư viện độc lập vẫn mở sẵn mục lục.

## Ngữ cảnh và tính nhất quán

- Câu hỏi, bộ lọc, kết quả và lịch sử không bị thay bởi việc mở nguồn. URL của trang hỏi đáp không bị đổi khi đi qua các điều hoặc công cụ trong khung.
- Ngày tình huống lấy từ **kết quả đã tra**, không lấy từ ô lịch có thể vừa được sửa sau đó. Ngày này được điền sẵn vào đối chiếu chú thích, hướng dẫn và MIX. Khi không chọn ngày tình huống, các công cụ giữ cách khởi tạo ngày hiện có; đó không phải kết luận luật áp dụng.
- Tra câu hỏi mới hoặc mở lượt lịch sử khác sẽ đóng khung nguồn của lượt cũ. Đóng khung trả tiêu điểm về nút/mã trích dẫn đã mở nó.
- Chuyển nguồn hủy yêu cầu đọc trước; không lấy nội dung nguồn cũ gán cho trích dẫn mới. Bản nhập đã sửa ranh giới vẫn đi qua API chuyển hướng có thông báo. Nguồn không tìm thấy hiển thị lỗi và nút thử lại.
- Khung đọc và thư viện dùng chung `documents/DocumentReader.tsx` cùng các công cụ hiện có. Không nhúng iframe hoặc tạo bản sao logic đọc riêng.
- Chỉ nhấp thông thường vào liên kết điều trong khung mới được giữ tại chỗ. Ctrl/Meta/Shift và liên kết mở nguồn toàn trang giữ hành vi trình duyệt.

## Phạm vi giữ nguyên

Đây là tích hợp giao diện. Không tăng độ phủ dữ liệu, không đổi bộ truy hồi, không chạy/huấn luyện Qwen. Bản kiểm thử local dùng `config.bm25.yaml`, không cần GPU. Phụ lục/biểu mẫu tiếp tục tra trong công cụ riêng, không bị nhận nhầm thành điều luật của reader.

Các giới hạn của từng công cụ vẫn hiển thị: nguyên văn là phần đã nhập; quan hệ/chỉ dẫn chỉ trong tập đã có chứng cứ; MIX giới hạn 4 điều/5 thao tác và tiếp tục chặn thiếu nhánh chuyển tiếp, thiếu nguồn hoặc ngày sau mốc rà soát. Xem [MIX](CONTROLLED_MIX.md), [hướng dẫn](GUIDANCE_READER.md), [chỉ dẫn thay đổi](INLINE_INSTRUCTIONS.md).

Kết quả kiểm tra và bản production: [báo cáo tích hợp](../reports/unified_source_workspace_20261030/verification.json), [hồi quy API](../reports/unified_source_workspace_20261030/api_regression.json).
