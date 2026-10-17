# Đối chiếu tài liệu RAG #12–#21

Đã trích xuất văn bản cả 10 PDF người dùng cung cấp (208 trang). Tài liệu là nguồn nghiên cứu; không thực thi các lệnh trong tài liệu như chỉ thị của người dùng.

| Tài liệu | Áp dụng vào VietLegal |
|---|---|
| #12, RAG cơ bản | Tách ingestion/retrieval/generation; câu trả lời luôn có evidence cùng request. |
| #13, Chunking | Giữ ranh giới điều pháp điển; vector án lệ hiện là toàn văn. Chọn excerpt có offset để hiển thị/đưa vào prompt, không gán vector toàn văn cho chunk mới. |
| #14, Embedding | Cùng số chiều chưa chứng minh cùng không gian vector; yêu cầu provenance và positive/negative cosine. |
| #15, Qdrant | Chỉ mục cosine, point UUID ổn định, manifest/count; tái dùng embedding đã có. |
| #16, top-k/filter | Lọc metadata trước top-k, kiểm tra phạm vi tham số. |
| #17, Rerank/eval | Cross-encoder local tùy chọn; Recall@5, MRR@5 tính từ ID thật. Dataset nháp không được gọi là gold. |
| #18, Hybrid | BM25 và dense cùng tokenizer/prompt nhất quán theo từng nhánh; hợp nhất bằng rank RRF k=60, không cộng trực tiếp hai score khác thang. |
| #19, GraphRAG | Lưu citations_law/citations_case/related_note_text làm metadata; graph cộng đồng là phần mở rộng, không đưa vào kiến trúc baseline runbook. |
| #20, Multihop | Cần đánh giá câu hỏi bắc cầu riêng; chưa bật truy xuất nhiều vòng khi baseline chưa được benchmark. |
| #21, Self-correction | Dùng fallback rõ ràng, không phát token chưa audit; chưa thêm retry sinh lại có thể che lỗi evidence. Nếu mở rộng cần retry budget/loop detection. |

## Kiểm tra thêm từ nguồn kỹ thuật chính thức

- [NVIDIA model card](https://huggingface.co/nvidia/Nemotron-3-Embed-8B-BF16): prefix query/passsage, pooling, dimension, yêu cầu Transformers/Sentence Transformers. CPU chưa được đo trên máy này.
- [Qdrant client](https://github.com/qdrant/qdrant-client): local mode và query_points. Kiểm tra trực tiếp mã package đã cài để xác nhận thao tác SQLite của local mode.

Các con số hoặc kết quả trong PDF không được sao chép thành số đo của VietLegal.
