# Ưu tiên 3 — dữ liệu pháp lý, đợt bổ sung và quản lý hiệu lực

Bàn giao ngày 28/10/2026; danh mục nguồn và quan hệ được đối chiếu ngày 27/10/2026. Đã bổ sung dữ liệu, lập kiểm kê 38 lĩnh vực và đưa trạng thái hiệu lực/quan hệ văn bản vào ứng dụng. **Chưa hoàn tất việc xác minh đầy đủ và hiện hành cho mọi lĩnh vực.**

## Dữ liệu đã bổ sung

Thêm **363 điều, 11 văn bản Công báo**, giữ nguyên corpus dataset và 12 văn bản nền đã nhập trước đó. Không nhập lại 39 điều Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 đã có. Nguồn mới:

| Văn bản | Nội dung | Điều |
|---|---|---:|
| 108/2025/QH15 | Quản lý thuế | 53 |
| 356/2025/NĐ-CP | Hướng dẫn bảo vệ dữ liệu cá nhân | 42 |
| 168/2025/NĐ-CP | Đăng ký doanh nghiệp, đủ hai phần Công báo | 124 |
| 296/2026/NĐ-CP | Sửa đổi đăng ký doanh nghiệp | 22 |
| 76/2025/QH15 | Sửa đổi Luật Doanh nghiệp | 3 |
| 67/2025/QH15 | Thuế thu nhập doanh nghiệp | 20 |
| 320/2025/NĐ-CP | Hướng dẫn thuế thu nhập doanh nghiệp | 26 |
| 20/2026/TT-BTC | Hướng dẫn thuế thu nhập doanh nghiệp | 10 |
| 141/2026/NĐ-CP | Sửa đổi các nghị định về thuế | 5 |
| 114/VBHN-VPQH, 20/05/2026 | Hợp nhất Luật Thuế giá trị gia tăng | 18 |
| 18/VBHN-BTC, 04/06/2026 | Hợp nhất nghị định hướng dẫn thuế giá trị gia tăng | 40 |

Danh mục có URL Công báo và tệp, SHA256 từng phần, thời điểm thu thập, ngày công bố, đơn vị và vị trí trích xuất. Import kiểm tra SHA, số điều liên tiếp, ranh giới cuối văn bản và ID duy nhất. PDF 168 có tiêu đề bị giãn ký tự: đã đối chiếu trang PDF của Điều 27/92 và sửa cách nhận diện tiêu đề, giữ nội dung trích xuất. Chưa kiểm tra pháp lý thủ công từng ký tự; PDF còn khoảng trắng do trích chữ. Phụ lục, biểu mẫu và chú thích cuối trang chưa nhập. Không gọi các bản ghi điều luật là toàn văn đầy đủ mọi thành phần của văn bản.

Tổng mới: **69.154 bản ghi**, **69.145 tìm kiếm được**, gồm 67.308 bản ghi luật, 1.844 bản án nguồn và hai trích đoạn án lệ chính thức. Chín nhãn án lệ chưa xác minh vẫn bị chặn. Không xóa nguồn lịch sử hoặc tự hợp nhất nội dung sửa đổi.

## Sổ hiệu lực và quan hệ

`official/legal_registry.json` ghi **12 công bố đã đối chiếu mốc hiệu lực/ngày hợp nhất** và **12 quan hệ có ID điều chứng minh, hash nội dung và URL gốc**: sửa đổi, hướng dẫn, thay thế, hết hiệu lực và hết hiệu lực có ngoại lệ chuyển tiếp. Loader kiểm tra manifest, danh tính văn bản và đoạn chứng minh trước khi áp dụng metadata; lỗi chứng cứ bị chặn.

