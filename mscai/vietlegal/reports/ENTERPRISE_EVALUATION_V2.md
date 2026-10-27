# Đánh giá tìm kiếm VietLegal — đường cơ sở corpus mở rộng

Ngày 27/10/2026. Bước 1: đo và phân tích; không thay đổi thuật toán tìm kiếm hoặc luật nhận diện sau khi xem điểm.

## Kết luận

Ứng dụng chạy ổn về kỹ thuật nhưng tìm kiếm chưa đủ tốt để coi là trợ lý pháp lý hoàn thiện. Cần ưu tiên câu không dấu, cách diễn đạt đời thường và nhận diện câu ngoài pháp lý có từ công ty/giám đốc.

## Thiết kế phép đo

- Corpus: 68.791 bản ghi; 68.782 đủ điều kiện truy xuất. BM25 regex + nhận diện lĩnh vực bằng quy tắc; không bật dense, model sinh, reranker hoặc NLI.
- 68 tình huống: 38 câu tự nhiên (mỗi nhóm một câu), 12 câu không dấu/viết tắt, 2 án lệ chính thức, 3 mã án lệ không có, 5 câu ngoài pháp lý, 4 bộ lọc không có dữ liệu và 4 câu thiếu dữ kiện.
- 52 câu có một điều/trích đoạn tham chiếu được chọn trước khi đo. 50 câu có thêm neo nội dung; 2 câu án lệ chỉ chấm đúng ID trích đoạn.
- Bộ v2 khóa bằng SHA256 trước khi đo; nguồn có ID, hash toàn văn, URL và trích đoạn nguyên văn. Trình đo kiểm tra hash corpus/câu hỏi, sự tồn tại của nguồn, nội dung trích và điều kiện được phép truy xuất trước khi chạy.
- So sánh tìm kiếm trực tiếp (raw) với Pipeline.answer mà API sử dụng: nhận diện → bộ lọc → truy xuất → đoạn trích. Đây là phép đo trong cùng tiến trình Python, chưa bao gồm HTTP/proxy/trình duyệt.
- Nhãn được AI đối chiếu với nội dung corpus, reviewed=false; chưa được chuyên gia độc lập thẩm định. Không gọi đây là legal gold hay chứng nhận đúng pháp luật.
- V1 bị loại trước lần đo do ba neo nội dung chưa khớp và câu hỏi năng lượng hỏi chu kỳ mà điều tham chiếu không nêu. V2 sửa theo nội dung nguồn trước khi xem thứ hạng.
- Không trùng câu hỏi chính xác với các bộ pilot/heldout cũ ở 38 câu tự nhiên. Một câu kiểm soát ngoài phạm vi trùng chính xác bộ cũ. Nhiều chủ đề/điều nguồn đã từng được dùng kiểm thử; 12 câu biến thể dùng chung điều tham chiếu với câu tự nhiên. Không coi cả bộ là held-out độc lập.

## Kết quả

Hit@5 ở đây là tỷ lệ tìm được điều tham chiếu đã chọn trong top 5, không phải tỷ lệ câu trả lời đúng. Vì mỗi câu có một điều tham chiếu, anchor Recall@5 bằng Hit@5. Nhãn chưa liệt kê mọi nguồn hợp lệ nên không báo Precision@5 hay số đo đúng pháp lý.

| Nhóm | Số câu | Raw Hit@5 | Qua pipeline Hit@5 | Raw MRR@5 | Qua pipeline MRR@5 |
|---|---:|---:|---:|---:|---:|
| Câu tự nhiên | 38 | 57.9% | 63.2% | 0.472 | 0.493 |
| Không dấu/viết tắt | 12 | 0.0% | 25.0% | 0.000 | 0.125 |
| Mã án lệ chính thức | 2 | 100.0% | 100.0% | 1.000 | 1.000 |
| Tổng câu có điều tham chiếu | 52 | 46.2% | 55.8% | 0.384 | 0.428 |

