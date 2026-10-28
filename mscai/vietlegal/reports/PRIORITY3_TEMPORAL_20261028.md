# Ưu tiên 3 — đối chiếu ngày tình huống với chứng cứ phiên bản

Đã thêm ngày tình huống tùy chọn vào biểu mẫu, API/SSE, lịch sử và kết quả tải xuống. Chức năng đối chiếu các ngày/quan hệ đã có chứng cứ, **chưa tự chọn văn bản áp dụng hoặc thay đổi thứ tự tìm kiếm theo ngày**. Corpus giữ 70.012 bản ghi / 70.003 đủ điều kiện tìm kiếm; chỉ mục CPU v4 có 195.211 đoạn, không nhập lại hoặc huấn luyện model.

## Cách dùng và phạm vi

Chọn **Ngày của tình huống (tùy chọn)** trước khi tra cứu. Kết quả ghi riêng ngày đã chọn và mốc rà soát dữ liệu. Mỗi nguồn có mục mở rộng đối chiếu theo ngày; ngày của kết quả đã nhận không đổi khi người dùng sửa ngày trên biểu mẫu cho lượt sau.

- So sánh riêng ngày ban hành/lập của bản văn bản với mốc hiệu lực chung. Trường metadata `publication_date` trong các danh mục hiện tại nhận diện ngày văn bản, **không mặc định là ngày đăng Công báo hoặc ngày xuất hiện online**. Bản văn bản lập sau ngày tình huống vẫn có thể ghi mốc chung trước đó; không suy ra toàn bộ nội dung chưa áp dụng chỉ từ ngày này.
- Phân biệt mốc quan hệ sửa đổi/thay thế/hướng dẫn sau ngày đã chọn, không muộn hơn ngày đã chọn hoặc chưa xác định. Hiển thị số hiệu và liên kết điều làm chứng cứ.
- Bản hợp nhất không có mốc hiệu lực độc lập; sửa đổi chưa tích hợp được ghi riêng theo mốc liên kết. Không tự ghép nội dung.
- Nguồn có mốc riêng theo điều/đối tượng giữ nguyên lưu ý và chứng cứ. Không tự phân loại hồ sơ hoặc quyết định chuyển tiếp.
- Khi ngày đã chọn sau mốc rà soát, cảnh báo chưa kiểm tra đầy đủ văn bản phát sinh sau mốc đó. Nguồn thiếu ngày hoặc ngày metadata không hợp lệ không bị suy đoán thành có hiệu lực.
- Lịch sử hiển thị ngày để phân biệt các lượt hỏi cùng một câu; khôi phục cả ngày và kết quả. Các lượt lưu cũ không có ngày vẫn mở được. Tệp tải giữ ngữ cảnh ngày, quan hệ, ghi chú và URL chứng cứ.

Ví dụ kiểm tra kỹ thuật: nguồn 23/2021 có quan hệ từ 352 với mốc 01/01/2026. Khi chọn 31/12/2025, giao diện ghi quan hệ có mốc **sau** ngày đã chọn; khi chọn 01/01/2026, ghi **không muộn hơn** ngày đã chọn. Cả hai trường hợp vẫn yêu cầu đọc điều khoản chuyển tiếp, không chứng nhận tình trạng áp dụng của một hồ sơ.

## API

`POST /api/v1/legal/chat` và `/api/v1/legal/chat/stream` nhận thêm trường `as_of` tùy chọn:

```json
{"message":"Doanh nghiệp kinh doanh dịch vụ việc làm phải ký quỹ bao nhiêu tiền?","as_of":"2025-12-31"}
```

Chỉ nhận ngày lịch ISO `YYYY-MM-DD` hoặc `null`; từ chối số, boolean, ngày sai, dạng thiếu số và timestamp bằng HTTP 422. Khi bỏ trống, giữ hành vi mặc định, không tự lấy ngày hôm nay hoặc suy ngày từ câu hỏi.

Có ngày thì `answer.temporal_context` ghi ngày, mốc rà soát, giới hạn và `ranking_changed=false`; từng nguồn có `metadata.temporal_assessment` với các quan sát và `applicability_determined=false`. Không sửa metadata dùng chung giữa các yêu cầu, không làm ngày của lượt trước rò sang lượt sau.

