# Ưu tiên 3 — nghiệm thu triển khai dữ liệu ngày 28/10/2026

Đã hoàn thành và kiểm tra phần triển khai cho snapshot được khóa trong đợt này: truy vết nguồn, sửa lỗi nhập, bổ sung phiên bản, tra phụ lục/biểu mẫu, ghi chú lịch sử theo điều và đối chiếu ngày. **Kết quả này chưa đóng toàn bộ yêu cầu “dữ liệu pháp lý đầy đủ, hiện hành cho mọi lĩnh vực doanh nghiệp”.** Không thay tiêu chí đó bằng việc có nguồn ở 38 nhóm hoặc có một script kiểm tra đạt.

## Dữ liệu phục vụ

| Thành phần | Kết quả |
|---|---:|
| Bản ghi từ hai dataset gốc, giữ nguyên hash | 67.382 |
| Bản ghi chính trong runtime | 70.428 |
| Đủ điều kiện tìm kiếm | 70.417 |
| Điều chính thức đang dùng / bản công bố | 3.042 / 39 |
| Phụ lục, biểu mẫu, chú thích và phần dẫn, tra riêng | 1.746 |
| Tệp gốc đã đọc và kiểm lại SHA256 | 40 |
| Quan hệ văn bản trong sổ đối chiếu | 34 |
| Đoạn trong chỉ mục CPU | 196.152 |

Các tệp gốc, model và chỉ mục không đưa vào Git. JSONL, danh mục, bằng chứng trích dẫn, manifest và script được lưu trong repo. Setup dựng lại chỉ mục từ nguồn đã khóa; runtime không cần truy cập mạng và không phụ thuộc thư mục cache tệp gốc. Không huấn luyện hoặc chạy Qwen/GPU.

Hai dataset vẫn gồm 65.538 điều Pháp điển và 1.844 bản án nguồn. Hai trích đoạn án lệ chính thức được giữ; chín bản gắn nhãn án lệ chưa xác minh vẫn bị chặn. Hai bản ghi nhập sai được giữ để kiểm toán và thay bằng hai bản sửa trong tìm kiếm.

## Những việc đã xử lý

**Phiên bản và lời dẫn.** Thêm 414 điều từ ba bản hợp nhất: [tổ chức tín dụng 143](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-143-2026-vbhn-lq-vpqh-470556/68770.htm), [tài nguyên nước 150](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-150-2026-vbhn-lq-vpqh-470647.htm), [địa chất và khoáng sản 149](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-149-2026-vbhn-lq-vpqh-470646.htm). Cả ba có thành phần với mốc tương lai trong lời dẫn. Danh mục 39 công bố giữ ngày lập, thành phần, mốc trích dẫn, SHA lời dẫn và tệp gốc; số hiệu/ngày được kiểm tra với trang Công báo. Chưa khẳng định đây là mọi phiên bản mới nhất trong toàn bộ hệ thống pháp luật.

**Sửa hai nhận định rà soát trước.** Lời dẫn của 42/VBHN-VPQH và 86/VBHN-VPQH đã liệt kê Luật 116/2025/QH15. Cảnh báo trước đây suy từ ngày lập bản hợp nhất rằng luật sửa đổi chưa được tích hợp là không đủ căn cứ. Sổ release bỏ hai cảnh báo sai, lưu lý do sửa và bằng chứng lời dẫn. Các sổ cũ được giữ như lịch sử, không còn là cấu hình phục vụ.

**Sửa hai ranh giới nội dung.** Điều 52 bản hợp nhất Luật Đầu tư 142/2026 và Điều 10 Thông tư 20/2026 từng chứa cả phụ lục/biểu mẫu phía sau. Bản sửa giữ đúng tiền tố nội dung gốc và vị trí kết thúc đoạn. Bản lỗi cũ vẫn đọc được qua ID, có nhãn lưu kiểm toán, bị loại trước top-k ở cả BM25 và dense. Có 73 vector tiền tố cũ thuộc hai bản lỗi vẫn được lưu để truy vết, nhưng không đủ điều kiện trả về.

**Phụ lục và biểu mẫu.** Đã trích 78 mục biểu mẫu, 20 mục phụ lục, 66 mục lục/phần dẫn và 1.582 chú thích DOCX. Đây là số trích đoạn, không phải số biểu mẫu điền tự động hay số biểu mẫu duy nhất. Chú thích có liên kết điều cha khi xác định được; chú thích PDF vẫn nằm trong nội dung PDF. Tra riêng qua `/api/v1/legal/supplements/search`, lọc số hiệu/loại, đọc đầy đủ và mở tệp gốc. Phần này không trộn vào các đoạn luật của câu trả lời. Tìm tên biểu mẫu ưu tiên tiêu đề in trên mẫu, phân biệt “hưởng” và “không hưởng”.

**Lịch sử theo điều.** Có 65.531 ghi chú Pháp điển, trích được 64.284 mốc đầu và 4.993 ghi chú có mốc thay đổi gắn được với cách ghi sửa đổi. Mỗi mốc giữ nguyên anchor, offset và hash ghi chú/nội dung. 1.254 điều chưa có mốc đầu trích được, gồm bảy điều không có ghi chú; không suy ra hiệu lực cho chúng. Đây là thông tin nguồn Pháp điển, **chưa được đối chiếu độc lập từng điều**, không tái tạo toàn văn lịch sử.

