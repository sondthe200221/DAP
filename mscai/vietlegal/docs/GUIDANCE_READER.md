# Chỉ dẫn hướng dẫn thi hành và đọc song song — 30/10/2026

Mở một nguồn tại `/vietlegal/documents` rồi chọn **Hướng dẫn thi hành**, hoặc **Xem hướng dẫn cho mục này** trong phần đọc. URL thêm `view=guidance` để mở trực tiếp tab này.

## Luồng sử dụng

1. Chọn mục bên đang đọc. Các quan hệ có viện dẫn trực tiếp tới mục đó xếp trước, tiếp theo là quan hệ cấp văn bản. Bộ lọc **Chỉ liên kết tới mục đang đọc** ẩn những quan hệ chưa ghép tới mục cụ thể.
2. Bấm **Đọc song song** để mở đúng điều có liên kết. Hai bên hiển thị nguyên văn, số hiệu, permalink, nguồn gốc và hash. Mỗi bên có vùng cuộn riêng; mobile xếp hai vùng theo chiều dọc.
3. Có thể chọn mục khác trong nguồn đọc cùng. Khi không có chứng cứ liên kết riêng giữa hai mục đang chọn, UI ghi rõ đây là lựa chọn để tra cứu, không tự gọi là cặp điều hướng dẫn tương ứng.
4. Mở **Phạm vi quan hệ hướng dẫn**, **Chứng cứ viện dẫn** hoặc **Chứng cứ mốc chung** để đọc trích đoạn gốc và đi tới điều dẫn chứng. Mốc chung theo ngày được phân biệt còn ở tương lai/đã tới; luôn cần xem ngoại lệ, chuyển tiếp và lưu ý phiên bản.
5. Khi đang đọc nghị định/thông tư, màn hình cũng cho mở luật hoặc nghị định được hướng dẫn. Một điều hướng dẫn có thể viện dẫn nhiều điều khác; các nút giữ riêng từng liên kết.

Các bản hợp nhất chỉ nhận gợi ý quan hệ với luật gốc từ `family_id` đã đối chiếu trong catalog, có cảnh báo chưa đối chiếu riêng phiên bản. Không chuyển các mapping điều của luật gốc sang bản hợp nhất chỉ vì cùng số điều. Nhóm Pháp điển khớp số hiệu chỉ hiện quan hệ theo số hiệu, ghi rõ chưa xác nhận phiên bản, không tự nhận mapping của bản Công báo.

## Phạm vi release đầu

Có **8 quan hệ** giữa **7 văn bản hướng dẫn** và các văn bản được dẫn, gồm 6 quan hệ từ registry đã ghim và 2 quan hệ đối chiếu bổ sung từ phạm vi điều chỉnh. Có **22 liên kết viện dẫn điều**, trên các nguồn thuế thu nhập doanh nghiệp, bảo hiểm thất nghiệp và bảo vệ dữ liệu cá nhân. Các quan hệ về đăng ký lao động, dịch vụ việc làm và luật gốc Dữ liệu vẫn có thể tra ở cấp văn bản.

Một liên kết viện dẫn chỉ chứng minh điều nguồn có nêu điều được dẫn trong phạm vi trích đoạn. Không có nghĩa hai điều tương đương hoặc điều nguồn hướng dẫn toàn bộ điều được dẫn. Chưa có liên kết không chứng minh không tồn tại hướng dẫn. Danh mục chưa bao phủ đầy đủ mọi nguồn trong dataset; không dùng mô hình hoặc tên gần giống để tự tạo quan hệ.

## Dữ liệu và kiểm tra

- `official/guidance_links_20261030.json` và manifest: danh tính số hiệu/ngày/URL, chứng cứ Điều 1, mốc chung kèm chứng cứ, mapping ID/hash hai nguồn và viện dẫn nguyên văn. Git giữ nguyên byte catalog trên Windows.
- `scripts/build_guidance_catalog.py`: dựng offline từ các nguồn đã ghim. Seed liệt kê các quan hệ/viện dẫn đã đọc trong nguồn; không trích tự do toàn bộ câu có “Điều” để coi thành quan hệ hướng dẫn. Hàm `build(output=...)` cho dựng bản nhận mới; không ghi đè release đã phát hành.
- `vietlegal/guidance.py`: từ chối catalog lệch hash/danh tính, mapping ngoài nguồn, số điều không nằm trong viện dẫn, phạm vi tự nhận tương đương và ngày không khớp chứng cứ. Chứng cứ ngày ở bản nhập cũ chỉ được dùng khi đoạn đó còn trong bản sửa cùng danh tính; liên kết đọc mở bản sửa, hash kiểm toán giữ nguyên.
- `GET /api/v1/legal/documents/{document_id}/guidance?record_id=...`: danh sách quan hệ, mức ghép phiên bản, các liên kết đúng mục đang đọc, các bản đọc cùng và chứng cứ. `record_id` tùy chọn và phải thuộc nhóm. Nguồn/mục sai trả 404, ID quá dài trả 422.
- Cả bốn profile cấu hình có `data.guidance_links`. Reader tải catalog độc lập với embedding/LLM, không thay dữ liệu hoặc cách retrieval/sinh câu trả lời. Profile local dùng để nghiệm thu là `config.bm25.yaml`.
- `tests/test_guidance_reader.py` và `scripts/check_guidance_reader.py` kiểm nguồn, phạm vi, hai chiều, phiên bản, bản sửa, lỗi API và nguyên văn qua proxy production.

Báo cáo nghiệm thu nằm tại `reports/guidance_reader_20261030`. Tính năng dùng snapshot, không đồng bộ thời gian thực, không tự kết luận quy định áp dụng hoặc tạo bản MIX.

## Nghiệm thu

- **302 test Python đạt**, gồm 23 ca mới về số điều/khoản, liên kết hai chiều, sai phiên bản, bản hợp nhất/Pháp điển, chứng cứ cũ đã sửa, catalog lệch nguồn, nguồn trống và API không khởi tạo model.
- Build Next.js production đạt. **121 kiểm tra mới** qua proxy kiểm 8 quan hệ, 22 liên kết và 47 phần nguồn; **5.758 kiểm tra hồi quy** reader/so sánh/chỉ dẫn thay đổi vẫn đạt.
- Browser desktop/mobile 390px: mở đúng cặp nguồn, khớp hash hai phần hiển thị, lọc, chọn mục ngoài mapping, xóa nguồn đọc cùng cũ, ngày trước/sau mốc, quan hệ ngược và cảnh báo bản hợp nhất. Không tràn ngang hoặc lỗi console.
- [API nghiệm thu](../reports/guidance_reader_20261030/deployed_verification.json), [build/QA/provenance](../reports/guidance_reader_20261030/verification.json). Ảnh trong `data/runtime`, không đưa vào Git.
