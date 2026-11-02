**Kết luận nghiệm thu ngày 02/11/2026:** môi trường, luồng Hybrid + Qwen và các chức năng đọc/tra cứu đạt kiểm tra vận hành. **Chưa nghiệm thu chất lượng trợ lý pháp lý** vì còn lỗi suy diễn, chọn nguồn, giữ điều kiện và xử lý phiên bản trong câu trả lời.

**Môi trường và dữ liệu**

GitHub `main` được xác nhận ở commit `b50154aecbb0d6782fe9ec8c22c4936ba8c3ba66`. Các thay đổi nghiệm thu hiện nằm trên nhánh `codex/gpu-hybrid-acceptance`, chưa push. Chạy ứng dụng tại <http://127.0.0.1:5173/vietlegal>, cấu hình `config.bge.yaml`.

- Snapshot: 70.428 bản ghi, 70.417 bản ghi searchable; SHA256 `045338cc6721ffe8e47db3921da5c531fb7deb073a3a7dacbeffcb7175cac41c`. Không nạp trùng các văn bản chính thức đã có trong snapshot. Có thêm 1.746 bản ghi phụ lục/biểu mẫu được quản lý riêng.
- Tái sử dụng `data/bge-m3-full-20261029`: 184.914 đoạn, 1.024 chiều. Kiểm tra manifest, model artifact, tokenizer, corpus fingerprint và SHA256 của `passages.jsonl`/`vectors.npy` đạt. Hash và mtime của cả hai tệp trước/sau nghiệm thu giống nhau; không chạy builder, không embedding lại.
- BGE-M3 `bge-m3:567m`, digest `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab`, khớp không gian vector của chỉ mục. Query embedding chạy CPU; chỉ mục đã được tạo trên GPU trước đó.
- MiniLM `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`, ONNX INT8 trên CPU, manifest và các tệp local được kiểm tra hash.
- Qwen `qwen2.5:7b` Q4_K_M, digest `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`, context thực tế 4.096. Trên RTX 3050 6 GB, mẫu `/api/ps` ghi khoảng 4,33 GB VRAM cho Qwen, BGE dùng 0 VRAM. Qwen có phần chạy CPU; không khẳng định toàn bộ model nằm trên GPU.
- PhoBERT classifier/reranker/NLI tắt vì chưa có checkpoint huấn luyện, kiểm chứng. Không bật đầu phân loại ngẫu nhiên. L2 ngữ nghĩa chưa bảo vệ được đầu ra.

Bằng chứng: `environment.json`, `serving_status.json`, `final_serving_status.json`, `summary.json`.

**Luồng thực tế đã kiểm tra**

Sửa cấu hình `accented_only: false` để câu không dấu cũng đi đầy đủ Hybrid. Trước thay đổi, chính sách riêng cho câu không dấu trả thẳng BM25 và bỏ qua BGE/RRF/MiniLM.

Thêm trace theo từng request, đo thời gian và lưu ID đầu ra thật của từng bước. Hai câu có dấu/không dấu trong `flow_0.json`, `flow_1.json` đều đi qua **BM25 → BGE-M3 → RRF → MiniLM → Qwen**, trả `answered`, mã nguồn qua L1, rerank có trạng thái `applied`.

Trong bộ 110 câu, 93 request đi đủ bốn bước truy xuất trên; 5 request tra mã án lệ chính xác dùng `exact_reference`; 12 câu ngoài phạm vi không truy xuất. Tra cứu chính xác được ghi đúng đường đi, không giả là Hybrid. Trường hợp bộ lọc rỗng vẫn gọi các bước nhưng không có kết quả, không gọi sinh trả lời thiếu nguồn.

**Kết quả bộ câu hỏi có sẵn**

Chạy qua HTTP thật và proxy Next.js đang phục vụ ứng dụng, không mở model process thứ hai. Tổng 110 câu: bộ chính 68, bổ sung 20 và bộ chẩn đoán cũ 22.