## Kiểm chứng

- **198 kiểm thử Python đạt**, một cảnh báo deprecation Starlette/httpx. Có kiểm tra ranh giới ngày, bản hợp nhất, hiệu lực hồi tố theo metadata, mốc riêng, ngày không hợp lệ, nguồn thiếu mốc, bản án/án lệ, quá mốc rà soát, không đổi ID/excerpt/thứ tự và không sửa corpus dùng chung.
- Production Next.js build thành công. Trình duyệt thật kiểm tra chọn ngày bằng điều khiển ngày, tra cứu, xem chứng cứ trên thẻ nguồn, bỏ ngày, khôi phục lượt có ngày, mở lịch sử cũ không ngày và tra cứu mới sau khôi phục. Ảnh local `data/runtime/temporal-proof.png`.
- Tải kết quả qua trình duyệt và đọc lại tệp UTF-8 thực tế: có ngày đã chọn, quan sát theo ngày, số hiệu, mốc và URL chính thức. [Kiểm tra export](temporal_20261028/export_qa.json) giữ SHA256 tệp; bản chứng minh local `data/runtime/temporal-export-proof.md`. Trình duyệt tạo tệp thử `vietlegal-tra-cuu.md` trong Downloads.
- [HTTP bản cuối](temporal_20261028/final_deployed_verification.json): trước/sau mốc thay thế, mốc chung và ngày công bố khác nhau, bản hợp nhất có sửa đổi, mốc thủ tục riêng, quá mốc rà soát, từ chối ngày sai và SSE giữ cùng ngày. ID, thứ tự và excerpt giữa các lượt có/không ngày được đối chiếu bằng nhau. Báo cáo `deployed_verification.json` là lượt trước tinh chỉnh lời giải thích và nhãn ngày trong lịch sử.
- Smoke UI/proxy/SSE/đọc nguồn/sáu tình huống đạt trên dịch vụ khởi động lại. Corpus/chỉ mục và dữ liệu pháp lý đã chốt giữ nguyên.
- [Provenance mã](temporal_20261028/implementation_provenance.json) lưu hash byte runtime và Git staging, kèm hash chuẩn hóa LF; khác biệt xuống dòng Windows/Git không bị nhầm thành thay đổi thuật toán. Các báo cáo HTTP mặc định có hash pipeline/phạm vi khớp tệp runtime; tinh chỉnh cuối chỉ bổ sung lời giải thích theo ngày và nhãn lịch sử, đã kiểm tra lại riêng qua HTTP/UI.
- Hồi quy mặc định qua proxy: **40/52**, **12/12**, **12/16**; các ca lỗi giữ nguyên so với đợt trước, không đổi nhãn. [So sánh](temporal_20261028/comparison.json). Đây là bộ chẩn đoán AI, không phải thẩm định độ đúng pháp lý hoặc tập độc lập mới.
- p95 HTTP lần này: chính **3,57 giây**, bổ sung **3,50 giây**, fresh cũ **2,82 giây**; có công việc QA chạy cùng máy. Chưa đạt mọi bộ dưới 2,5 giây và chưa kiểm thử tải. Phép đo không bao gồm khởi động backend.

## Phần còn lại

Ưu tiên 3 chưa hoàn tất. Chức năng này là đối chiếu chứng cứ ngày, chưa phải bộ máy xác định luật áp dụng theo ngày ở cấp điều/khoản. Nguồn cũ hoặc nguồn có mốc chung chưa tới vẫn có thể xuất hiện, kèm đối chiếu; thứ tự chưa điều chỉnh theo thời điểm. Cần hoàn thiện lịch sử sửa đổi theo điều, quan hệ của các phiên bản Pháp điển, điều khoản chuyển tiếp, phụ lục/biểu mẫu và đánh giá pháp lý độc lập trước khi tự lọc hoặc ưu tiên nguồn theo ngày. Chưa bật mô hình tổng hợp kết luận; Qwen/GPU/training vẫn hoãn.
