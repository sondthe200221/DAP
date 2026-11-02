# Mốc bàn giao sản phẩm

02/11/2026: [đợt hoàn thiện không GPU](CPU_PRODUCT_RELEASE.md) thêm tìm nội dung theo cụm từ/mã điều, bộ lọc và kết quả gom theo nguồn ngay trong màn hình chính; mở đúng đoạn khớp bằng reader dùng chung. Có chế độ khởi động CPU rõ ràng, gói backup/restore/diff không ghi đè bản đang dùng và kiểm thử môi trường Python mới với dữ liệu khôi phục. Phạm vi dữ liệu/hiệu lực và MIX không tự mở rộng chỉ bằng việc thêm công cụ phát hành.

30/10/2026: [tích hợp đọc và kiểm tra nguồn ngay trong hỏi đáp](UNIFIED_SOURCE_WORKSPACE.md). Bấm mã trích dẫn/căn cứ mở khung đọc cạnh kết quả, dùng chung reader và đủ các công cụ đối chiếu hiện có. Giữ câu hỏi, ngày tình huống và URL; có chuyển nguồn, mở rộng, toàn màn hình trên điện thoại và thao tác bàn phím. Thư viện độc lập vẫn phục vụ tra cứu trực tiếp số hiệu/tên văn bản.

30/10/2026: [MIX thử nghiệm theo thời điểm](CONTROLLED_MIX.md) hỗ trợ 4 điều/5 thao tác trong nhóm Nghị định 168–296. Có chuyển tiếp tự khai, nguồn từng segment, dấu vết, export và chặn thiếu căn cứ/ngày ngoài mốc nguồn. Đây chưa phải engine hợp nhất toàn corpus hoặc chứng nhận tính áp dụng.

30/10/2026: thêm [chỉ dẫn hướng dẫn thi hành và đọc song song](GUIDANCE_READER.md), 8 quan hệ có chứng cứ và 22 liên kết viện dẫn điều. Phân biệt cấp văn bản/điều, luật gốc/bản hợp nhất, phiên bản chưa xác nhận, mốc chung và chuyển tiếp; không tự suy ra tính áp dụng.

30/10/2026: đã triển khai [thư viện và reader](DOCUMENT_READER.md), [lịch sử và so sánh nguyên văn](DOCUMENT_CHANGES.md), [chỉ dẫn thay đổi ngay trong nội dung](INLINE_INSTRUCTIONS.md). Có 1.358 vị trí theo chú thích gốc trên 602 điều của 17 bản công bố, bộ lọc mục lục, chứng cứ và đối chiếu mốc tương lai. Lịch sử toàn diện, mapping tác động pháp lý ngoài phần đã có chứng cứ và MIX còn chưa hoàn tất; không lấy nhãn chú thích làm chứng nhận tính áp dụng.

Cập nhật 26/10/2026 theo yêu cầu của người dùng: hoàn thiện ứng dụng trước; hoãn tải/chạy Qwen 7B và huấn luyện model. Không dùng việc thẩm định thêm từng án lệ làm điều kiện chặn phát triển sản phẩm.

## Trạng thái ưu tiên 3 — 28/10/2026

[Đợt nghiệm thu triển khai dữ liệu](../reports/PRIORITY3_ACCEPTANCE_20261028.md) đã hoàn thành phần kỹ thuật cho snapshot: 70.428 bản ghi, 70.417 searchable, 39 công bố, 1.746 trích đoạn bổ sung; sửa lỗi nhập, đối chiếu lời dẫn, mốc theo điều và tra ngày. 210 test đạt; bộ kiểm tra offline và production có thể chạy lại. Mặc định giữ độ liên quan; ưu tiên ngày là lựa chọn chủ động sau khi đo đối chứng.

**Ưu tiên 3 theo nghĩa dữ liệu đầy đủ và hiện hành toàn diện vẫn chưa đóng.** Còn chứng thực lịch sử phần lớn dataset, đối chiếu đầy đủ hướng dẫn/xử phạt/ngành/địa phương và thẩm định pháp lý độc lập. Không lấy tiêu chí nghiệm thu kỹ thuật thay các yêu cầu này. Các số liệu bên dưới là lịch sử từng đợt; trạng thái mới nhất nằm trong báo cáo nghiệm thu.

## Mốc 1 — Ứng dụng tra cứu dùng được từ đầu đến cuối

- Một lệnh mở backend + UI; kiểm tra dữ liệu/dependency/cổng trước khi chạy, có log rõ ràng và dừng đúng các tiến trình đã tạo.
- Hỏi đáp theo phạm vi có dữ liệu (38 nhóm pháp lý liên quan đến doanh nghiệp và án lệ được xác minh; xem bảng độ phủ); lọc nguồn; phân biệt tìm thấy đoạn nguồn, không có căn cứ, ngoài phạm vi, model lỗi và trích dẫn bị chặn. Nếu corpus thiếu nguồn chuyên ngành thì trả thông báo thiếu căn cứ, không đánh đồng với câu hỏi ngoài nghiệp vụ.
- Đọc đoạn trích hoặc toàn bộ bản ghi; mở URL gốc; mã trích dẫn liên kết tới nguồn.
- Lịch sử 20 lượt lưu tại trình duyệt; xóa lịch sử, sao chép và tải kết quả kèm nguồn.
- Kiểm thử qua HTTP thật, trình duyệt desktop/mobile; build production.

