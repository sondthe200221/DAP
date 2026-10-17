# R0 — kiểm kê dữ liệu thật

Ngày: 2026-10-16. Nguồn: hai thư mục người dùng cung cấp, giữ nguyên.

| Nguồn | Documents | Embeddings | Được chọn | Được nhận | Cách ly |
|---|---:|---:|---:|---:|---:|
| phapdien | 65.967 | 65.997 | 6.249 | 6.212 | 37 |
| anle | 1.844 | 1.844 | 111 | 111 | 0 |

Phạm vi: topic_number 12 (1.783 dòng nhận) và 34 (4.429 dòng nhận), cộng toàn bộ is_precedent hoặc category Commercial. Điều chỉnh 13/14 của runbook vì ontology thực tế là Giáo dục/Giao thông.

Phapdien nối bằng (subject_id, article_id), anle bằng doc_name. Vector khác nhau cho cùng khóa bị cách ly; danh sách nằm trong `data/processed/profile.json`. Không coi khác biệt số dòng giữa hai bảng là lý do để ghép theo vị trí.

Mỗi ID là SHA256 rút gọn 32 ký tự trên source + source key + content NFC. Giữ bản ghi cùng văn bản nhưng khác nguồn pháp lý. Vector được kiểm tra 4096 chiều, hữu hạn, không toàn zero, đúng model_id; parquet giữ float64.

9 dòng is_precedent có các nhãn: 44/2021/AL, 53/2022/AL, 67/2023/AL (2 dòng), 74/2025/AL, 82/2025/AL, 84/2026/AL, 86/2026/AL, 87/2026/AL. Đây là **nhãn dataset chưa thẩm định**, không tuyên bố có 9 án lệ chính thức khác nhau.

Schema và null counts của toàn bộ shard: `data/processed/profile.json`. Cổng Tuần 1 chưa đạt trọn vẹn: PostgreSQL chưa nạp thực tế và 30 câu pilot còn là bản nháp.
