# Chỉ dẫn thay đổi ngay trong nội dung — 30/10/2026

Reader tại `/vietlegal/documents` có nhãn sửa đổi, bổ sung, bãi bỏ và thay cụm từ cạnh đúng đoạn mang chú thích trong bản Công báo. Đây là các **chỉ dẫn theo chú thích bản công bố**, không phải kết luận hiệu lực hiện hành hoặc bản hợp nhất do hệ thống tự tạo.

## Sử dụng

- Mở một nguồn trong thư viện. Mục lục hiển thị số chỉ dẫn; bật **Chỉ mục có chỉ dẫn** để tìm nhanh các điều có nhãn.
- Trong nội dung, nhãn nằm ngay sau đoạn mang tham chiếu chú thích. Bấm nhãn để đọc toàn bộ chú thích, số hiệu và điều khoản được dẫn, bản gốc, permalink và hash chứng cứ.
- Chọn **Ngày đối chiếu mốc chú thích** để xem mốc đã tới hay còn ở tương lai. Tới mốc không tự chứng minh đủ điều kiện áp dụng; phần chuyển tiếp, đối tượng và sửa đổi tiếp vẫn phải đối chiếu.
- Nếu thư viện có đúng một điều chính thức của văn bản tác động, có liên kết **Đọc điều khoản tác động**. Nếu thiếu hoặc không duy nhất, UI báo rõ và giữ số hiệu/điều khoản/chú thích để đối chiếu, không đoán một nguồn thay thế.
- **Chọn bản để so sánh mục này** mở công cụ so sánh hiện có, giữ mục đang đọc làm bên A; người dùng chọn rõ nguồn bên B.
- Có thể ẩn nhãn để đọc nguyên văn. Nội dung, hash, số lượng bản ghi và kết quả retrieval không bị viết lại bởi chỉ dẫn.

Các màu chỉ nhận diện loại chỉ dẫn và đoạn mang chú thích. Không gạch bỏ hoặc chèn chữ vào nguồn; đặc biệt, ghi chú bãi bỏ một cụm từ không làm toàn bộ điều bị gắn nghĩa đã hết hiệu lực. Nội dung bản công bố vẫn giữ nguyên cả khi chứa mốc tương lai.

## Dữ liệu đã đối chiếu

Release đầu: **1.358 vị trí**, **602 điều**, **17 bản công bố**. Gồm 441 chỉ dẫn sửa đổi, 156 bổ sung, 152 bãi bỏ và 609 thay cụm từ. Có 27 liên kết đọc điều khoản tác động được xác định duy nhất trong thư viện.

Đã quét 1.545 chú thích có liên kết điều cha. Có 185 ghi chú không thuộc mẫu đơn nghĩa được hỗ trợ; hai vị trí không khớp duy nhất với đoạn nguồn. Chúng không được nâng thành nhãn. Một ghi chú có thể có nhiều vị trí tham chiếu; số vị trí không bằng số sự kiện pháp lý độc lập. Các bản khác, nguồn PDF và phần Pháp điển chưa có mapping đủ chứng cứ không tự nhận nhãn từ văn bản trùng tên/số điều.

Mỗi mapping có ID điều/bản công bố/ngày, SHA256 nội dung, offset Unicode, đoạn nguyên văn, số đoạn trong DOCX, hash tệp gốc và ID/hash chú thích. Trình dựng đối chiếu `word/document.xml` và `word/footnotes.xml` của đúng tệp đã ghim hash. Chỉ nhận mẫu một tác động, một mốc và một văn bản được dẫn; không dùng diff, LLM hay fuzzy matching để suy ra quan hệ pháp lý.

Runtime xác minh catalog/manifest, danh tính và hash nguồn, liên kết điều cha, vị trí tham chiếu, phạm vi offset, câu chữ và dữ kiện trích từ chú thích. Nguồn đã thay do lỗi extraction không được gắn. Sai ràng buộc làm catalog bị từ chối; không hiển thị mapping đã lệch nguồn.

## Tệp và cách tái dựng

- `official/provision_annotations_20261030.json` và manifest: catalog có phiên bản; được đưa vào Git, không cần mang DOCX gốc theo khi chạy reader.
- `scripts/build_provision_annotations.py`: dựng offline từ các original đã ghim trong `data/official`, các điều và supplements. Khi phát hành tiếp, dùng đường dẫn output mới; không ghi đè release đã phát hành. Hàm `build(output=...)` hỗ trợ nơi nhận mới.
- `vietlegal/provision_annotations.py`: parser bảo thủ và kiểm tra catalog. Cấu hình của cả bốn profile có `data.provision_annotations`.
- API `GET /api/v1/legal/documents/{document_id}/sections/{record_id}` thêm `provision_annotations` và `annotation_note`. Doc/TOC thêm số lượng chỉ dẫn. Reader tải chúng độc lập với embedding/LLM.
- `scripts/check_provision_annotations.py`: kiểm tra từng vị trí qua proxy production và giữ báo cáo trong `reports/inline_instructions_20261030`.

## Phạm vi chưa hoàn tất

Chưa xác nhận đầy đủ lịch sử sửa đổi hoặc tính áp dụng của 70 nghìn bản ghi. Chú thích gốc là chứng cứ xuất bản, chưa phải thẩm định pháp lý độc lập. Chưa dựng lại chữ đã bãi bỏ, tự chọn phiên bản áp dụng theo ngày hoặc tạo MIX. Bước mở rộng dữ liệu là rà soát các ghi chú nhiều tác động và nguồn tác động còn thiếu, mỗi mapping mới vẫn cần chứng cứ gắn tới đúng đoạn.

## Nghiệm thu

- Toàn bộ suite Python: **279 test đạt**; 29 test mới kiểm parser, dữ liệu lệch nguồn, đổi phiên bản, Unicode/CRLF, liên kết điều khoản và API không tải model. Release được dựng lại từ DOCX, khớp toàn bộ mapping, rồi kiểm tra lại 29 test với bản catalog cuối.
- Build Next.js production đạt. **5.390 kiểm tra chỉ dẫn** qua proxy production, cùng **203 kiểm tra reader** và **165 kiểm tra so sánh** đạt.
- Browser desktop/mobile 390px: bốn loại nhãn, nguyên văn giữ đúng hash, ẩn/hiện, lọc mục lục, nhập ngày trước/sau mốc, permalink mở chứng cứ, liên kết điều tác động và chuyển sang so sánh. Không tràn ngang hoặc lỗi console.
- [Báo cáo API](../reports/inline_instructions_20261030/deployed_verification.json) và [build/QA/provenance](../reports/inline_instructions_20261030/verification.json). Ảnh kiểm tra nằm trong `data/runtime`, không đưa vào Git.
