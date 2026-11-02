# Sử dụng và bàn giao VietLegal không cần GPU — 02/11/2026

Đợt này hoàn thiện tìm kiếm chính xác, bảo toàn dữ liệu và khả năng cài lại. Không tải/chạy BGE, Qwen hoặc PhoBERT; không đổi `config.yaml` của profile AI. Cấu hình CPU là `config.bm25.yaml`: BM25 cho câu hỏi tình huống, SQLite FTS5 cho tìm nội dung, trả đoạn nguồn và các công cụ đọc/đối chiếu hiện có.

## Chạy ứng dụng

Tại repository root, bấm `Start-VietLegal-CPU.cmd`, hoặc:

```powershell
./Start-VietLegal.ps1 -Cpu
```

Cài mới từ hai dataset có sẵn:

```powershell
./mscai/vietlegal/setup.ps1 -Cpu -DatasetRoot F:/DAP
./Start-VietLegal.ps1 -Cpu
```

Yêu cầu Python 3.12+, Node.js phù hợp package-lock và `uv` cho script setup. Cài dependency cần mạng lần đầu; runtime CPU không gọi dịch vụ mô hình. Cổng mặc định 8023/5173, chỉ bind loopback. Có thể chọn `-BackendPort 8123 -UiPort 5273`. Dịch vụ đang có trên máy vẫn được giữ; launcher không tự giết tiến trình chiếm cổng.

## Hai cách tra cứu trên cùng màn hình

- **Hỏi tình huống pháp lý:** giữ BM25, phạm vi nghiệp vụ, nguồn theo lượt tra cứu, lịch sử và đối chiếu ngày hiện có. Chế độ CPU trả đoạn nguồn, chưa sinh kết luận bằng Qwen.
- **Tìm trong văn bản:** tìm cụm từ liên tiếp hoặc tất cả các từ; có/không dấu và không phân biệt hoa thường. Cụm từ khớp chuỗi từ qua dấu câu/xuống dòng; không tự sửa lỗi OCR hay các chữ bị tách bên trong một từ.

Có bộ lọc nguồn, loại nguồn, lĩnh vực metadata, mã điều chính xác và khoảng ngày bản công bố. Dùng mã như `Điều 9` hoặc `Điều 33.4.LQ.142`; tìm nội dung khoản/điểm bằng cụm từ. Mã điều được so toàn bộ, không lẫn Điều 1 với Điều 10. Lĩnh vực theo chủ đề/metadata, không phải phân loại tính áp dụng pháp lý.

Kết quả gom theo nhóm nguồn/bản công bố của reader. Có ngày, số hiệu, số mục khớp, đoạn nguyên văn có đánh dấu và phân trang nhóm/mục. **Đọc đúng vị trí khớp** mở reader cạnh kết quả, đi tới dòng chứa từ khớp; liên kết toàn trang giữ record, cụm tìm và anchor. Các chức năng chỉ dẫn, lịch sử/so sánh, hướng dẫn và MIX vẫn dùng chung reader. Chuyển hai cách tra cứu giữ biểu mẫu/kết quả của mỗi cách trong phiên trang; đóng nguồn cũ để tránh lẫn ngữ cảnh.

Ngày lọc **là ngày bản công bố, không phải ngày hiệu lực**. 3.044 bản ghi đủ điều kiện có ngày công bố, 67.373 bản ghi chưa có ngày sẽ bị loại khi dùng bộ lọc ngày. Không lấy ngày công bố thay quyết định luật áp dụng.

Chỉ mục phục vụ 70.417 bản ghi đủ điều kiện trong 70.428 bản ghi chính; không gồm 9 bản án gắn nhãn án lệ chưa xác minh và 2 bản nhập đã sửa ranh giới. Phụ lục/biểu mẫu/chú thích vẫn tra bằng công cụ riêng. Cache SQLite nằm trong `data/runtime/text-search/`, được gắn với hash nội dung, danh tính nhóm và metadata; nguồn gốc giữ nguyên. Lần đầu chuẩn bị chỉ mục có thể mất khoảng một phút trên máy kiểm thử; lần sau tái sử dụng cache. Không dùng cú pháp SQL/FTS thô từ ô tìm kiếm.

## Sao lưu và khôi phục dữ liệu

Chạy các lệnh sau trong `mscai/vietlegal`, dùng đường dẫn mới cho mỗi bản phát hành:

```powershell
.venv/Scripts/python.exe scripts/data_release.py backup --config config.bm25.yaml --output data/backups/vietlegal-20261102.zip
.venv/Scripts/python.exe scripts/data_release.py verify data/backups/vietlegal-20261102.zip
.venv/Scripts/python.exe scripts/data_release.py restore data/backups/vietlegal-20261102.zip --to data/restored/20261102
```

Kèm SHA256 ngoài archive khi chuyển file: lấy giá trị từ tệp `.zip.sha256`, thêm `--sha256 <giá trị>` vào `verify`/`restore`. Hash bên trong phát hiện hỏng file; không chứng thực tác giả hoặc tính đúng pháp lý của một gói từ bên thứ ba.

