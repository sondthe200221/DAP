**L2 đã kích hoạt thử nghiệm và xác nhận qua ứng dụng thật — 02/11/2026.**

Địa chỉ: <http://127.0.0.1:5173/vietlegal>. HTTP status xác nhận `nli_enabled: true`, backend `onnx_cpu`, model `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`, policy `enforce`. Backend thử nghiệm 8033 đã được dừng sau khi ứng dụng chính hoạt động. Cấu hình trước triển khai được giữ tại `data/runtime/config.bge.yaml.pre-l2` và `config.yaml.pre-l2`.

**Phần đã bổ sung**

- Checkpoint NLI đã huấn luyện sẵn trên MNLI/XNLI, bản ONNX FP32, CPU 4 thread; không huấn luyện mới và không bật PhoBERT. Nguồn/model card: [MoritzLaurer/mDeBERTa-v3-base-mnli-xnli](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli). Revision và hash model/tokenizer/config được cố định, runtime chỉ đọc local, không chạy mã từ Hub.
- Tách nhận định và gắn mã cuối câu/dòng; không tự gán nguồn cuối đoạn cho mọi nhận định trước đó. Chỉ đối chiếu với excerpt mà Qwen được cấp trong chính lượt hỏi.
- NLI nhận đầy đủ các cửa sổ token trong ngân sách; vượt giới hạn, thiếu mã, model lỗi hoặc không đủ điểm đều không được coi là hỗ trợ. Ngưỡng entailment 0,8, chưa được hiệu chỉnh thành xác suất đúng pháp lý.
- Chốt văn bản để không lấy nhánh điều kiện của chủ thể khác làm căn cứ; không đoán đại từ. Kiểm tra ngoại lệ nêu rõ không bị thay thế, hoặc bị bỏ trong nhận định giới hạn chung. Đây là kiểm tra bảo thủ, không phải bộ suy luận pháp luật đầy đủ.
- Tối đa một lần viết lại từ cùng tập nguồn. Bản viết lại phải qua L1 và L2 lại. Không đạt thì trả `grounding_blocked`, giữ lại bản nháp và tiếp tục hiển thị nguồn. Lỗi kiểm tra trả `grounding_unavailable`; không âm thầm bỏ qua L2.
- Giao diện có mục **L2**, chi tiết nhận định, nhãn và điểm model kèm giới hạn. Lịch sử trình duyệt cũ không tự được kiểm định lại; cần bấm tra cứu lại.
- Setup/preflight và hướng dẫn chuẩn bị/xác minh artifact; extra `cpu-nli` đã khai báo. Không cần PyTorch/Transformers cho backend ONNX này.

**Các vòng đối chứng được giữ nguyên**

1. INT8 chính thức: trên 12 cặp văn bản, không chấp nhận ca âm nhưng chặn nhầm 3/4 ca dương. Replay 78 câu trả lời cũ giữ lại cả 78. Bản này **không được dùng trong cấu hình triển khai**. Bằng chứng `model_diagnostic.json`, `replayed_answers.*`.
2. FP32 trước chốt điều kiện: hỗ trợ đúng 4/4 ca dương, nhưng chấp nhận sai T02 đảo vai trò đặt cọc. Kết quả lỗi giữ nguyên trong `fp32_model_diagnostic.json`.
3. FP32 với đối chiếu nhánh điều kiện và chốt ngoại lệ: bộ hồi quy cuối chấp nhận 4/4 ca hỗ trợ, giữ lại 8/8 ca mâu thuẫn/chưa đủ căn cứ (`final_model_diagnostic.json`). Đây là kết quả quyết định giữ/hiển thị; không phải độ chính xác phân loại ba nhãn 12/12. Các ca đã dùng sửa lỗi không phải test độc lập.
4. Replay FP32 78 câu cũ ở giai đoạn trước chốt ngoại lệ cuối: 10 qua, 68 giữ lại; ca sai đặt cọc `enterprise-v1-067` bị giữ. Có nhiều câu gộp mã cuối đoạn và nhận định không có mã riêng. Không dùng replay này làm tỷ lệ đúng/sai của model hoặc thống kê runtime cuối. Bằng chứng `fp32_replayed_answers.*`.
5. Backend ứng viên FP32 ban đầu có câu phạt hợp đồng thay ngoại lệ Điều 266 thành thỏa thuận khác dù NLI cho điểm cao. Đã giữ nguyên phản hồi lỗi trong `fp32_live_candidate.jsonl`, bổ sung kiểm tra ngoại lệ và chạy lại trước kích hoạt. Không coi điểm NLI cao là chứng nhận nội dung đúng.

