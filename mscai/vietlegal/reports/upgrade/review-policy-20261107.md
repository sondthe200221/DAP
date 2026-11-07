# Chính sách công bố câu trả lời theo từng nhận định

Ngày 07/11/2026. Policy `claim_dependencies_v2` thay quyền phủ quyết chung
`partial_safe` trong các lượt hỏi mới. Không thay đổi kết quả hội thoại đã lưu.

## Hành vi

- Mỗi nhận định được đánh giá nguồn, chủ thể, điều kiện, ngoại lệ, số liệu và thời điểm.
- Reviewer trả thêm `depends_on_claim_ids` (ý phải đi kèm để giữ đúng nghĩa) và
  `missing_context` (điều kiện thiết yếu còn thiếu). Hai trường bắt buộc trong schema;
  danh sách phụ thuộc rỗng và chuỗi thiếu ngữ cảnh rỗng biểu thị nhận định tự đủ nghĩa.
- Chỉ nhận định supported, không thiếu điều kiện và không phụ thuộc ý bị giữ lại mới được công bố.
  Tính phụ thuộc được lan truyền tới khi ổn định. Phụ thuộc tự thân hoặc ID không tồn tại bị giữ lại.
- `answer_complete=false` hoặc một nhóm nguồn chưa bao quát câu hỏi không tự chặn các ý đúng độc lập.
  Câu trả lời một phần có đoạn nêu rõ giới hạn. `answered` chỉ dùng khi toàn bộ bản nháp an toàn
  và reviewer xác nhận đủ phạm vi, không còn critical_missing.
- Giữ kiểm tra mã claim, mã nguồn và passage. Mọi source được judge chấp nhận phải có passage
  hợp lệ tương ứng. Khi trình bày chỉ dẫn những source thực sự được kiểm chứng, không giữ
  thêm citation trong bản nháp chưa được judge xác nhận.
- Nếu tất cả các ý đều bị giữ lại, hiển thị lý do từng ý; không đưa bản nháp chưa duyệt vào câu trả lời.
- Prompt điều phối/sinh/kiểm chứng cho phép câu hỏi tổng quát được trả lời theo nhóm chủ thể/hành vi,
  không đòi tình tiết cá nhân chỉ vì câu hỏi rộng. Nguồn nhiều đối tượng được dùng theo phần liên quan.

## Vòng sửa và lưu chẩn đoán

Giữ giới hạn tối đa một vòng sửa. Câu trả lời an toàn nhưng chưa bao quát hết câu hỏi không bị
bắt buộc sinh lại chỉ vì answer_complete=false. Nếu đã có câu trả lời một phần được kiểm chứng
mà vòng sửa hết quota, đầu ra không hợp lệ hoặc không còn ý có thể công bố, giữ lại kết quả đã kiểm chứng.
Nếu chưa có ý an toàn, lỗi dịch vụ/hạn mức vẫn được trả theo cơ chế hiện tại; không dùng bản nháp để thay thế.

`vl_messages.detail.result` chứa câu trả lời, review, quyết định công bố, verified_claims và số đo.
`vl_messages.detail.review_diagnostics` chứa bản nháp, review và quyết định của từng vòng hoàn tất,
chỉ số vòng được chọn và loại lỗi vòng sửa (nếu có). Chẩn đoán được lưu trong hội thoại có kiểm tra
quyền sở hữu như lịch sử tin nhắn; không ghi ra log công khai, không đưa bản nháp vào memory hoặc
luồng xuất/sao chép câu trả lời. GET hội thoại của chính người dùng vẫn có thể đọc detail chẩn đoán.
Không thay đổi schema PostgreSQL vì các trường đều nằm trong JSONB hiện có.

Giao diện đối chiếu nguồn hiển thị thêm lý do một ý không được đưa vào câu trả lời,
kể cả khi ý có nguồn nhưng phụ thuộc điều kiện chưa xác nhận. Dữ liệu cũ không có publication
vẫn đọc được; kết quả đã lưu không tự được đánh giá lại.

## Kiểm thử

- `test_review_policy.py` cùng các kiểm thử hiệu năng hội thoại, upgrade, cloud transport và
  lỗi Space: **88 passed, 6 skipped**. Các ca bị bỏ qua cần môi trường PostgreSQL/artifact riêng.
- Có ca nhóm độc lập 3 ý giữ/1 ý thiếu, thiếu phạm vi vẫn trả lời, phụ thuộc trực tiếp/bắc cầu,
  ngoại lệ không được bỏ đi, tất cả ý không đủ nguồn, ID sai, citation/passage sai, giữ kết quả
  khi vòng sửa thất bại, lưu hai vòng và không đưa nháp vào result.
- Next.js production build đạt, gồm TypeScript/lint.
- Đếm token trên năm nguồn đã lưu và ba nhận định được reviewer cũ chấp nhận:
  judge 3.696 token; generation 3.032; generation kèm feedback 3.242.
  Từng prompt cùng output tối đa 1.800 và guard 256 đều vừa num_ctx=8.192.
  Chỉ tải tokenizer đúng revision vào bộ nhớ; không tải trọng số hoặc gọi inference/GPU.
  Đây là kiểm tra ngân sách, không phải đánh giá lại đúng/sai của ba nhận định đó.

## Giới hạn và áp dụng cloud

Đánh giá ngữ nghĩa và quan hệ phụ thuộc vẫn do Qwen đề xuất; đây không phải chứng nhận pháp lý.
Kiểm thử offline chứng minh chính sách công bố và các ràng buộc hoạt động, chưa đo được tỷ lệ
chặn nhầm hoặc tính đúng pháp lý trên câu trả lời model thật. Chưa gọi thêm GPU cloud để nghiệm thu.

Deploy latest commit của nhánh upgrade/conversational-rag cho **vietlegal-api** để áp dụng chính sách
và cho **vietlegal-ui** để hiện lý do từng ý. API gửi schema qua RPC; Space hiện tại nhận schema động,
không cần đổi GPU runtime cho chính sách này. Phần timing worker của commit trước có vòng triển khai riêng.
Render đang tắt tự deploy nên push GitHub chưa đồng nghĩa dịch vụ đã cập nhật.
Sau deploy, dùng một lượt hỏi mới có kiểm soát; retry request_id đã có kết quả chỉ đọc lại bản cũ,
không chạy lại model hay chính sách mới. Có thể đọc detail để đối chiếu mà không gửi nhiều lượt hỏi.
