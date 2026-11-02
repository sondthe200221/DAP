**L2 trong profile BGE + Qwen**

`config.yaml` và `config.bge.yaml` bật NLI `onnx_cpu`, `policy: enforce`. Model là [MoritzLaurer/mDeBERTa-v3-base-mnli-xnli](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli), checkpoint đã huấn luyện MNLI/XNLI, hỗ trợ tiếng Việt. Dùng revision `8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c`, ONNX FP32, manifest SHA256 `f8cf1ba1eae2374e0fc600326360b27e03e0642bd3937afce917638fb95df118`. Model chưa fine-tune pháp lý; không phải PhoBERT.

Chuẩn bị trên máy đã có snapshot và chỉ mục BGE:

```powershell
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --extra cpu-nli
.\.venv\Scripts\python.exe scripts/prepare_nli_assets.py --config config.bge.yaml
.\.venv\Scripts\python.exe scripts/run_local.py --config config.bge.yaml --no-browser
```

Chuẩn bị model tải khoảng 1,13 GB một lần. Nếu manifest và các tệp đã khớp hash thì chỉ kiểm tra local, không gọi mạng, không xây lại index. Runtime không gọi Hugging Face, không tải model ngầm. Script không ghi đè model hiện có khi phát hiện hash sai. Setup mặc định cũng chuẩn bị NLI khi profile yêu cầu; `-Cpu` dùng profile BM25 không có NLI.

**Luồng xử lý**

1. BM25 + BGE → RRF → MiniLM → Qwen sinh bản nháp từ nguồn của lượt hỏi.
2. L1 kiểm tra mã nguồn; mã lạ hoặc thiếu mã bị chặn như trước.
3. Tách nhận định, giữ mã ngay sau dấu câu hoặc trên dòng riêng cùng nhận định trước đó. Không tự gán mã cuối đoạn cho mọi câu trước đó.
4. NLI nhận phần trích được cấp cho Qwen và nội dung nhận định đã bỏ mã trích dẫn. Chạy các cửa sổ token có chồng lấn; không cắt ngầm giả thuyết hoặc bỏ qua phần đuôi nguồn. Quá ngân sách được đánh dấu chưa kiểm chứng.
5. Đối chiếu điều kiện có chủ thể đối lập bằng phép khớp điều kiện nguyên văn có chuẩn hóa tối thiểu; không đoán đại từ. Kiểm tra giữ nguyên ngoại lệ được nêu rõ. Đây là chốt văn bản bảo thủ, có thể từ chối diễn đạt tương đương nhưng khác chữ.
6. Mọi nhận định phải được hỗ trợ với điểm entailment tối thiểu 0,8. Mâu thuẫn, trung lập, thiếu trích dẫn, quá giới hạn hoặc lỗi model không được coi là đạt.
7. Cho phép tối đa một lần viết lại từ cùng tập nguồn, không lấy bản nháp chưa kiểm chứng làm nguồn. Bản viết lại phải qua L1 và L2 lại. Nếu còn lỗi thì trả trạng thái giữ lại câu trả lời, không hiển thị bản nháp thành kết luận.

Các giới hạn mặc định: 384 token/cặp, 160 token/nhận định, 8 cửa sổ/nhận định, 12 nhận định và 24 cặp/lần kiểm tra. Mỗi lần viết lại có ngân sách kiểm tra riêng. ONNX dùng CPU, 4 thread; không chiếm thêm VRAM cho NLI. Điểm softmax là điểm model chưa hiệu chỉnh, không phải xác suất câu trả lời đúng pháp luật.

**Quan sát trên ứng dụng**

`GET /backend-api/api/v1/legal/status` trả `nli_enabled: true` và thông tin backend/model/policy. Kết quả hỏi đáp có `audit.l2`, gồm `decision`, từng nhận định, mã nguồn, nhãn, điểm và lý do chưa xác nhận. Trạng thái `grounding_blocked` giữ lại bản nháp; `grounding_unavailable` báo kiểm tra chưa hoàn tất. Nguồn vẫn được hiển thị để đọc.

Trong giao diện, mục **L2** nằm phía trên câu trả lời/nguồn. Mở **Chi tiết kiểm tra** để xem từng nhận định. Kết quả cũ trong lịch sử trình duyệt không tự được kiểm tra lại; chọn câu hỏi rồi bấm tra cứu lại. Profile BM25 không bật L2.

**Kiểm thử và bảo trì**

```powershell
.\.venv\Scripts\python.exe scripts/check_nli_model.py --model-path models/cpu_nli_fp32 --output reports/l2-repeat/model.json
.\.venv\Scripts\python.exe scripts/check_l2_runtime.py --base-url http://127.0.0.1:5173/backend-api --output reports/l2-repeat/runtime.jsonl
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
```

Dùng thư mục kết quả mới. Các ca đã dùng sửa chốt điều kiện/ngoại lệ là hồi quy, không còn là kiểm định độc lập. Xem báo cáo triển khai để phân biệt INT8, FP32 trước/sau chốt và runtime cuối.

Để đổi model, phải chuẩn bị artifact có provenance, revision, label mapping và hash phù hợp; đo false accept/false block trên bộ chuyên gia độc lập trước khi đổi threshold hoặc policy. Không huấn luyện từ các ca bẫy đã dùng đánh giá hoặc tự đánh dấu chúng là đã được chuyên gia review. Bộ dữ liệu pháp lý được thẩm định vẫn là công việc cần bổ sung trước khi chứng nhận chất lượng.

L2 chỉ đánh giá sự hỗ trợ từ đoạn nguồn. Không tự xác nhận văn bản còn hiệu lực, tính đầy đủ nguồn hoặc luật áp dụng cho hồ sơ. BGE, MiniLM và Qwen được giữ nguyên model; lỗi định tuyến và chất lượng nguồn vẫn cần sửa riêng.