- Pipeline tìm được điều tham chiếu ở **29/52 câu**; câu tự nhiên **24/38**, biến thể không dấu/viết tắt **3/12**, án lệ chính thức **2/2**.
- Nhận diện đúng nhãn lĩnh vực dự kiến **63/68**. Khớp trạng thái dự kiến **60/64**; bốn câu thiếu dữ kiện chỉ chấm phạm vi, không đưa vào mẫu số trạng thái.
- Câu ngoài pháp lý: từ chối đúng **3/5**; hai câu có công ty/giám đốc bị nhận là pháp lý doanh nghiệp và nhận nguồn không liên quan.
- Cả **3/3 mã án lệ không có** và **4/4 bộ lọc trống** trả no_evidence.
- Neo nội dung xuất hiện trong đoạn trích ở **27/50 câu có neo**. Với 27 câu vừa tìm được đúng bản ghi vừa có neo, cả 27 đoạn trích chứa neo; chưa chấm đủ ngữ cảnh hoặc điều kiện ngoại lệ.
- Khởi tạo pipeline: **27.18 giây**. Truy vấn qua pipeline p50 **0.537 giây**, p95 **0.758 giây** trên máy hiện tại; không phải tải nhiều người dùng.

## Phân tích lỗi và giới hạn nhãn

1. **Không dấu:** bộ tokenizer BM25 giữ dấu, trong khi nhận diện lĩnh vực có bỏ dấu. Hai tầng xử lý không đồng nhất. 9/12 câu biến thể không tìm được điều tham chiếu.
2. **Phạm vi:** câu chọn ngay một nhà thầu và giữ hàng trên xe tải bị loại vì không chứa đúng các cụm từ luật nhận diện biết. Câu thuê gia công không dấu bị đẩy sang thuế do từ thue.
3. **Ngoài pháp lý:** từ công ty/giám đốc đủ để bật phạm vi doanh nghiệp dù câu hỏi thực tế về thực đơn hoặc bóng đá.
4. **Xếp hạng:** điều có tên chung như Giải thích từ ngữ bị chìm dưới điều có nhiều từ trùng; câu về thời hạn bị lẫn với thủ tục hoặc quyết định khác.
5. **Lọc theo chủ đề còn rộng:** BHXH/BHYT và các ngành trong cùng chủ đề có thể lẫn nhau; kiểm thử cho thấy câu BHXH không dấu nhận nguồn BHYT.
6. **Một điều tham chiếu chưa phải toàn bộ nguồn đúng:** câu hải quan có thể nhận điều hướng dẫn hồ sơ, câu ngoại hối nhận điều các trường hợp được sử dụng, câu xử phạt nhận quy định hướng dẫn thời hiệu. Những ca này là hụt điều đã chọn; chưa kết luận mọi kết quả đều sai. Cần bổ sung nhãn thay thế qua review riêng, tạo phiên bản mới và lưu kết quả v2 nguyên trạng.
7. **Thiếu dữ kiện:** bốn câu vẫn được đưa tới nguồn, nhưng chưa có cơ chế hỏi lại dữ kiện. Không có mô hình sinh đang chạy nên phép đo này không xác minh một kết luận pháp lý cụ thể.

## Danh sách ca cần phân tích

Các lỗi có thể chồng lấn; không cộng các cột lỗi thành số câu sai pháp lý.