- Bộ chính: đúng điều tham chiếu trong top 5 **38/52 (73,1%)**; câu tự nhiên 30/38; câu không dấu/viết tắt 6/12; hai án lệ có nguồn kiểm chứng 2/2. MRR@5 = 0,5872. P50 7,32 giây, P95 theo runner 17,89 giây.
- Bộ bổ sung: **9/12 (75%)**, MRR@5 = 0,5722. P50 5,32 giây, P95 13,13 giây.
- Bộ chẩn đoán cũ: **13/16 (81,3%)**, MRR@5 = 0,6479. P50 7,95 giây, P95 15,70 giây.
- Gộp: **60/80 (75%)** câu có điều tham chiếu tìm đúng nguồn top 5. Đây là điểm truy xuất theo một nguồn tham chiếu đã chọn, không phải tỷ lệ câu trả lời pháp lý đúng; có thể tồn tại nguồn thay thế phù hợp.
- 12/12 câu ngoài phạm vi được từ chối và không nhận căn cứ. 11/11 kiểm soát thiếu nguồn trả `no_evidence`: 3 mã án lệ không có và 8 bộ lọc mã văn bản rỗng. Các ca này không chứng minh phát hiện được mọi câu thiếu căn cứ tự nhiên.
- Trạng thái tổng: 78 `answered`, 9 `citation_blocked`, 12 `out_of_scope`, 11 `no_evidence`. Khớp trạng thái mong đợi 98/106; bốn câu thiếu tình tiết không gán trạng thái mong đợi.
- 78 câu được hiển thị đều qua L1 về mã nguồn. **Không đồng nghĩa 78 câu đúng ngữ nghĩa.**
- Thời gian toàn bộ 110 request: trung vị **6,71 giây**, P95 nearest-rank **16,87 giây**, tối đa **27,63 giây**. Riêng 78 câu `answered`: trung vị **8,19 giây**, P95 **17,89 giây**. Đo nối tiếp, gồm toàn bộ HTTP/proxy/retrieval/generation, không phải kiểm thử tải đồng thời và không đo khởi động backend.

Giữ nguyên hash câu hỏi và manifest của bộ câu hỏi. Vì snapshot nhập từ máy khác khác hash corpus ban đầu, runner yêu cầu `--rebind-corpus` rõ ràng, kiểm tra từng ID tham chiếu, điều kiện eligible, hash nội dung, đoạn trích nguyên văn và support anchor trước khi chạy. Không sửa câu hỏi/đáp án để khớp kết quả; không tuyên bố toàn corpus tương đương. Bằng chứng nằm trong `suite_manifest.evaluation_corpus_binding` của từng kết quả.

Các bộ do AI soạn, chưa được chuyên gia pháp lý độc lập thẩm định; bộ cũ đã được sử dụng trước đây. Đây là chẩn đoán hệ thống, không phải legal gold độc lập. Không dùng những con số trên để chứng nhận hiệu lực pháp luật hiện hành.

**Lỗi cần sửa, kèm ca tái hiện**

1. **P1 — sai nội dung dù L1 đạt:** `enterprise-v1-067`, “Tôi có lấy lại được tiền đặt cọc không?”. Qwen nói nếu người đặt cọc từ chối hợp đồng thì bên nhận phải hoàn lại và trả thêm khoản tương đương. Đoạn E1 được cấp phân biệt hai bên theo hướng khác; E2 mà Qwen dẫn chỉ nói khoản tiền chưa xác định rõ là đặt cọc hay trả trước. Nguồn đã tìm được nhưng câu trả lời đảo vai trò và gắn sai đoạn hỗ trợ. Cần kiểm chứng nhận định–đoạn nguồn và hỏi tình tiết, không chỉ kiểm mã tồn tại.
2. **P1 — chưa xử lý phiên bản trong generation:** ba probe cùng Điều 9 Luật 67/2025/QH15, ngày 2025-06-30, 2026-07-23 và 2026-11-02 đều `answered`. Metadata nhận biết trước mốc hiệu lực chung/sau mốc rà soát, nhưng câu trả lời không nêu cảnh báo tương ứng. Generator hiện chỉ đưa tiêu đề + excerpt vào prompt, chưa đưa `as_of`, `legal_status`, `temporal_context`. Có thể giải thích một văn bản lịch sử, nhưng chưa thể coi đó là trả lời đã xác định luật áp dụng tại ngày của hồ sơ.
3. **P1 — thiếu tình tiết:** bốn câu về sa thải, thuế, đặt cọc, chấp thuận đầu tư cho ba câu `answered` và một câu bị chặn trích dẫn. Câu sa thải thêm ngoại lệ chưa được nguồn hỗ trợ; câu thuế hỏi thêm nhưng vẫn nêu khoảng phạt chưa đủ điều kiện. Cần bước hỏi bổ sung có cấu trúc và kiểm tra điều kiện/ngoại lệ.
4. **P1 — reranker làm mất nguồn:** có ca RRF xếp đúng nguồn thứ 1–3 rồi MiniLM đẩy xuống thứ 7–9. Ví dụ `enterprise-v1-005`: BM25 hạng 2, BGE hạng 2, RRF hạng 1, MiniLM hạng 9. Cần đánh giá pool ứng viên, cách chọn đoạn cho rerank và hợp điểm trên bộ mới độc lập. Chưa tự đổi ranking để tăng điểm bộ hiện tại.
5. **P2 — đoạn cấp cho LLM thiếu ý:** hai ca `enterprise-v1-040`, `followup-04` tìm đúng bản ghi nhưng excerpt không chứa support anchor. Giới hạn 1.000 ký tự và cách chọn đoạn có thể bỏ điều kiện/ngoại lệ. Cần chọn theo khoản/điểm và kiểm soát token context.
6. **P2 — chín đầu ra bị L1 chặn:** thiếu mã hoặc mã ngoài tập được cấp; tám ca lệch expected_status, một ca thiếu tình tiết không có expected_status. Giữ chốt chặn; không gắn nguồn giả để vượt kiểm tra. Ví dụ án lệ `enterprise-v1-052` dẫn E2 dù chỉ cấp E1.

