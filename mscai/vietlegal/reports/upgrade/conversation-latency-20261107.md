# Chẩn đoán hội thoại cloud ngày 07/11/2026

## Phạm vi và phương pháp

Đọc kết quả đã lưu của câu “Quyền mua cổ phiếu” bằng tài khoản test được người dùng cho phép.
Không gửi lượt hỏi mới, không gọi Qwen/BGE hay dùng GPU khi chẩn đoán. Bản sao chi tiết
được lưu riêng trong data/runtime/cloud-private (bị Git bỏ qua); không ghi mật khẩu/cookie vào báo cáo.

## Số đo của lượt hỏi đã lưu

| Công đoạn | Thời gian |
|---|---:|
| Hiểu câu hỏi và trích memory | 14,782 giây |
| Tìm nguồn, tìm hồ sơ và chọn ngữ cảnh | 84,793 giây |
| Sinh nháp | 27,752 giây |
| Kiểm chứng lần đầu | 8,347 giây |
| Sinh sửa và kiểm chứng lại | 26,459 giây |
| Tổng backend | 162,236 giây |

Trong trace pipeline: BM25 653,18 ms; BGE 7.283,31 ms; RRF 0,23 ms;
MiniLM 535,11 ms. Tổng các bước này khoảng 8,47 giây, nhỏ hơn 84,79 giây
của toàn công đoạn tìm nguồn khoảng 76,32 giây. Trace cũ chưa tách thời gian
RPC/đợi hàng, tải pipeline, nhúng hồ sơ lần hai, truy cập DB và chọn ngữ cảnh.
Không được quy toàn bộ chênh lệch này cho BGE, Qdrant hay mạng khi chưa có số đo.
Các số trên là thời gian chờ thực tế (wall time), không phải số giây GPU bị trừ.

Luồng code cũ dùng hai lần Qwen cho planning/memory, một lần viết và một lần judge;
lượt này có thêm một vòng sửa/judge: tổng sáu lần generate, không tính các lời gọi BGE CPU.
Mỗi lần generate qua RPC/hàng đợi và cơ chế cấp GPU. Chưa đo riêng thời gian inference GPU.

## Vì sao bị chặn

Kết quả needs_evidence, repair_attempted=true. Review cuối:
- Ba nhận định supported, một needs_context.
- partial_safe=false: không được tự bỏ nhận định còn thiếu để công bố phần còn lại.
- answer_complete=true nhưng critical_missing=[]: tín hiệu tự đánh giá thiếu nhất quán;
  điều kiện công bố trong code vẫn yêu cầu mọi claim được hỗ trợ.
- Các nguồn gồm mua cổ phần, quyền thành lập/góp vốn/mua cổ phần, mua lại cổ phần
  theo quyết định công ty, mua lại theo yêu cầu cổ đông và mua trái phiếu.

Nguồn E2 có phần về quyền mua cổ phần và các ngoại lệ. Vì vậy thông báo bị chặn
không chứng minh kho không có căn cứ hoặc câu hỏi không thể trả lời.
Các nguồn đang lẫn nhiều chủ thể/hoạt động; câu ngắn cũng chưa phân biệt người
mua cổ phần, quyền ưu tiên mua hay việc công ty mua lại cổ phần.
Bản nháp của nhận định bị từ chối không được lưu trong kết quả cũ nên chưa thể
thẩm định toàn bộ quyết định của judge. Các nhãn supported cũng không phải chứng nhận pháp lý.

## Thay đổi đã thực hiện (chưa nghiệm thu cloud)

1. Nhúng truy vấn cho hồ sơ theo cách trì hoãn: chỉ gọi BGE nếu có upload được phép,
   trạng thái ready và tương thích index. Giữ kiểm tra quyền/trạng thái sau tìm kiếm.
2. Câu đầu được router xác định là tổng quát, không có memory hay file đính kèm,
   bỏ lời gọi Qwen trích memory riêng. Lịch sử gốc vẫn lưu; câu có tình tiết, câu hỏi tiếp,
   memory sẵn có và hồ sơ vẫn chạy trích tình tiết với nguồn gốc tin nhắn.
   Luồng này giảm 4 xuống 3 lần generate khi không sửa, 6 xuống 5 lần nếu phải sửa.
3. Giữ fail-closed, không tự bật partial_safe hoặc công bố nhận định bị chặn.
   Nếu critical_missing rỗng, trả thêm lý do từ các nhận định chưa được chấp nhận.
4. Lưu metadata từng model call: vai trò, provider, ngân sách output, trạng thái và wall time;
   không ghi prompt/output/khóa vào metric.
5. Tách số đo source request, upload search/embedding, chọn ngữ cảnh.
   Worker HF bổ sung tải pipeline nguội và pipeline answer để lần nghiệm thu sau
   phân biệt tải lần đầu với truy xuất và độ trễ RPC.

## Memory và Redis

Supabase PostgreSQL là nguồn dữ liệu chính:
- vl_messages: lịch sử đầy đủ và result/review/evidence/timing của assistant.
- vl_conversations.memory (JSONB): tình tiết, entities, chủ đề, truy vấn và trạng thái điều phối;
  revision tăng khi hoàn tất lượt hỏi. Câu hỏi đã lưu trước inference, memory cập nhật cùng câu trả lời.
- Planner nhận memory và cửa sổ gần nhất, tối đa 12 tin trong khâu trích;
  điều phối trước đó nhận 11 tin trước cùng tin mới, cắt thêm khi vượt ngân sách token.
- Tình tiết cần trích nguyên văn từ tin người dùng và có source_message_ids;
  tin assistant không được xem là sự thật hồ sơ. Cơ chế này vẫn cần đánh giá ngữ nghĩa model.
- Memory theo user và conversation, không phải memory chung mọi cuộc trò chuyện của tài khoản.

Không cần Redis để giữ bền lịch sử/memory ở quy mô demo. Redis có thể làm cache
hoặc điều phối khi tăng tải; không tự giải quyết tìm sai trọng tâm, nhiều model call,
khởi động pipeline hay quota GPU. Cache nếu bổ sung phải phân quyền và xét release/index/model,
không dùng câu hỏi đơn thuần làm khóa cho kết quả có memory/hồ sơ riêng.

## Kiểm chứng và triển khai

Bốn nhóm kiểm thử offline: test_conversation_efficiency.py, test_upgrade.py,
test_cloud_free.py, test_space_failure_diagnostics.py: **63 passed, 6 skipped**.
Sáu ca tích hợp cần PostgreSQL riêng/artifact chưa có; không gọi dịch vụ model thật.
Bộ chạy pytest thuần Python có sẵn được dùng với môi trường thư viện dự án,
tắt tự nạp plugin bên ngoài. Không cài/tải model mới.

Code được kiểm tra offline, chưa chứng minh mức giảm giây hoặc cải thiện chất lượng LLM.
Deploy Render vietlegal-api để áp dụng tối ưu và số đo backend; cập nhật Space worker
để có số đo pipeline nguội. Không cần deploy lại UI cho các thay đổi này.
Chỉ cần một lượt cloud có kiểm soát sau deploy, rồi đọc lại result thay vì hỏi lại nhiều lần.
Kết quả cũ có request_id bền vững nên retry cùng lượt sẽ trả lại bản đã lưu, không chạy lại code mới.