- Luật Quản lý thuế cũ được đánh dấu có quy định hết hiệu lực và ngoại lệ Điều 53, không xóa mọi nguồn cũ hoặc coi mọi tình huống trước đây phải áp dụng luật mới. Điều 13/26 và Điều 51 luật cũ có mốc riêng được ghi trong bằng chứng; mốc chung không dùng thay cho phân tích từng điều.
- Nghị định 168 có liên kết tới Nghị định sửa đổi 296 và tới các văn bản bị thay thế. Sửa đổi Nghị định đầu tư chỉ được ghi là sửa đổi phần liên quan, không gắn hết hiệu lực toàn văn.
- Bản hợp nhất nhận diện bằng số hiệu **và ngày công bố**. Không dùng ngày hợp nhất làm ngày hiệu lực độc lập. Ngày 1900 giả trên một số cổng không được nhập thành ngày pháp lý.
- Không gắn nhãn “đang còn hiệu lực” chỉ vì đã xác minh ngày bắt đầu. Cả 67.308 bản ghi luật vẫn có `current_validity=not_fully_verified`. Trong đó: 402 bản ghi có mốc công bố được đối chiếu; 515 có quan hệ được đối chiếu; 66.391 chưa được đối chiếu hiệu lực ở đợt này. Đây là số bản ghi điều, không phải số văn bản khác nhau.

Giao diện nguồn hiển thị mốc hiệu lực chung, giới hạn, liên kết văn bản sửa đổi/thay thế; lịch sử mới và file tải/sao chép giữ thông tin hiệu lực. `/api/v1/legal/data-quality` và status công khai số liệu. Nguồn cũ trong lịch sử trình duyệt trước cập nhật không tự có metadata mới.

## Kiểm kê 38 lĩnh vực và trùng lặp

Xem [bảng thiếu hụt và việc cần làm](legal_data/COVERAGE_GAPS.md), [kiểm kê máy đọc](legal_data/inventory.json). Có 4.464 nhóm công bố theo số hiệu/ngày khi có/nguồn; đây không phải tổng văn bản duy nhất đã xác minh. Checklist văn bản nền được tách khỏi hướng dẫn, xử phạt, thủ tục, biểu mẫu và chuyển tiếp.

Khớp tên chỉ là tín hiệu kiểm kê; một tên không tìm thấy có thể do cách ghi nguồn, không tự kết luận pháp luật đó không tồn tại. Không tính văn bản hướng dẫn chỉ nhắc tên luật là đã có nội dung chính luật. Chưa nhóm nào được công nhận đầy đủ. Các nhóm trước hiển thị “có nguồn” đều thể hiện nguồn một phần và giới hạn rà soát.

Kiểm kê phát hiện các nhóm nội dung trùng sau chuẩn hóa khoảng trắng. Không tự xóa điều giống chữ ở văn bản khác; giữ provenance để tránh gộp nhầm số hiệu VBHN tái sử dụng. Đợt thêm mới không trùng số hiệu với corpus trước (Luật 91 đã được bỏ khỏi danh mục nhập thêm).

## Chỉ mục và kiểm tra hồi quy

Chỉ mục CPU mới `data/cpu-dense-v2-legal-updates`: **193.375 đoạn**. Đã xác minh hash/snapshot toàn bộ tiền tố cũ và giữ nguyên 192.022 vector đoạn cũ; nhúng thêm 1.353 đoạn bằng đúng model/revision/cách chia đoạn. Không thay thế chỉ mục cũ, không huấn luyện. Khi cài mới, setup có thể xây toàn bộ chỉ mục cùng cấu hình từ corpus mới.

156 kiểm thử Python đạt. Production UI build đạt. Kiểm tra thực tế qua proxy xác nhận cả 363 điều giữ nguyên hash nội dung, 11 lượt tìm có lọc số hiệu và trạng thái hiệu lực đúng; lưu trong `legal_data/deployed_verification.json`. Bộ smoke HTTP/proxy/SSE/nguồn/6 tình huống đạt sau khởi động. Câu “khai khống thuế” giữ điều tham chiếu về khai sai trong top 5, không còn bảo đảm Điều 142 đứng đầu như trước; smoke kiểm tra nội dung và top 5, kết quả xếp hạng được lưu đầy đủ. Không thay đổi các suite chẩn đoán khóa trước đó.

