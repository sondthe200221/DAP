# Ưu tiên 3 — nghị định hướng dẫn và danh mục bản gốc, 28/10/2026

Đã bổ sung **134 điều từ bốn nghị định**, đưa danh mục văn bản gốc lên ứng dụng. Runtime **70.012 bản ghi / 70.003 tìm kiếm được**. Chín nhãn án lệ chưa xác minh tiếp tục bị chặn. Không huấn luyện, không chạy Qwen hoặc dùng GPU.

## Nguồn mới

| Bản công bố chính thức | Nội dung | Điều | Mốc hiệu lực chung đã đối chiếu |
|---|---|---:|---|
| [165/2025/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-165-2025-nd-cp-45395.htm) | Hướng dẫn Luật Dữ liệu | 34 | 01/07/2025, Điều 33 |
| [318/2025/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-318-2025-nd-cp-46804/60300.htm) | Đăng ký lao động, thông tin thị trường lao động | 25 | 01/01/2026, Điều 25; có mốc riêng |
| [352/2025/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-352-2025-nd-cp-468351.htm) | Dịch vụ việc làm | 29 | 01/01/2026, Điều 27 |
| [374/2025/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-374-2025-nd-cp-468724.htm) | Bảo hiểm thất nghiệp | 46 | 01/01/2026, Điều 45 |

`official/guidance_20261028.jsonl` có SHA256 `4023015b2ef2bf5d3aa9cc44bb390bfc81250a5283b1a3653234d94c25ad795a`. Không sửa nội dung các đợt nhập cũ. Danh mục giữ hash tệp, trang nguồn, ngày văn bản, số điều và vị trí trích. Mốc đã đối chiếu không chứng nhận toàn bộ quy định còn hiệu lực hoặc đã đủ sửa đổi.

PDF 318 bị tách dòng thành nhiều đoạn ký tự khi đọc thông thường. Đợt mới dùng chế độ bố cục của pypdf; các đợt cũ giữ bộ đọc cũ. Đã đối chiếu trực quan trang 30 PDF 165 và trang 16 PDF 318, kiểm tra đủ chuỗi điều và ranh giới cuối phần điều. Hai nguồn khác dùng DOCX. Phụ lục/biểu mẫu chưa được lập chỉ mục.

## Tính năng sử dụng được

Mục **Văn bản gốc và phụ lục/biểu mẫu** tại `/vietlegal` có **36 bản công bố bổ sung riêng / 2.628 điều**. Đây không phải toàn bộ 4.477 nhóm công bố của corpus.

- Tìm tên/số hiệu, hỗ trợ không dấu; lọc nghị định hoặc nhóm văn bản khác.
- Mở trang Công báo và tệp PDF/DOCX đầy đủ, có phụ lục/biểu mẫu nếu nguồn kèm theo. Chỉ chấp nhận HTTPS, máy chủ chính thức cho phép và SHA256 trong metadata đã chốt.
- Xem số điều đã nhập, ngày văn bản, mốc hiệu lực chung và lưu ý chuyển tiếp. Ngày văn bản khác ngày đăng Công báo, không dùng thay ngày hiệu lực.
- API `/api/v1/legal/publications` lấy danh mục từ cùng snapshot phục vụ tra cứu.

Mở tệp trên máy chủ chính thức cần mạng; khi URL tải thay đổi có thể dùng trang Công báo bên cạnh. Binary nguồn giữ local trong `data/official/guidance-20261028`, không đưa vào Git.

## Hiệu lực và quan hệ

Sổ mới `official/legal_registry_guidance_20261028.json` có **25 công bố đối chiếu mốc / 33 quan hệ có chứng cứ**, giữ nguyên sổ cũ.

- Thêm bốn quan hệ hướng dẫn; 352 quy định 23/2021 hết hiệu lực, 374 quy định 28/2015 và 61/2020 hết hiệu lực, kèm lưu ý chuyển tiếp.
- Khoản 3 Điều 42 Nghị định 356 sửa khoản 2 Điều 16 Nghị định 165. Nguồn 165 giữ bản gốc và cảnh báo đọc cùng sửa đổi, không tự hợp nhất nội dung.
- Điều 25 Nghị định 318: mốc chung 01/01/2026; hồ sơ/trình tự của nhóm BHXH bắt buộc từ 01/07/2026; một số nhóm khác từ 01/01/2027. Lưu ý hiển thị cùng nguồn, ràng buộc ID/hash/điều chứng minh; bộ nạp kiểm tra chứng cứ thuộc đúng văn bản.

