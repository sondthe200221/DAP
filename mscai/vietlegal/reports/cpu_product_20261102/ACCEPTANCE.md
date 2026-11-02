# Nghiệm thu phần sản phẩm không cần GPU — 02/11/2026

Đã bổ sung tìm nội dung/mã điều và bộ lọc trong màn hình tra cứu, đi đúng đoạn nguồn, launcher CPU, bundle backup/restore/diff và kiểm tra cài lại. Không đổi cấu hình BGE/Qwen hoặc dữ liệu gốc.

- 363 test Python đạt; build production và build giao diện từ node_modules cài mới đạt.
- 511 kiểm tra tìm văn bản + 396 hồi quy reader/hướng dẫn/MIX qua proxy đạt.
- Chỉ mục 70.417 bản ghi đủ điều kiện; cache 90.238.976 byte. Chuẩn bị lần đầu gồm đọc snapshot/dựng chỉ mục: 62,29 giây trong lần đo.
- ZIP 47.775.225 byte/35 tệp; khôi phục trên Python mới nạp đủ 70.428 bản ghi chính và 1.746 trích đoạn bổ sung. Không cần package/model thần kinh.
- Kiểm thử desktop/mobile 390px: không tràn ngang; đúng nguồn/anchor, giữ trạng thái hai cách tìm, khóa nền và trả focus khi đóng nguồn.

## Chất lượng BM25 được đo riêng

| Bộ chẩn đoán | Trước sửa | Sau sửa |
|---|---:|---:|
| Chính | 36/52 | 36/52 |
| Bổ sung | 11/12 | 11/12 |
| Bộ kiểm tra thêm | 12/16 | 13/16 |

Sửa nhận diện nợ/tài sản công ty và sử dụng đất; định tuyến bộ kiểm tra thêm 20/22 → 22/22. Giữ nguyên các câu hỏi và tham chiếu; chưa là bộ chuẩn pháp lý độc lập. Chất lượng BM25 chưa hoàn tất và không được coi tương đương hybrid/BGE.

## Giới hạn

Dữ liệu vẫn là snapshot, mốc rà soát theo nguồn đã có. Không tự chứng nhận luật áp dụng, không mở rộng MIX ngoài 4 điều/5 thao tác bằng suy đoán, chưa thêm crawler realtime hoặc triển khai Internet nhiều người dùng. Gói dữ liệu không chứa mã ứng dụng hay cache PDF/DOCX gốc.

Xem [hướng dẫn CPU](../../docs/CPU_PRODUCT_RELEASE.md), [kết quả đầy đủ](verification.json), [hồi quy tìm văn bản](text_search_http_final.json), [so sánh BM25](bm25_comparison.json).
