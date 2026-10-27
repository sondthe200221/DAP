# Cải thiện nhận diện và tìm kiếm tiếng Việt — 27/10/2026

## Thay đổi đã kiểm chứng

- Giữ BM25 có dấu cho câu có dấu. Với câu không dấu, dùng nhánh BM25 bỏ dấu được xây từ cùng văn bản và tần suất từ; không dùng vector hoặc model mới.
- Nhánh bỏ dấu lưu postings gọn và tính điểm theo cùng công thức BM25Okapi; có kiểm thử so sánh số điểm với rank_bm25 trên corpus nhỏ có từ trùng sau bỏ dấu.
- Mở rộng các viết tắt BHXH, BHYT, PCCC, TNHH, GTGT/VAT, TNDN/TNCN theo ranh giới từ. Mở rộng trước khi bỏ dấu để vật không bị biến thành viết tắt VAT.
- Phân biệt thuê/thuế theo ngữ cảnh; thêm từ vựng nhà thầu, xe tải/nhà xe và mua hàng; không tự nhận câu về thực đơn/thời tiết/kết quả bóng đá là pháp lý chỉ vì có công ty/giám đốc. Câu có nội dung hợp đồng, quyền, nghĩa vụ, xử phạt vẫn được xem xét như pháp lý.
- Loại trường hợp thì công ty bị nhận thành thi công sau khi bỏ dấu. Chọn cửa sổ đoạn trích bằng token chuẩn hóa nhưng giữ nguyên văn bản và offset gốc.
- Trình đánh giá từ chối ghi đè kết quả cũ. API trạng thái công khai tokenizer hiện dùng.

## Kết quả trên cùng câu hỏi, nhãn và corpus

Đo khả năng tìm được điều tham chiếu đã chọn trong top 5. Không phải tỷ lệ trả lời đúng pháp luật.

| Nhóm | Trước sửa | Bản được chọn |
|---|---:|---:|
| 38 câu tự nhiên | 63.2% | 65.8% |
| 12 câu không dấu/viết tắt | 25.0% | 75.0% |
| 2 mã án lệ | 100.0% | 100.0% |
| Tổng 52 câu có nguồn tham chiếu | 55.8% | 69.2% |
| 12 câu có nguồn trong bộ bổ sung | 50.0% | 91.7% |

- Bộ 68 câu: MRR@5 qua pipeline 0.428 → 0.569. Nhận diện đúng nhãn phạm vi 92.6% → 100.0%.
- Ca tìm thêm được điều tham chiếu: enterprise-v1-011, enterprise-v1-042, enterprise-v1-043, enterprise-v1-045, enterprise-v1-047, enterprise-v1-048, enterprise-v1-050. Ca trước tìm được nhưng nay mất: không có.
- Bộ bổ sung: nhận diện đúng phạm vi 75.0% → 100.0%. Ca mất điều tham chiếu: không có.
- Câu ngoài pháp lý: bộ chính 3/5 → 5/5; bộ bổ sung 0/3 → 3/3.
- Khởi tạo trên lần đo này: 37.06s (trước: 27.18s). Truy vấn pipeline p50 0.538s, p95 0.769s. Không phải phép đo nhiều người dùng.

## Thiết kế và giới hạn phép đo

- Bộ 68 đã được dùng phân tích/sửa nên nay là bộ hồi quy đã lộ, không phải held-out. Manifest gốc giữ lịch sử lúc khóa; trường production_tuning_on_this_set=false trong manifest mô tả thời điểm tạo bộ, không mô tả việc sửa thuật toán lần này.
- Bộ bổ sung 20 tình huống được khóa trước khi sửa: 12 câu có nguồn tham chiếu khác ID bộ 68, 3 câu ngoài pháp lý, 3 câu kiểm tra phạm vi và 2 bộ lọc rỗng. Cũng do AI soạn sau khi đọc nguồn; kết quả trước/sau được dùng phân tích nên không phải đánh giá chuyên gia độc lập hoặc bộ mù.
- Không sửa nhãn hoặc thêm ID nguồn kỳ vọng dựa theo kết quả. Baseline và dữ liệu khóa giữ nguyên. Số lượng nguồn hợp lệ thay thế chưa được chú giải đầy đủ.
- Thử nghiệm trung gian bỏ dấu toàn bộ đạt 34/52 nhưng câu tự nhiên tụt từ 24/38 xuống 23/38; không chọn để chạy. Bản dùng hai cách tìm đạt kết quả trong bảng. Thử nghiệm trung gian có thay đổi luật phạm vi cùng thời điểm, không phải ablation tách riêng từng yếu tố.
- 134 kiểm thử Python đạt, gồm điểm BM25 nhánh postings, xử lý dấu/viết tắt/ngữ cảnh và trích đoạn đúng offset. Kiểm thử kỹ thuật không chứng minh đúng pháp luật.

## Phần còn thiếu

- Các câu đời thường về thời hiệu, điều kiện và khái niệm vẫn có thể không tìm đúng điều đã chọn. Cần tiếp tục cải thiện xếp hạng và gán nhãn nhiều nguồn hợp lệ.
- Một số câu tìm được đúng bản ghi nhưng cửa sổ đoạn trích chưa chứa neo nội dung được chọn trong bộ đo. Cần cải thiện chọn đoạn theo mệnh đề và đánh giá đủ ngữ cảnh.
- Câu nhập lẫn có dấu/không dấu, viết sai chính tả và các cách nói chưa có trong quy tắc chưa được kiểm chứng rộng.
- Chưa bật dense/hybrid, reranker, NLI hay model sinh; vẫn giữ yêu cầu hoãn Qwen/huấn luyện.

## Tái lập

```powershell
.venv/Scripts/python.exe eval/run_enterprise_evaluation.py --output reports/repeat-vietnamese-68.json
.venv/Scripts/python.exe eval/run_enterprise_evaluation.py --questions eval/enterprise_followup20.v1.diagnostic.jsonl --output reports/repeat-vietnamese-20.json
```

Chọn tên đầu ra mới nếu tệp đã có. Chạy `eval/compare_vietnamese_runs.py` để tạo lại bảng so sánh. Các JSON *_baseline giữ bản cũ; *_accepted là bản đã chọn.