**Kiểm tra ứng dụng sau kích hoạt**

Qua proxy Next.js thật, sáu ca trong `production.jsonl`:

- Hỏi mức phạt hợp đồng có dấu: `grounding_blocked`, khoảng 9,24 giây. Lần viết lại có một nhận định được hỗ trợ nhưng thêm các nhận định khác thiếu mã/chưa đủ căn cứ; toàn bộ bản nháp được giữ đúng policy.
- Cùng câu không dấu: `answered`, qua L1/L2, khoảng 3,21 giây; giữ ngoại lệ Điều 266 trong câu trả lời.
- Đặt cọc thiếu tình tiết: `grounding_blocked`, khoảng 9,70 giây sau lần viết lại.
- Đặt cọc nêu rõ chủ thể: `answered`, qua L1/L2, khoảng 3,59 giây. Điều này chỉ chứng minh đối chiếu đoạn nguồn, không xác định mọi điều kiện áp dụng theo hồ sơ.
- Câu ngoài phạm vi: `out_of_scope`, không sinh kết luận pháp lý.
- Bộ lọc mã văn bản không tồn tại: `no_evidence`.

SSE ngoài phạm vi đạt kiểm tra `result`/`done`. Luồng stream gửi trạng thái và kết quả đã kiểm tra, không stream bản nháp thành câu trả lời trước L2. Bundle JavaScript giao diện mới được tải thành công qua HTTP và có trạng thái L2. Chưa kiểm tra lại thao tác trình duyệt bằng công cụ UI trong đợt này.

**393 unit test đạt**, một cảnh báo deprecation Starlette/httpx; TypeScript và build Next.js production đạt; compileall và `git diff --check` đạt. Log cuối `post-activation-tests.txt`. Kiểm tra prepare theo cấu hình dùng artifact đã cài đạt ở chế độ local, không gọi mạng. Cú pháp setup được kiểm tra riêng, không chạy lại ETL trên snapshot đang dùng.

**Dữ liệu và model đang dùng**

70.428 bản ghi, 70.417 searchable; BGE-M3 vẫn 184.914 đoạn, 1.024 chiều. SHA256 và mtime của hai tệp chỉ mục BGE trước/sau giống nhau. Không xây index, không embedding lại, không sửa dữ liệu nguồn. Qwen 7B và MiniLM giữ nguyên model; NLI chạy CPU và không sử dụng thêm VRAM. Chi tiết cấu hình, hash mã và trạng thái phục vụ trong `activation.json`; trạng thái vận hành cũng lưu tại `data/runtime/l2-activation.json`.

**Giới hạn còn lại**

L2 đang bật ở chế độ thử nghiệm có chặn, chưa được chuyên gia pháp lý kiểm chứng độc lập. Model NLI tổng quát vẫn có thể bỏ sót hoặc chặn nhầm; các chốt chữ có thể từ chối cách diễn đạt tương đương. Câu hỏi rõ vẫn có thể bị giữ vì Qwen thêm nhận định không có căn cứ. Không hạ ngưỡng hay bỏ qua L2 để tăng số câu được hiển thị.

Chưa có bộ dữ liệu huấn luyện pháp lý được chuyên gia thẩm định cho PhoBERT; không tự gán trạng thái đã review hoặc huấn luyện từ các ca bẫy đang đánh giá. Để chứng nhận chất lượng cần bộ chuyên gia riêng, hiệu chỉnh confidence, đo false accept/false block và đánh giá rộng hơn. L2 không xác nhận văn bản còn hiệu lực, corpus đầy đủ hoặc luật áp dụng tại ngày của hồ sơ. Lỗi định tuyến, rerank và cấp đủ nguồn vẫn cần sửa riêng.

Cách chuẩn bị, cấu hình và tái hiện: `docs/L2_RUNTIME.md`. Các thay đổi ở nhánh `codex/gpu-hybrid-acceptance`, chưa push.