| ID | Câu hỏi | Lỗi quan sát | Điều tham chiếu | Nguồn đứng đầu pipeline |
|---|---|---|---|
| enterprise-v1-001 | Công ty nợ quá hạn chưa trả được thì thế nào được coi là mất khả năng thanh toán? | anchor_not_in_top5 | Điều 5. Giải thích từ ngữ | Điều 12.1.TT.5.16. Xử lý tài chính khi giải thể công ty |
| enterprise-v1-004 | Bên mời thầu được chọn ngay một nhà thầu trong những trường hợp nào? | scope_mismatch, status_mismatch, anchor_not_in_top5 | Điều 23. Chỉ định thầu | không có |
| enterprise-v1-009 | Người làm việc theo hợp đồng lao động thuộc diện phải đóng bảo hiểm xã hội nào? | anchor_not_in_top5 | Điều 2. Đối tượng tham gia bảo hiểm xã hội bắt buộc và bảo hiểm xã hội tự nguyện | Điều 31. Căn cứ đóng bảo hiểm xã hội |
| enterprise-v1-011 | Đơn vị chở hàng bằng xe tải có được giữ hàng khi khách chưa thanh toán cước không? | scope_mismatch, status_mismatch, routing_lost_anchor | Điều 62. Quyền và nghĩa vụ của đơn vị kinh doanh vận tải hàng hóa bằng xe ô tô | không có |
| enterprise-v1-013 | Kế toán khai nhầm căn cứ tính thuế làm số phải nộp thấp đi; tra cứu quy định về hành vi này ở đâu? | anchor_not_in_top5 | Điều 33.4.LQ.142. Hành vi khai sai dẫn đến thiếu số tiền thuế phải nộp hoặc tăng số tiền thuế được miễn, giảm, hoàn, không thu | Điều 33.4.NĐ.2.15. Căn cứ ấn định thuế |
| enterprise-v1-016 | Doanh nghiệp mua bảo hiểm tài sản phải cung cấp thông tin gì và đóng phí ra sao? | anchor_not_in_top5 | Điều 2.3.LQ.21. Quyền và nghĩa vụ của bên mua bảo hiểm | Điều 2.3.TT.9.54. Cung cấp sản phẩm bảo hiểm thông qua doanh nghiệp môi giới bảo hiểm |
| enterprise-v1-017 | Lô hàng nhập về của công ty cần nộp những giấy tờ gì trong hồ sơ hải quan? | anchor_not_in_top5 | Điều 26.2.LQ.24. Hồ sơ hải quan | Điều 26.2.TT.9.16. Hồ sơ hải quan |
| enterprise-v1-018 | Hai công ty ở Việt Nam muốn ghi giá và thanh toán hợp đồng bằng ngoại tệ có được không? | anchor_not_in_top5 | Điều 22.5.PL.22. Quy định hạn chế sử dụng ngoại hối | Điều 22.5.TT.15.4. Các trường hợp được sử dụng ngoại hối trên lãnh thổ Việt Nam |
| enterprise-v1-019 | Doanh nghiệp triển khai hệ thống công nghệ thông tin cần tuân thủ nguyên tắc an toàn thông tin mạng nào? | anchor_not_in_top5 | Điều 3.1.LQ.4. Nguyên tắc bảo đảm an toàn thông tin mạng | Điều 3.3.TT.18.3. Nguyên tắc triển khai |
| enterprise-v1-021 | Bên mua chậm trả tiền, bên bán muốn kiện bằng trọng tài thì thời hạn khởi kiện tính thế nào? | anchor_not_in_top5 | Điều 37.9.LQ.33. Thời hiệu khởi kiện giải quyết tranh chấp bằng Trọng tài | Điều 37.9.LQ.31. Thời điểm bắt đầu tố tụng trọng tài |
| enterprise-v1-022 | Nhận quyết định thi hành án dân sự rồi thì bên phải trả nợ được tự nguyện thực hiện trong bao lâu? | anchor_not_in_top5 | Điều 30.2.LQ.45. Thời hạn tự nguyện thi hành án | Điều 30.4.NĐ.55. Quyết định thi hành án |
| enterprise-v1-024 | Công ty nhận một quyết định hành chính và muốn khiếu nại thì có bao lâu để thực hiện? | anchor_not_in_top5 | Điều 18.1.LQ.9. Thời hiệu khiếu nại | Điều 18.1.TT.1.22. Ban hành, gửi, công khai quyết định giải quyết khiếu nại |
| enterprise-v1-025 | Vi phạm hành chính của doanh nghiệp xảy ra từ lâu thì thời hiệu xử phạt được xác định ra sao? | anchor_not_in_top5 | Điều 39.13.LQ.6. Thời hiệu xử lý vi phạm hành chính | Điều 39.13.LQ.66. Thời hạn ra quyết định xử phạt vi phạm hành chính |
| enterprise-v1-034 | Doanh nghiệp nhận yêu cầu báo cáo thống kê: chế độ báo cáo quy định những nội dung gì? | anchor_not_in_top5 | Điều 31.1.LQ.40. Chế độ báo cáo thống kê | Điều 31.1.TT.65.3. Nội dung chế độ báo cáo thống kê |
| enterprise-v1-039 | Cong ty tra luong thu viec toi thieu bao nhieu phan tram? | anchor_not_in_top5 | Điều 20.2.LQ.26. Tiền lương thử việc | Điều 20.4.NĐ.6.21. Thu hồi giấy phép |
| enterprise-v1-042 | Ben thue gia cong hang co duoc dang ky nhan hieu rieng khong? | scope_mismatch, anchor_not_in_top5 | Điều 87. Quyền đăng ký nhãn hiệu | Điều 33.3.TT.89.7. Quản lý và sử dụng |
| enterprise-v1-043 | Nguoi lam theo hop dong lao dong co bat buoc tham gia BHXH? | anchor_not_in_top5 | Điều 2. Đối tượng tham gia bảo hiểm xã hội bắt buộc và bảo hiểm xã hội tự nguyện | Điều 2.2.TL.5.1. Đối tượng tham gia bảo hiểm y tế |
| enterprise-v1-044 | Chu nha xuong co nghia vu gi ve PCCC? | anchor_not_in_top5 | Điều 8. Trách nhiệm của cơ quan, tổ chức, hộ gia đình, cá nhân trong hoạt động phòng cháy, chữa cháy, cứu nạn, cứu hộ | Điều 39.13.TT.55.3. Mẫu biên bản và quyết định xử phạt vi phạm hành chính trong lĩnh vực hàng không dân dụng |
| enterprise-v1-045 | Tranh chap hop dong dua ra trong tai con thoi hieu khoi kien khong? | anchor_not_in_top5 | Điều 37.9.LQ.33. Thời hiệu khởi kiện giải quyết tranh chấp bằng Trọng tài | Điều 37.6.LQ.18. Bảo đảm tranh tụng trong xét xử |
| enterprise-v1-046 | Thanh toan bang ngoai te giua hai cong ty trong nuoc co bi han che? | anchor_not_in_top5 | Điều 22.5.PL.22. Quy định hạn chế sử dụng ngoại hối | Điều 22.5.TT.30.10. Chế độ báo cáo |
| enterprise-v1-047 | Phat 8% tren tong hop dong hay gia tri phan nghia vu vi pham? | anchor_not_in_top5 | Điều 34.11.LQ.301. Mức phạt vi phạm | Điều 34.2.TT.1.1. Ban hành Quy chế tổ chức, hoạt động của Ủy ban Cạnh tranh Quốc gia |
| enterprise-v1-048 | Bao cao tai chinh cuoi nam cua don vi ke toan gom gi? | anchor_not_in_top5 | Điều 17.1.LQ.29. Báo cáo tài chính của đơn vị kế toán | Điều 17.1.TT.60.1. Phạm vi điều chỉnh |
| enterprise-v1-050 | Nha xuong nao duoc mien giay phep xay dung? | anchor_not_in_top5 | Điều 43. Quy định chung về cấp giấy phép xây dựng | Điều 62. Nội dung môi giới bất động sản |
| enterprise-v1-059 | Công ty tôi muốn chọn thực đơn liên hoan, món nào ngon? | scope_mismatch, status_mismatch, nonlegal_question_received_evidence | không yêu cầu nguồn | Điều 12.1.LQ.81. Chủ tịch công ty |
| enterprise-v1-060 | Giám đốc muốn hỏi kết quả bóng đá tối qua. | scope_mismatch, status_mismatch, nonlegal_question_received_evidence | không yêu cầu nguồn | Điều 12.3.NĐ.3.10. Giám đốc |

