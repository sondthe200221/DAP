# MIX thử nghiệm theo thời điểm — 30/10/2026

Tab **MIX thử nghiệm** trong reader dựng một bản đọc từ các phần nguồn đã ghim hash. Đây là bản thử nghiệm theo tập nguồn và nhánh do người dùng chọn, **không phải văn bản hợp nhất chính thức, không chứng nhận pháp luật áp dụng cho hồ sơ**. Các endpoint chat/retrieval không sử dụng bản MIX thay cho nguồn gốc.

## Phạm vi hiện có

Hỗ trợ **Điều 4, 12, 17, 37 của Nghị định 168/2025/NĐ-CP**, đối chiếu sửa đổi tại Nghị định 296/2026/NĐ-CP. Có 5 thao tác:

- Điều 4: thay khoản 1; bổ sung khoản 7 và 8.
- Điều 12: thay khoản 5.
- Điều 17: thay toàn bộ nội dung điều.
- Điều 37: ghi nhận việc bãi bỏ trong bản thử nghiệm; không dựng thêm câu chữ vào thân nguồn.

Danh mục đối chiếu bao gồm 22 điều của văn bản sửa đổi, các chỉ thị sửa đổi liên quan và hai điều chuyển tiếp. Đây là tập nguồn đóng cho phép kiểm tra vị trí ghép, chưa là kiểm chứng toàn bộ lịch sử pháp lý hoặc mọi quy định liên quan. Các điều khác, nguồn khác và thay đổi được ghi chú nhưng chưa có mapping không tự được hợp nhất.

Mốc nền: **01/07/2025**. Mốc sửa đổi: **23/07/2026**. Mốc sổ nguồn được dùng: **28/10/2026**; catalog MIX được dựng ngày 30/10. Ngày sau mốc sổ nguồn bị chặn, không coi ngày dựng catalog là bằng chứng cập nhật pháp luật.

## Sử dụng

1. Mở một văn bản, chọn **MIX thử nghiệm**. Danh sách phạm vi thử nghiệm có liên kết tới bốn điều được hỗ trợ.
2. Chọn ngày đối chiếu. Có thể thử 22/07/2026 và 23/07/2026 để xem ranh giới mốc sửa đổi. Ngày trước mốc nền hoặc sau mốc sổ nguồn không dựng nội dung.
3. Với ngày từ mốc sửa đổi, chọn rõ nhóm hồ sơ theo Điều 20 của Nghị định 296:
   - Hồ sơ tiếp nhận từ mốc sửa đổi: ghép các thao tác thuộc phạm vi thử nghiệm.
   - Hồ sơ doanh nghiệp nhận trước mốc, còn chờ và không phải giải thể/tạm ngừng: giữ bản nền theo nhánh khoản 2 Điều 20.
   - Hồ sơ giải thể/tạm ngừng của doanh nghiệp nhận trước mốc và còn chờ: ghép theo nhánh khoản 1 Điều 20.
4. Đọc chuyển tiếp, điều kiện riêng và nguồn dẫn. Nhóm hồ sơ là thông tin tự khai, chưa được hệ thống xác minh. Đặc biệt, việc đọc chữ đã ghép không tự xác nhận tình trạng kết nối, xác thực điện tử hoặc thông báo vận hành.
5. Màu phân biệt phần giữ từ bản nền, phần thay và phần bổ sung. Dấu vết cho xem trước/sau và điều nguồn. Có thể mở riêng nguyên văn chưa ghép, sao chép kèm nguồn hoặc tải JSON chứa đầy đủ chứng cứ, nhánh, ngày, giới hạn và hash.

Nếu chưa chọn nhóm hồ sơ, mục ngoài phạm vi, ngày/nhánh mâu thuẫn, ngày ngoài khoảng rà soát hoặc có quan hệ thay đổi chưa được mapping, API trả trạng thái có giải thích và `content: null`. UI không giữ văn bản cũ để xuất trong những trường hợp này. Một điều bị bãi bỏ có nội dung kết quả rỗng và trạng thái riêng, khác với trường hợp chưa đủ dữ kiện.

## Bảo toàn nguồn và kiểm chứng

- `official/controlled_mix_20261030.json` và manifest ghim ID/hash bản nền, nguồn sửa đổi, offset Unicode, chỉ thị và nội dung trước thao tác, trích đoạn thay thế, hash kết quả, mốc và chứng cứ chuyển tiếp. Git giữ nguyên byte catalog.
- `scripts/build_mix_catalog.py` dựng catalog offline. Việc ghép chỉ lấy chuỗi từ nguồn; dấu xuống dòng dùng để nối được ghi riêng là phần trình bày. Không suy ra thao tác bằng diff hoặc LLM.
- Một trích đoạn ở Điều 2 của văn bản sửa đổi thiếu dấu đóng ngoặc trong chính DOCX. Ranh giới được đối chiếu với đoạn cuối và tiêu đề Điều 3 kế tiếp trong XML gốc, có hash tệp và dấu vết `boundary_review`. Không có fallback chung để đoán điểm kết thúc.
- Runtime từ chối lệch hash, trùng/đè thao tác, nguồn sai bản công bố, khoảng trích không đúng, lời thay thế ngoài nguồn, khoảng trắng chèn ngoài quy tắc, kết quả không khớp hash hoặc thiếu danh mục đối chiếu. Quan hệ sửa đổi/bãi bỏ mới ngoài tập mapping làm bản MIX bị chặn.
- Kết quả gồm các segment có ID/hash nguồn và offset gốc. Ghép segment lại đúng nội dung kết quả. Corpus, nguyên văn và kết quả truy hồi gốc không bị sửa.

## API

- `GET /api/v1/legal/mix/scopes`: phạm vi có chứng cứ và mốc sổ nguồn.
- `GET /api/v1/legal/documents/{document_id}/mix?record_id=...&as_of=YYYY-MM-DD&procedure=...`: dựng thử theo một nguồn thuộc đúng nhóm.
- `procedure`: `unknown`, `received_since_amendment`, `pending_before_regular`, `pending_before_dissolution_or_suspension`.
- Sai nhóm/record trả 404; ngày hoặc nhánh sai định dạng trả 422. Thiếu căn cứ nghiệp vụ trả 200 cùng trạng thái rõ ràng và không có nội dung ghép.

Cả bốn profile có `data.controlled_mix`; feature không cần GPU/LLM. Phiên local được nghiệm thu bằng `config.bm25.yaml`, giữ nguyên cấu hình BGE/Qwen.

## Nghiệm thu

- 331 test Python đạt; sau khi chốt mốc theo sổ nguồn, kiểm tra lại 29 ca MIX đạt. Có kiểm tra ranh giới ngày, chuyển tiếp, thiếu nhóm, bãi bỏ, Unicode/CRLF, giữ nguyên nguồn, giả mạo catalog, phạm vi khác và API không tải model.
- Build Next.js production đạt; 72 kiểm tra MIX qua proxy production và 5.879 kiểm tra hồi quy các tính năng trước đều đạt.
- Browser: hash nội dung hiển thị khớp kết quả ghép, nhánh chuyển tiếp giữ đúng hash bản nền, các trường hợp chặn không có nội dung cũ để xuất, nguyên văn được giữ, JSON tải xuống khớp hash/nguồn/giới hạn. Mobile 390px không tràn ngang, không có lỗi console.
- [Kết quả API](../reports/controlled_mix_20261030/deployed_verification.json) và [build/QA/provenance](../reports/controlled_mix_20261030/verification.json). Ảnh kiểm thử ở `data/runtime`, không đưa vào Git.
