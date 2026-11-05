# Trạng thái bản nâng cấp VietLegal

Cập nhật 05/11/2026. Bản gốc `E:/SonDo/DAP/DAP` giữ nguyên commit `8dd7def`.
Bản nâng cấp `E:/SonDo/DAP/VietLegal-Upgrade`, nhánh `upgrade/conversational-rag`.
Chưa đẩy nhánh nâng cấp lên GitHub, chưa thay bản gốc trên ngrok.

## Đã thực hiện và kiểm tra

- Bản sao độc lập, môi trường, corpus, model/tokenizer đã đối chiếu.
- PostgreSQL: 70.428 bản ghi, 70.417 mục tìm kiếm; Qdrant: 184.914 vector BGE-M3 1024 chiều.
- Tái sử dụng embedding cũ; kiểm tra toàn bộ mapping, mẫu vector và 5 truy vấn NumPy/Qdrant.
- Khởi động khi cấm đọc corpus JSONL, vector NumPy và catalog cũ: đạt. Tệp cũ chỉ để import/đối chiếu.
- Hội thoại PostgreSQL theo tài khoản, khóa tuần tự lượt hỏi, chống gửi lặp, giữ lịch sử khi kết nối đứt.
- Qwen điều phối yêu cầu, hỏi rõ, đính chính, đổi chủ đề và xử lý đại từ theo loại đối tượng.
- Tình tiết được giữ dưới dạng lời người dùng trích nguyên văn; assistant cũ không là sự thật hồ sơ.
- LLM sinh/đánh giá từng nhận định, kiểm tra mã nguồn/đoạn chứng cứ, sửa tối đa một vòng khi chưa có nguồn.
- Chọn nhóm khoản/đoạn đầy đủ trong ngân sách; không cắt ngang câu pháp luật theo số ký tự.
- PDF có chữ/DOCX/TXT, worker bền vững, lease có token, kiểm tra vector trước sẵn sàng/chờ duyệt.
- Hồ sơ riêng theo tài khoản và hội thoại; quản trị viên không đọc được hồ sơ riêng của người khác.
- Duyệt văn bản chung với nội dung trích xuất, số hiệu, ngày, URL nguồn và ghi chú.
- Chống nhập trùng đồng thời bằng khóa/ràng buộc PostgreSQL, hash NFC toàn văn/chunk và fingerprint.
- TXT/DOCX cùng nội dung đã tái sử dụng vector trong đúng phạm vi; không suy tương đương pháp lý từ vector.
- Xóa chặn truy xuất ngay; worker dọn object/vector và thử lại khi dịch vụ gián đoạn.
- Reconciliation: không có lệch đang phục vụ, vector không có manifest hay dọn dẹp còn treo trong lần kiểm tra.
- RLS cho bảng vl_, cookie phiên, kiểm tra origin và giới hạn thử đăng nhập.
- **445 kiểm thử tự động đạt**, 1 cảnh báo phụ thuộc.
- Đọc/tìm/đối chiếu/hướng dẫn/MIX: 6 nhóm, tổng 6.462 kiểm tra đạt.
- Sao lưu/khôi phục thử PostgreSQL và Qdrant vào đích mới: đạt, đã dọn riêng đích thử.
- Có Dockerfile, Render blueprint, model service Hugging Face và hướng dẫn secrets/R2/Supabase.
- Kiểm tra trực quan: tìm cụm từ, mở đúng Điều 115 và điều hướng về trang hội thoại đạt; HTTP bản build đã xác nhận.
- Cloud thực tế: Supabase đã nhận đủ 70.428 bản ghi và 18 catalog, Qdrant đã nhận đủ
  184.914 vector. Space ZeroGPU đã chạy Qwen thật; hội thoại hai lượt, nguồn Hybrid,
  lịch sử và tải/nhúng/phân quyền/xóa hồ sơ đã qua kiểm tra. Backend kiểm thử chạy ASGI
  trên máy, mọi dịch vụ dữ liệu/model đều ở cloud; chưa nghiệm thu host Render.

## Kết quả cần hiểu đúng

`mscai/vietlegal/reports/upgrade/retrieval-110.json`: 110 câu chẩn đoán, 80 có nguồn
tham chiếu; Recall@5 75%, MRR@5 0,597. Trung vị truy xuất 1,195 giây, p95 2,914 giây
trong lần chạy phát triển có kiểm thử đồng thời. Thứ tự nguồn cả 110 câu giống baseline
trước chuyển Qdrant (`retrieval-baseline-comparison.json`). Đây không phải điểm đúng
của câu trả lời Qwen; nhãn chưa được chuyên gia độc lập thẩm định.