Được nghiệm thu khi các ca này chạy trên bản production và không còn trạng thái giả, số lượng hoặc thời gian giả. Chế độ hiện tại là **tra cứu đoạn nguồn**, chưa phải sản phẩm trả lời tổng hợp chất lượng cao.

## Mốc 2 — Chất lượng tìm kiếm và câu trả lời

Đợt mới nhất 28/10: [đối chiếu ngày tình huống](../reports/PRIORITY3_TEMPORAL_20261028.md) đã có trong UI/API/SSE, lịch sử và export; 198 test đạt. Giữ 40/52, 12/12, 12/16 trên hồi quy mặc định. Chưa tự quyết định văn bản áp dụng hoặc điều chỉnh xếp hạng theo ngày; ưu tiên 3 còn mở. Các đoạn sau ghi lịch sử từng đợt.

Đợt kỹ thuật mới nhất 28/10: đã sửa phân biệt BHXH/BHTN, giữ câu hỏi so sánh và bộ lọc tường minh; nguồn có sửa đổi/thay thế được gắn nhãn trước đoạn trích. Bộ chính phục hồi 39/52 → 40/52, bổ sung 12/12, fresh cũ 12/16; 183 test đạt. [Báo cáo phân biệt bảo hiểm và nhãn phiên bản](../reports/PRIORITY3_INSURANCE_20261028.md). Ưu tiên 3 còn mở; các đoạn tiếp theo ghi lịch sử từng đợt.

Cập nhật mới nhất 28/10: thêm 134 điều/4 nghị định, danh mục 36 bản công bố kèm tệp gốc và mốc áp dụng riêng. Runtime 70.012 bản ghi / 70.003 searchable; 172 test đạt. Hồi quy hiện tại 39/52, 12/12, 12/16; có một ca BHXH bị nguồn BHTN cạnh tranh, chưa sửa. Hiệu lực toàn corpus và ưu tiên 3 chưa hoàn tất. [Báo cáo nghị định hướng dẫn](../reports/PRIORITY3_GUIDANCE_20261028.md). Các số liệu ở các đợt dưới đây là lịch sử.

Ưu tiên 3 về dữ liệu đã có đợt bổ sung 363 điều/11 văn bản, kiểm kê 38 lĩnh vực và sổ hiệu lực/quan hệ có chứng cứ; giao diện công khai trạng thái chưa xác minh. Phần rà soát đầy đủ văn bản nền, hướng dẫn, phụ lục và hiệu lực vẫn còn việc cần làm: [báo cáo ưu tiên 3](../reports/PRIORITY3_LEGAL_DATA.md). Không đánh dấu hoàn thành dữ liệu chỉ vì đã có nguồn ở cả 38 nhóm.

Đợt tiếp ngày 28/10: thêm 724 điều/9 công bố; sửa kiểm kê thiếu tên, khớp 77 mục checklist nền; sổ 21 công bố/25 quan hệ và cảnh báo bản hợp nhất có sửa đổi sau ngày lập. Runtime 69.878 bản ghi / 69.869 searchable; 167 test đạt. Hồi quy hải quan sửa xong, bộ bổ sung trở lại 12/12; hiệu lực đầy đủ vẫn chưa đạt. [Báo cáo đợt văn bản nền](../reports/PRIORITY3_FOUNDATIONS_20261028.md).

Đã hoàn tất nâng cấp tìm kiếm CPU ở mức kỹ thuật có đo đối chứng: [ưu tiên 2](../reports/PRIORITY2_CPU_RETRIEVAL.md). Runtime dùng hybrid + MiniLM reranker; bộ chính tăng 36/52 → 41/52, bổ sung 11/12 → 12/12; fresh 12/16 giữ nguyên và MRR tăng. Vẫn cần đánh giá pháp lý độc lập, gán nhãn nhiều nguồn hợp lệ và hoàn thiện trả lời tổng hợp.


- Đánh giá câu hỏi tình huống tự nhiên, mã điều luật, thiếu dữ kiện, nguồn không liên quan; tách bộ kiểm định khỏi câu đã dùng sửa thuật toán.
- Khi phần model được tiếp tục: chạy baseline model gốc trước, đo tốc độ/chất lượng thực tế; dùng model embedding phù hợp hoặc xác minh Nemotron cũ, không ghép vector khác không gian.
- Bật hybrid/reranker/sinh câu trả lời sau khi có số đo; kiểm tra câu trả lời có được nội dung nguồn hỗ trợ hay chỉ có mã trích dẫn hợp lệ.
- Fine-tune trên Colab/Kaggle là bước thử nghiệm sau baseline, chưa thực hiện trong giai đoạn hiện tại.

## Mốc 3 — Bản bàn giao có thể cài lại

- Chạy setup từ môi trường mới, kiểm tra nhập dữ liệu và khởi động lại; xác định rõ yêu cầu máy.
- Kiểm thử mất kết nối, hủy yêu cầu, model không có, bản ghi không tồn tại, lịch sử đầy và dữ liệu nguồn thay đổi.
- Hướng dẫn sử dụng, danh sách giới hạn đã biết, kịch bản demo và báo cáo kết quả đo thực tế.

Các mốc được báo cáo theo tính năng sử dụng được và bằng chứng kiểm thử, không theo số lượng file hoặc script đã tạo.