Gói chứa corpus nền, manifest, các nguồn bổ sung, sổ hiệu lực/phiên bản/chỉ dẫn/hướng dẫn/MIX và manifest đi kèm: 35 tệp, khoảng 48 MB nén trong lần nghiệm thu. `base_corpus_records=67.382` trong manifest chỉ đếm corpus dataset; sau khi nạp cùng các nguồn bổ sung, **runtime khôi phục đủ 70.428 bản ghi chính và 1.746 trích đoạn bổ sung**. Gói không chứa model, `.env`, lịch sử trình duyệt, mã ứng dụng hoặc tệp PDF/DOCX gốc trong cache đối chiếu. Dùng cùng phiên bản mã ứng dụng khi khôi phục; thẩm định/tái dựng nguồn cần lấy thêm các tệp gốc đã ghim hash.

Khôi phục chỉ vào thư mục mới; kiểm tra mọi hash, số lượng, ID trùng, đường dẫn, symlink và cấu hình trước khi xuất bản thư mục. Không ghi đè corpus đang phục vụ, không tự kích hoạt bản khôi phục. Muốn chạy bản đã khôi phục:

```powershell
# Từ repository root; dừng dịch vụ cũ hoặc chọn cổng khác trước.
./Start-VietLegal.ps1 -Config ./mscai/vietlegal/data/restored/20261102/config.cpu.yaml
```

## Quy trình cập nhật có thể quay lại bản cũ

1. Tạo backup bản đang phục vụ và giữ SHA256 ngoài gói.
2. Chuẩn bị/đối chiếu nguồn mới trong bản staging riêng bằng các script nhập nguồn hiện có; giữ URL, tệp gốc và hash. Không chỉnh trực tiếp các catalog release đã khóa.
3. Tạo bundle của bản ứng viên. So sánh trước khi sử dụng:

```powershell
.venv/Scripts/python.exe scripts/data_release.py compare --current data/backups/current.zip --candidate data/backups/candidate.zip
```

4. Đọc số ID thêm/xóa/thay đổi và danh sách artifact đổi; thay đổi nội dung/metadata đều yêu cầu rà soát. Công cụ không tự chứng nhận luật còn hiệu lực, không tự áp dụng/xóa dữ liệu và không coi khác chữ là sửa đổi pháp lý.
5. Khôi phục ứng viên vào thư mục mới, chạy kiểm tra nguồn/API/tình huống trên cổng khác. Chỉ chuyển cấu hình phục vụ sau khi đạt tiêu chí; quay lại bằng cấu hình/bundle cũ nếu lỗi. Cache tìm kiếm mới sẽ được gắn fingerprint mới.

Đây là quy trình phát hành snapshot an toàn, **chưa phải crawler cập nhật pháp luật liên tục**. Không ghi ngày hiện tại thành mốc đã rà soát khi chưa có chứng cứ mới.

## Đo và kiểm tra lại

```powershell
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe scripts/check_text_search.py --output reports/recheck-text.json --load
.venv/Scripts/python.exe eval/run_http_regression.py --config config.bm25.yaml --output-dir reports/recheck-bm25
```

Script HTTP mặc định qua UI proxy 5273; dùng `--base-url` khi đổi cổng. Chọn đường dẫn report chưa có để giữ số đo trước. Đánh giá BM25 dùng các bộ câu hỏi đã khóa, công khai lỗi; không phải bộ chuẩn pháp lý độc lập và không so ngang với hybrid/BGE khi khác cấu hình. Các số đo không bao gồm khởi động backend hoặc dựng chỉ mục lần đầu.

Nghiệm thu đợt này: **363 kiểm thử Python**, build production gốc và build sau cài `npm ci` vào thư mục mới đều đạt; 511 kiểm tra tìm nội dung và 396 kiểm tra reader/hướng dẫn/MIX qua proxy đạt. Kiểm tra tải nhỏ 28 yêu cầu, đồng thời 4: không lỗi, p95 khoảng 1,23 giây cho tìm văn bản; chưa là chứng nhận tải production.

Đánh giá 110 câu tình huống BM25 được giữ ở hai thư mục trước/sau sửa. Sửa nhầm “nợ công ty”/“tài sản công ty” thành tài sản công và bổ sung nhận diện “sử dụng đất”/“thửa đất”: bộ chính giữ **36/52**, bổ sung giữ **11/12**; bộ kiểm tra thêm **12/16 → 13/16**, định tuyến **20/22 → 22/22**. Không đổi câu hỏi/nguồn tham chiếu theo kết quả, không gọi đây là đánh giá độc lập sau khi đã dùng chẩn đoán sửa lỗi. BM25 vẫn bỏ sót một số nguồn; báo cáo không đánh dấu chất lượng hỏi đáp đã hoàn tất.

## Phần vẫn còn mở

Không đánh dấu hoàn tất dữ liệu pháp luật toàn diện: phần lớn lịch sử/hiệu lực vẫn cần đối chiếu chứng cứ; hướng dẫn và MIX còn giới hạn phạm vi. Chưa đánh giá câu trả lời Qwen/PhoBERT trong đợt này. Chưa nghiệm thu triển khai Internet nhiều người dùng; bản phát hành này phục vụ local, không tự mở mạng hoặc tạo tài khoản.

Xem [báo cáo đợt CPU](../reports/cpu_product_20261102/verification.json).