**Mốc riêng có chứng cứ.** Bốn quy tắc: toàn Điều 5 và Điều 6 Nghị định 318/2025/NĐ-CP; Điều 7 phụ thuộc nhóm đối tượng; riêng khoản 3 Điều 38 Luật 142/2025/QH15. Không lấy mốc của một khoản làm mốc cho toàn điều. Anchor và ngày phải khớp nội dung nguồn, kể cả khi manifest bị tính lại.

## Chính sách thời điểm và kết quả đo

Mặc định giữ thứ tự theo độ liên quan và hiển thị đối chiếu với ngày rà soát snapshot. Có thể chọn ngày tình huống và chủ động bật **Ưu tiên nguồn theo các mốc đã đối chiếu**. Chế độ này hạ ưu tiên nguồn có mốc chưa tới hoặc quan hệ thay thế có chứng cứ; giữ nguồn chưa rõ và chuyển tiếp. Bộ lọc số hiệu tường minh được tôn trọng. Không tự xác nhận văn bản áp dụng cho hồ sơ.

Không bật ưu tiên ngày mặc định vì các mốc ở cấp bản hợp nhất chưa đủ xác định điều nào chịu tác động. Đối chứng với cùng dữ liệu và cùng nhãn cho thấy một số nguồn tham chiếu bị hạ khỏi top 5. Tệp [đối chứng hồi quy](priority3_release_20261028/regression_comparison.json) ghi kết quả cuối, hash và giới hạn. Không đổi nhãn để che việc hụt nguồn cũ hoặc nguồn có mốc tương lai. Các bộ câu hỏi là chẩn đoán AI, không phải đánh giá đúng pháp luật độc lập.

| Bộ chẩn đoán giữ nguyên nhãn | Mặc định | Bật ưu tiên ngày |
|---|---:|---:|
| Chính, Hit@5 theo ID tham chiếu | 40/52 | 37/52 |
| Bổ sung | 12/12 | 10/12 |
| Fresh cũ, chỉ dùng hồi quy | 12/16 | 10/16 |

Toàn bộ 12 kiểm soát âm được xử lý đúng ở mặc định. Hai lỗi phân loại lĩnh vực của bộ fresh cũ và một ca trích đoạn không chứa anchor vẫn còn. Chưa chứng minh nguồn thay thế là đáp án pháp lý đúng bằng phép đo ID này.

210 kiểm thử Python đạt; build Next.js production đạt. Kiểm tra qua proxy production gồm 69 điều kiện về số liệu, hash nguồn của 39 công bố, biểu mẫu, bộ lọc, tùy chọn ngày, ranh giới hiệu lực và dữ liệu đầu vào sai. Kiểm tra giao diện desktop/điện thoại, biểu mẫu số 10 của Nghị định 374, thành phần hợp nhất, lịch sử và tùy chọn ngày được ghi trong báo cáo UI của đợt.

## Tái kiểm tra

Từ `mscai/vietlegal`, sau setup và khi ứng dụng đang chạy ở cổng 5273:

```powershell
.venv/Scripts/python.exe scripts/check_priority3_release.py --report reports/recheck-priority3/acceptance.json
.venv/Scripts/python.exe scripts/check_priority3_http.py
.venv/Scripts/python.exe eval/run_http_regression.py --output-dir reports/recheck-priority3/http
.venv/Scripts/python.exe eval/run_http_regression.py --date-preference --output-dir reports/recheck-priority3/http-date
```

Bộ kiểm tra offline cần cache 40 tệp gốc đã khóa; tải bằng các script chuẩn bị nguồn của từng đợt nếu cài máy mới. Thiếu tệp hoặc hash khác phải dừng, đối chiếu và tạo release mới; không bỏ kiểm tra hash. Script HTTP ghi lại báo cáo phục vụ hiện hành. Các script tạo nguồn release chủ động từ chối ghi đè artifact đã khóa.

## Điều kiện còn thiếu để đóng toàn bộ ưu tiên 3

- Chứng thực lịch sử sửa đổi/hiệu lực của phần lớn văn bản dataset và xác định phạm vi tác động theo điều/khoản. 39 công bố đối chiếu danh tính/ngày không đồng nghĩa 39 văn bản được chứng nhận hiện hành toàn phần.
- Đối chiếu danh mục hướng dẫn, xử phạt, thủ tục, văn bản địa phương, điều ước và quy định ngành có điều kiện. Kiểm kê ứng viên ở 38 nhóm đã có trong [acceptance.json](priority3_release_20261028/acceptance.json); khớp theo tên/chủ đề có thể chồng lấn, không xác nhận tính đầy đủ hoặc áp dụng. 77 tên văn bản nền là checklist hữu hạn.
- Thẩm định độc lập nguồn thay thế, tình huống thật và các mốc chuyển tiếp trước khi dùng làm kết luận pháp lý. Không tự ghi “đã thẩm định” hoặc tạo điểm tin cậy giả.

Các việc này được giữ là công việc còn mở của ưu tiên 3. Bản triển khai kỹ thuật có thể sử dụng và kiểm tra lại ngay; chưa phải chứng nhận hoàn thiện dữ liệu pháp luật toàn diện.
