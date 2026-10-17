# Kiểm tra metadata embedding

- Dataset README và parquet cùng ghi `nvidia/Nemotron-3-Embed-8B-BF16`, 4096-D.
- Dataset mô tả passage prefix, mean pooling + L2; án lệ có sentence-window pooling trên toàn văn.
- Chưa tìm thấy commit revision/checkpoint chính xác trong các metadata đã đọc.
- Model card NVIDIA nêu query prefix `query: `, nhưng chưa xác minh tương thích pipeline dataset bằng thực nghiệm.
- Chưa tải/nạp model query local, chưa đo CPU latency hoặc positive/negative cosine.
- Corpus manifest giữ revision/query_prefix null, compatibility_verified false. Chỉ mục Qdrant không đồng nghĩa dense query đã sẵn sàng.

Không đổi sang NV-Embed-v2 hoặc model khác cùng số chiều. Nếu không xác minh được checkpoint nguồn, cần quyết định tái embedding corpus với provenance mới, chạy riêng ngoài runtime.