## Thứ tự công việc cho bước 2

1. Chuẩn hóa tiếng Việt nhất quán ở query và chỉ mục; thử trên tập phát triển khác, giữ bộ v2 làm bộ hồi quy đã lộ.
2. Sửa nhận diện thue/thuê/thuế; bổ sung cách diễn đạt đấu thầu/vận tải và phân biệt câu pháp lý với từ ngữ bối cảnh doanh nghiệp.
3. Đo các cấu hình xếp hạng và lọc đề mục chuyên ngành; chỉ bật dense/hybrid hoặc reranker khi tương thích và có bằng chứng cải thiện.
4. Bổ sung nhãn nhiều nguồn hợp lệ cho các ca cần review. Tạo tập đánh giá mới được khóa trước lần chỉnh tiếp theo; tránh tiếp tục gọi v2 là held-out sau khi dùng để sửa.
5. Khi tiếp tục phần hỏi đáp, hỏi lại dữ kiện và kiểm tra nội dung được nguồn hỗ trợ. Không lấy mã trích dẫn đúng làm bằng chứng kết luận đúng.

## Tái lập

```powershell
.venv/Scripts/python.exe eval/run_enterprise_evaluation.py
```

Không chạy lại script chuẩn bị trên tệp đã khóa; muốn thay nhãn phải tạo phiên bản mới. Dữ liệu máy đọc: `enterprise_evaluation_v2_baseline.json`. Hồ sơ câu hỏi/nguồn: `../eval/ENTERPRISE_SOURCE_REVIEW_V2.md`.

Bước 1 đã hoàn thành ở mức đánh giá kỹ thuật có đối chiếu nguồn bằng AI. Thẩm định pháp lý độc lập và đo chất lượng sản phẩm ngoài thực tế vẫn chưa hoàn thành.