`runtime-final.json`: lời chào, hỏi rõ, trả lời có nguồn, hỏi tiếp, lịch sử và tải/xóa tệp
đạt. Câu quyền cổ đông khoảng 57,7 giây, hỏi tiếp khoảng 34,7 giây trong lần ghi.
Trace xác nhận BM25 → BGE → RRF → MiniLM. Không phải cam kết tải nhiều người hoặc mọi câu hỏi.
`planning.json`: 6 ca LLM thật về không dấu, hai công ty dễ nhầm, đính chính tỷ lệ,
đại từ chỉ quyền, đổi chủ đề và ngoài phạm vi đạt. Đã sửa lỗi model bỏ trống truy vấn:
dùng nguyên câu hiện tại cùng chủ đề đã lưu; tham chiếu mơ hồ vẫn hỏi lại.

## Áp dụng tài liệu Duplicate Data pháp luật

Tài liệu do người dùng cung cấp là tham khảo kỹ thuật. Không nhập fixture pháp luật
minh họa làm nguồn đã xác minh. Đã áp dụng hash/fingerprint, chống trùng, kiểm tra
candidate trước công bố, token lease chống worker cũ ghi trạng thái, reconciliation và restore.
Hàng đợi là PostgreSQL polling/FOR UPDATE SKIP LOCKED, không có RabbitMQ/outbox broker.
Không gọi ordinal chunk là semantic ID điều/khoản đã thẩm định.

Chưa có vòng đời hoàn chỉnh nhiều **legal version của cùng văn bản**, CAS con trỏ
công bố, retire từng khoản theo chứng cứ, tra cứu lịch sử và rollback từng legal version.
Không suy rằng văn bản sửa đổi làm toàn bộ văn bản gốc hết hiệu lực. Bộ đọc/MIX giữ
phạm vi catalog đã duyệt; tệp mới dùng trong chat/kho tải lên, không tự tạo quan hệ MIX.

## Dung lượng và cloud

Người dùng đang dùng Supabase Free và Qdrant Cloud Free. Tệp gốc đi qua bucket
private S3 (Supabase Storage hoặc R2), không đưa tệp gốc vào PostgreSQL.
Bảng tìm kiếm v2 giữ đủ 70.417 lexeme/position signatures; giảm từ 288,1 MB còn khoảng
197,5 MB. Database mới chỉ chứa bảng cần dùng ước lượng khoảng **486,6 MB**, chưa cộng
nền Supabase và tăng trưởng. Chưa khẳng định vừa Free trước khi nhập/đo project thật.
Ứng viên nén v3 không nhỏ hơn v2 trong phép đo, không chọn làm runtime.
Bảng cũ/ứng viên giữ nguyên để đối chiếu nên database phát triển lớn hơn số triển khai.
Không đưa full dump phát triển chứa mật khẩu, hội thoại thử và bảng dư lên cloud;
dùng migration nguồn như hướng dẫn.

Thao tác bỏ cột/VACUUM FULL trên bảng phục vụ bị kiểm duyệt tự động chặn; không thực hiện.
Đã chuyển sang tạo bảng riêng và đối chiếu, giữ nguyên bảng cũ.

## Giới hạn và việc còn lại

- PDF scan/OCR chưa có; tệp không đọc đủ chữ bị chặn, cần OCR/kiểm tra trước.
- Điều phối dùng tối đa 12 tin nhắn gần; memory tối đa 6 tình tiết và 8 đối tượng.
  Toàn bộ lịch sử lưu PostgreSQL; chưa truy xuất ngữ nghĩa mọi tin nhắn cũ hay chỉnh memory qua UI.
- Cùng Qwen7B điều phối/sinh/đánh giá trong profile thử; chưa là đánh giá độc lập.
- Cần nhãn chuyên gia, kiểm tra ngoại lệ/thời điểm và thử tải trước vận hành.
- API dựng BM25/thư viện trong RAM, đã quan sát khoảng 4,5 GB sau kiểm tra mọi chức năng;
  không mặc định phù hợp plan ít RAM. Worker đã bỏ việc tải toàn corpus không cần thiết.
- Secrets Supabase/Qdrant/private Storage/HF đã cấu hình kín. Còn triển khai API/UI
  trên Render, đặt origin theo URL thật và nghiệm thu HTTPS. Chưa tạo tài nguyên tính phí,
  chưa push và chưa công bố bản nâng cấp qua ngrok.

## Dịch vụ đang dùng