68.166 bản ghi luật gồm 1.260 đối chiếu mốc công bố, 821 đối chiếu quan hệ, 66.085 chưa có đối chiếu tương ứng. **Chưa bản ghi nào được chứng nhận đầy đủ hiệu lực hiện hành.** Checklist 77 mục nền cho 38 lĩnh vực vẫn hữu hạn, không xác nhận hoàn thiện dữ liệu.

## Kiểm chứng

- **172 test Python đạt**; một cảnh báo deprecation Starlette/httpx. Bao gồm ranh giới trích, quan hệ sửa đổi, mốc riêng, ràng buộc chứng cứ và URL tệp gốc.
- Build production Next.js thành công. Trình duyệt thật: danh mục 36 bản công bố; tìm 318 và mở lưu ý 2027; tìm `viec lam` ra bốn bản, lọc nghị định còn ba; không khớp có thông báo rõ. Ảnh local `data/runtime/guidance-library-proof.png`.
- Proxy thật: **134/134 điều khớp hash**, bốn truy vấn lọc số hiệu đúng nguồn, metadata tệp khớp; bốn câu tự nhiên có văn bản mới trong top 5. [Kiểm tra HTTP](legal_guidance_20261028/deployed_verification.json) là chẩn đoán AI, không phải gold độc lập.
- Smoke UI/proxy/SSE/đọc nguồn/sáu tình huống đạt. Dịch vụ chạy lại tại `http://127.0.0.1:5273/vietlegal`.
- Chỉ mục CPU v4: **195.211 đoạn**, xác minh/dùng lại 194.885, thêm 326. Snapshot SHA256 `abfe7179e24b3e37df0beaae977ae22cb48b35fdddb14cd81c1f2f0d9faed266`. Giữ chỉ mục cũ; không ghép Nemotron.

Ba bộ câu hỏi đã khóa được chạy lại, không đổi nhãn:

| Bộ chẩn đoán | Điều tham chiếu trong top 5 | Đợt trước | p95 lần này |
|---|---:|---:|---:|
| Chính | **39/52** | 40/52 | 4,28 giây |
| Bổ sung | **12/12** | 12/12 | 4,11 giây |
| Fresh cũ, nay dùng hồi quy | **12/16** | 12/16 | 2,57 giây |

**Có một hồi quy chưa xử lý**: `enterprise-v1-009` hỏi đối tượng BHXH, nhưng các điều BHTN cạnh tranh làm điều tham chiếu rơi khỏi top 5. Giữ nguyên kết quả/nhãn trong [so sánh hồi quy](legal_guidance_20261028/regression_changes.json). Các ví dụ việc làm mới cũng còn nguồn cũ xếp trước dù đã cảnh báo hết hiệu lực/sửa đổi. Bộ fresh còn hai lỗi phạm vi. Không gọi đây là cải thiện chất lượng retrieval.

Lần này đo đường trả người dùng, bỏ raw; có công việc khởi động/kiểm tra khác chạy cùng máy. Chưa kiểm thử tải hoặc chứng minh mọi lượt dưới 2,5 giây. Nhãn AI và điều neo có thể chưa bao phủ mọi nguồn đúng, nhưng điều đó không tự xóa lỗi quan sát được.

## Chạy lại và phần còn lại

```powershell
.venv/Scripts/python.exe scripts/prepare_guidance_sources.py
.venv/Scripts/python.exe scripts/import_guidance.py
.venv/Scripts/python.exe scripts/build_guidance_registry.py
# Đích phải là thư mục mới:
.venv/Scripts/python.exe scripts/build_cpu_dense_index.py --output data/cpu-dense-guidance-repeat --extend-from data/cpu-dense-v3-foundations
```

Ưu tiên 3 **chưa hoàn tất**. Cần tiếp tục đối chiếu phiên bản/sửa đổi theo thời điểm, phân biệt BHXH/BHTN và nguồn bị thay thế trong xếp hạng; bổ sung hướng dẫn, xử phạt, thủ tục, biểu mẫu ở các lĩnh vực khác. Danh mục giúp mở phụ lục gốc, chưa biến phụ lục thành dữ liệu tra cứu có cấu trúc. Chưa có bộ máy tự quyết định luật áp dụng theo ngày hoặc thẩm định pháp lý độc lập; Qwen/training tiếp tục hoãn.