| Bộ chẩn đoán giữ nguyên nhãn | Trước bổ sung | Sau bổ sung |
|---|---:|---:|
| Chính, Hit@5 theo ID nguồn tham chiếu | 41/52 | 40/52 |
| Bổ sung, Hit@5 | 12/12 | 11/12 |
| Bộ fresh cũ, nay chỉ dùng hồi quy | 12/16 | 12/16 |

Không đổi nhãn hoặc điều chỉnh thuật toán theo các câu này. Một ca khai sai thuế chuyển từ Điều 142 luật cũ sang Điều 45 Luật 108 mới ở vị trí đầu: có nguồn mới liên quan nhưng phép đo ID cũ vẫn tính hụt. Một ca hải quan không dấu bị nguồn nguyên tắc quản lý thuế đẩy điều tham chiếu xuống ngoài top 5; đây là hồi quy còn phải xử lý. Chưa coi mọi nguồn thay thế là đáp án đúng nếu chưa gán nhãn lại độc lập. Toàn bộ kiểm soát ngoài pháp lý/bộ lọc trống giữ trạng thái đúng; hai lỗi nhận diện của bộ fresh cũ vẫn còn. Các suite là chẩn đoán AI, không phải tỷ lệ đúng pháp luật.

## Tái lập và cập nhật an toàn

Từ thư mục `mscai/vietlegal`:

```powershell
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --extra ingest
.venv/Scripts/python.exe scripts/prepare_legal_update_sources.py
.venv/Scripts/python.exe scripts/import_legal_updates.py
.venv/Scripts/python.exe scripts/build_legal_registry.py
.venv/Scripts/python.exe scripts/audit_legal_data.py
# Dùng một thư mục chưa tồn tại; không ghi đè chỉ mục đang phục vụ:
.venv/Scripts/python.exe scripts/build_cpu_dense_index.py --output data/cpu-dense-repeat --extend-from data/cpu-dense-v1
```

Các tệp dữ liệu/hash đã khóa được commit; setup sử dụng chúng mà không cần tải nguồn mạng lúc chạy. Script tải lại kiểm tra tệp khớp hash danh mục đã khóa. Có thể nguồn tải đổi URL hoặc byte; khi đó phải đối chiếu bản mới và tạo danh mục/phiên bản mới, không bỏ kiểm tra hash.

## Việc chưa hoàn tất

- Đối chiếu phiên bản và lịch sử hiệu lực cho phần lớn văn bản dataset, cả các văn bản nền đã bổ sung ở đợt trước. Rà thêm bản hợp nhất/sửa đổi sau các công bố trong danh mục; không khẳng định danh mục này là bản mới nhất toàn bộ đến 27/10/2026.
- Thu thập các văn bản nền chưa khớp trong checklist, hướng dẫn và xử phạt theo từng lĩnh vực; bổ sung phụ lục, biểu mẫu và quy định ngành/địa phương khi cần.
- Bổ sung mốc theo điều/khoản, quan hệ hợp nhất với văn bản thành phần và lọc theo thời điểm tình huống. Hiện giao diện cảnh báo, chưa có bộ máy quyết định tính áp dụng tự động.
- Thẩm định độc lập về hiệu lực, nguồn thay thế hợp lệ và các tình huống thực tế; xử lý hồi quy hải quan được ghi nhận. Qwen và training vẫn hoãn.

## Một số nguồn chính thức

- [Luật Quản lý thuế](https://congbao.chinhphu.vn/van-ban/luat-so-108-2025-qh15-468670.htm).
- [Đăng ký doanh nghiệp](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-168-2025-nd-cp-45354/57297.htm), [văn bản sửa đổi](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-296-2026-nd-cp-470177/67429.htm).
- [Hướng dẫn bảo vệ dữ liệu cá nhân](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-356-2025-nd-cp-468371/61065.htm).
- Toàn bộ URL và hash nằm trong `official/legal_update_sources.json` và manifest JSONL; nhận định hiệu lực phải đọc bằng chứng điều khoản và giới hạn kèm theo.