Bản gốc: 5173/8023, ngrok bảo vệ bằng mật khẩu như trước.
Bản nâng cấp: UI 5273, API 8123, PostgreSQL 25433, Qdrant 6335/6336.
Hai bản dùng chung Ollama 11434 để tránh nạp Qwen hai lần lên GPU; dữ liệu phục vụ riêng.

## Profile demo cloud Free đã chuẩn bị ngày 05/11/2026

- Backend Render không tải corpus/BM25/PyTorch/ONNX; gọi worker HF bằng Gradio RPC có HMAC,
  giới hạn kích thước, thời gian và chống phát lại. Không tự retry GPU hoặc chuyển dịch vụ tính phí.
- Worker dùng Qwen2.5-7B-Instruct Transformers BF16, ghim model/tokenizer; BGE giữ GGUF/digest
  của chỉ mục cũ, BM25 và MiniLM giữ thuật toán. Đầu ra Qwen HF vẫn cần chấm lại vì khác định dạng Ollama.
- 6.462 kiểm tra nguồn qua backend nhẹ và cầu nối ký trên corpus PG/Qdrant thật đạt.
  Đây là kiểm tra ASGI/loopback, chưa phải HF cloud/GPU (`reports/upgrade/cloud-bridge`).
- Gradio 6.31.0 đã chạy queue HTTP thật trên loopback, kiểm tra chữ ký/replay/JSON đạt;
  phần model là test double, không gọi cloud (`gradio-transport.json`).
- Môi trường backend riêng không có torch/onnxruntime/fastembed: nhập thư viện và chạy tokenizer
  đo đỉnh khoảng 166,7 MB trên Windows. Không phải chứng nhận RAM Docker Linux hay tải nhiều người.
- Cache tìm văn bản được xây lại từ PG trên HF; không nhập tsvector lặp lên Supabase Free.
  Ước lượng database mới khoảng 288,7 MB trước phần nền Supabase/tăng trưởng; database local cũ giữ nguyên.
- Bộ lọc Qdrant dùng tập include/exclude nhỏ hơn; 5 truy vấn đối chiếu NumPy/Qdrant vẫn trùng nguồn.
  Đã bổ sung payload index cho các trường fingerprint/revision để tương thích Qdrant Cloud strict mode.
- Có công cụ nhập URI/password bằng hộp có nút Dán, tự thay placeholder và thêm SSL;
  tệp bí mật chỉ ở data/runtime/cloud-private. Chưa thay cấu hình local.
- Hướng dẫn hiện hành: HUONG_DAN_DEMO_CLOUD.md. Chưa push GitHub, chưa thay ngrok bản cũ.

## Kết quả cloud thực tế trước bước Render

- `cloud-data-parity.json`: toàn bộ nội dung 70.428 bản ghi, 18 catalog và manifest
  trùng nguồn đã nhập; database Supabase đo được 291.722.931 byte tại lần đối chiếu.
- `cloud-qdrant-parity.json`: 5 truy vấn Qdrant Cloud trùng thứ tự NumPy, gồm có dấu,
  không dấu và bộ lọc. Không tính đây là điểm chất lượng pháp lý của câu trả lời.
- `cloud-hf-model.json`: Qwen2.5-7B-Instruct đúng revision chạy GPU thật, trả JSON hợp lệ.
  Không cấu hình Gemini hay dịch vụ sinh câu trả lời dự phòng tính phí.
- `cloud-conversation.json`: hai lượt trả lời có nguồn, trace BM25 → BGE → RRF → MiniLM,
  lịch sử bền vững và xử lý hồ sơ riêng đạt. Lượt đầu 211,5 giây, hỏi tiếp không dấu 44,25 giây;
  đây là số đo hai lượt, chưa phải benchmark tốc độ hay thử tải.
- Đã loại đường hiển thị ghi chú bản nháp chưa qua kiểm tra. `cloud-answer-rendering.json`
  phát lại đầu ra Qwen cloud thật qua bộ hiển thị mới: đạt; không gọi lại GPU cho phép kiểm tra này.
  Ba ca hồi quy kiểm tra cả trả lời đầy đủ, trả lời một phần và chưa đủ căn cứ.
- Bucket Supabase Storage là private; thử ghi/đọc/xóa tệp giả lập và cách ly tài khoản đạt.
- Bước tiếp theo duy nhất: đưa nhánh nâng cấp lên GitHub để Render đọc mã, tạo hai service
  Free, đặt URL/origin rồi nghiệm thu trên chính host Render. Bản gốc giữ nguyên.