Chi tiết có ID, câu trả lời và nguồn trong `issues.json`, `qa/*_evaluation.json`, `temporal_probes.json`. Các lỗi ngữ nghĩa trên được đối chiếu với đoạn nguồn đã cấp; chưa thực hiện chứng nhận pháp lý độc lập hay cập nhật nguồn sau 2026-10-28.

**Chức năng đọc/tra cứu trên cùng dữ liệu Hybrid**

Sáu nhóm kiểm tra API đều đạt, tổng **6.462 kiểm tra**:

- Thư viện/đọc văn bản: 203; mở đúng nguồn, đúng điều, nhận diện văn bản và hash nội dung.
- Lịch sử, đối chiếu thay đổi: 165.
- Chỉ dẫn sửa đổi: 5.390, gồm liên kết điều được tác động và xác minh đoạn nguồn.
- Hướng dẫn thi hành: 121, đối chiếu liên kết và các điều nguồn.
- MIX có kiểm soát: 72, gồm nhánh chuyển tiếp, ranh giới ngày, trường hợp không được hỗ trợ và bảo toàn bản gốc.
- Tìm trong văn bản: 511, có dấu/không dấu, đúng điều, lọc, liên kết đúng vị trí và kiểm tra đầu vào.

MIX hiện chỉ có phạm vi đã kiểm soát cho Điều 4/12/17/37 Nghị định 168/2025 và các tác động đã mô hình hóa từ 296/2026; chưa phải hợp nhất toàn bộ pháp luật. Ngày trước mốc nền/sau 2026-10-28 hoặc thiếu nhánh hồ sơ cần thiết bị chặn đúng thiết kế. Không chứng nhận tính áp dụng cho mọi hồ sơ.

Trình duyệt thực tế đã thử tìm “chi phi duoc tru”, mở đúng Điều 9 Luật 67/2025/QH15 và mở hướng dẫn song song; ảnh `ui-guidance.png`. UI MIX cũng chặn ngày mặc định sau mốc rà soát. Chưa hoàn tất thao tác chọn nhánh MIX dương trên trình duyệt vì công cụ trả `browser.user is unavailable` sau khi tiếp tục; không gán lỗi công cụ đó thành lỗi sản phẩm. Kiểm tra API MIX vẫn đạt đầy đủ.

**Mã và kiểm thử**

Thay đổi gồm cấu hình Hybrid cho câu không dấu, trace theo request, runner kiểm tra lại tham chiếu trên snapshot nhập, lưu câu trả lời/audit/trace/đoạn nguồn và tiến độ từng ca, cùng script gom các feature gate hiện có. Bộ unit test cuối cùng **366 passed, 1 cảnh báo deprecation Starlette/httpx**; compileall và `git diff --check` đạt. Bài chạy sandbox bị đứng lúc collection đã được dừng đúng tiến trình pytest và chạy lại ngoài sandbox; ứng dụng giữ hoạt động. Log cuối: `unit-tests.txt`.

Tái hiện từ thư mục dự án bằng PowerShell:

```powershell
.\.venv\Scripts\python.exe scripts/run_local.py --config config.bge.yaml --no-browser
.\.venv\Scripts\python.exe scripts/check_hybrid_features.py --base-url http://127.0.0.1:5173/backend-api --output reports/gpu_hybrid_repeat/features
.\.venv\Scripts\python.exe eval/run_http_regression.py --config config.bge.yaml --base-url http://127.0.0.1:5173/backend-api --output-dir reports/gpu_hybrid_repeat/qa --rebind-corpus
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
```

Chỉ chạy launcher nếu chưa có ứng dụng đang phục vụ; không mở thêm builder. Dùng thư mục kết quả mới để bảo toàn baseline. `summarize.py` chỉ tổng hợp bằng chứng đã lưu và kiểm tra lại hash chỉ mục, không gọi model hay sửa dữ liệu nguồn.

Ưu tiên tiếp theo: sửa grounding và hỏi bổ sung; đưa thông tin phiên bản có chứng cứ vào generation; cải thiện rerank/đoạn cấp cho LLM; sau đó chạy bộ chuyên gia độc lập và nghiệm thu lại. Chưa coi hệ thống là trợ lý pháp lý đã đạt chất lượng chỉ vì app hoạt động hoặc L1 qua.
