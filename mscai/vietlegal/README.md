# VietLegal — profile triển khai local trong mscai

**02/11/2026 — L2 đã bật thử nghiệm trên BGE + Qwen:** dùng NLI mDeBERTa đã huấn luyện sẵn, ONNX FP32 trên CPU; kiểm tra từng nhận định với đoạn được trích dẫn, giữ lại đầu ra chưa đủ hỗ trợ, cho phép tối đa một lần viết lại qua cả L1/L2. PhoBERT chưa có checkpoint và vẫn tắt. Điểm model chưa hiệu chỉnh thành xác suất đúng pháp lý. [Cách chạy L2 và giới hạn](docs/L2_RUNTIME.md), [nghiệm thu triển khai](reports/l2_20261102/ACCEPTANCE.md).

**02/11/2026 — không cần GPU/model:** bấm `Start-VietLegal-CPU.cmd` tại repository root, hoặc `Start-VietLegal.ps1 -Cpu`. Thêm tìm toàn văn theo cụm từ/mã điều, bộ lọc và đoạn khớp ngay trong màn hình tra cứu; có công cụ backup/restore/diff dữ liệu và thử khôi phục trên môi trường Python mới. [Hướng dẫn CPU](docs/CPU_PRODUCT_RELEASE.md).

**30/10/2026 — Reader và MIX thử nghiệm:** [màn hình đọc](docs/DOCUMENT_READER.md), [lịch sử/so sánh](docs/DOCUMENT_CHANGES.md), [chỉ dẫn thay đổi](docs/INLINE_INSTRUCTIONS.md), [hướng dẫn/đọc song song](docs/GUIDANCE_READER.md) và [MIX có kiểm soát](docs/CONTROLLED_MIX.md) cho 4 điều/5 thao tác trong nhóm Nghị định 168–296. 331 test, build production và 5.951 kiểm tra API đạt. Reader/MIX không cần GPU/model; profile local kiểm tra là `config.bm25.yaml`, giữ nguyên cấu hình BGE/Qwen. Chưa tự hợp nhất toàn corpus hoặc chứng nhận tính áp dụng.

Cập nhật 30/10/2026: đã triển khai BGE-M3 + BM25 + MiniLM reranker trên snapshot
nhập từ máy khác: **70.428 bản ghi**, **70.417 searchable**, **184.914 đoạn BGE**.
Qwen2.5-7B Q4_K_M sinh câu trả lời qua Ollama; PhoBERT/NLI chưa có checkpoint
huấn luyện nên vẫn tắt. Đã sửa chuẩn hóa trích dẫn `(E2)` / `(E1, E2)` thành
`[E2]` / `[E1] [E2]` trước L1; mã giả và câu trả lời không có nguồn vẫn bị chặn.
229 test đạt; câu hỏi thuế gây lỗi đã kiểm tra lại qua HTTP và SSE.
Hướng dẫn profile, dữ liệu cần chuyển và cách tái lập:
[BGE local](docs/BGE_LOCAL_PROFILE.md). Các số đo và đường dẫn phía dưới có cả
lịch sử của các đợt trước; cấu hình mặc định hiện là `config.yaml` dùng BGE-M3.

Cập nhật local 29/10/2026: `config.yaml` bật Ollama `qwen2.5:7b` Q4_K_M,
context 4.096 token, tối đa 768 token đầu ra, 1.000 ký tự mỗi đoạn bằng chứng.
CPU hybrid dùng Potion và MiniLM; GPU dành cho Qwen. Vector Nemotron gốc không
được dùng trong profile này. Đây là model gốc, chưa fine-tune pháp lý.
Khởi động Ollama với model đã cài trước khi chạy `Start-VietLegal.ps1`.
Để dùng chế độ trích đoạn hoặc chạy smoke không LLM, chọn `config.bm25.yaml`.
Kiểm thử LLM thật: `python scripts/smoke_ollama.py` khi ứng dụng đang chạy;
kết quả ghi ở `reports/ollama_smoke.json`. Kiểm tra mã trích dẫn L1 vẫn bật,
NLI chưa bật; kiểm thử này không xác nhận tính đúng đắn pháp lý.

Cập nhật 28/10/2026: [nghiệm thu triển khai dữ liệu ưu tiên 3](reports/PRIORITY3_ACCEPTANCE_20261028.md): 70.428 bản ghi chính, 70.417 tìm kiếm được, 39 bản công bố chính thức và 1.746 trích đoạn bổ sung tra riêng. Đã sửa ranh giới phụ lục, liên kết lời dẫn/thành phần hợp nhất, trích lịch sử từ ghi chú Pháp điển và thêm lựa chọn ưu tiên nguồn theo ngày. Mặc định giữ độ liên quan; mọi chế độ đều hiển thị đối chiếu ngày snapshot khi có cấu hình này. 210 kiểm thử đạt. Chưa hoàn tất chứng thực hiệu lực, độ đầy đủ pháp luật toàn corpus hoặc thẩm định độc lập.

Đã triển khai: ETL hai dataset, hybrid BM25 + dense CPU + MiniLM reranker và tra cứu chính xác mã án lệ, API/SSE, kiểm tra trích dẫn L1, giao diện Next.js `/vietlegal`. Nhánh Nemotron/Qdrant cũ còn bị chặn do thiếu provenance; PhoBERT/NLI chưa bật; Qwen gốc được bật local theo cập nhật trên, chưa huấn luyện. Các model CPU được dùng có sẵn, đã đo retrieval trên dữ liệu thử, chưa được kiểm định pháp lý độc lập.

## Chạy ngay trên máy hiện tại, không cần Docker

Terminal 1 (PowerShell):

```powershell
Set-Location F:\DAP\github-publish\mscai\vietlegal
F:\DAP\.venv-vietlegal\Scripts\python.exe -m uvicorn vietlegal.api:app --host 127.0.0.1 --port 8023
```

Terminal 2:

```powershell
Set-Location F:\DAP\github-publish\mscai\src\ui
$env:BACKEND_BASE_URL='http://127.0.0.1:8023'
$env:NEXT_TELEMETRY_DISABLED='1'
npm run dev
```

Mở http://localhost:5173/vietlegal. Health: http://127.0.0.1:8023/health.
Chế độ mặc định local tổng hợp câu trả lời qua Ollama rồi kiểm tra mã trích dẫn L1 và nội dung L2. Profile `config.bm25.yaml` chỉ hiển thị đoạn trích và không bật NLI. Thẻ nguồn giữ URL, record ID và offset excerpt. Giao diện nêu rõ trạng thái L2 của từng kết quả; lịch sử cũ cần chạy tra cứu lại.

## Dữ liệu thực tế và điều chỉnh runbook

- Pháp điển: 65.967 dòng documents; 65.997 dòng embeddings. Chủ đề **12** là Doanh nghiệp/hợp tác xã, **34** là Thương mại/đầu tư/chứng khoán. Chủ đề 13/14 trong runbook tương ứng Giáo dục/Giao thông ở bản dữ liệu này.
- Nhập toàn bộ **65.538 điều pháp điển có nội dung** và **1.844 bản án nguồn**, tổng 67.382 bản ghi dataset. ETL đọc vector theo batch, giữ nguyên hash văn bản và provenance; không bỏ chủ đề theo phạm vi demo cũ.
- Thêm **1.407 điều từ 12 văn bản nền Công báo**; danh mục `official/enterprise_sources.json`, manifest và SHA256 đi kèm JSONL. Đây là nội dung theo bản công bố, chưa xác minh toàn bộ sửa đổi/hiệu lực; Ở bản nhập ban đầu, DOCX chưa tách chú thích và phụ lục; release 28/10 bổ sung chúng vào chỉ mục riêng và sửa hai ranh giới điều bị dính phần đính kèm. Muốn nhập lại: cài extra `ingest`, chạy `python scripts/import_official_laws.py`.
- Hai trích đoạn án lệ chính thức giữ nguyên. Chín bản án gắn nhãn án lệ chưa xác minh vẫn bị chặn.
- Tổng runtime **70.428 bản ghi**, **70.417 đủ điều kiện tìm kiếm**. Tổng 3.042 điều chính thức đang dùng/39 công bố; thêm 1.746 trích đoạn phụ lục, biểu mẫu, chú thích và phần dẫn tra riêng. Chỉ mục CPU 196.152 đoạn, 73 vector của bản nhập lỗi được giữ để kiểm toán và bị chặn tìm kiếm. Xem báo cáo nghiệm thu để biết phạm vi đối chiếu, kết quả hồi quy và các việc pháp lý còn mở.
- Model dataset: `nvidia/Nemotron-3-Embed-8B-BF16`, 4096 chiều. Thiếu revision nguồn và chưa có đo tương thích query trên CPU. Điều này chặn nhánh Nemotron cũ; chỉ mục CPU 256-D mới độc lập và đã được kiểm tra.

## Các lệnh có thể lặp lại

Từ thư mục profile, dùng Python của môi trường đã cài hoặc `.venv` riêng tạo bởi `setup.ps1`:

```powershell
# Giữ corpus hiện có nếu đã hợp lệ; tạo corpus mới khi chưa có:
python scripts/prepare_corpus.py --dataset-root F:\DAP
# Để thử nhập lại, chọn một thư mục mới, không ghi đè corpus đang phục vụ:
python scripts/prepare_corpus.py --dataset-root F:\DAP --output data/candidate-moi
# Chọn một thư mục mới, không ghi đè chỉ mục đã có:
python scripts/build_vector_index.py --output data/qdrant-new
# Sau đó cập nhật retrieval.dense.path trong config.yaml.
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
python -m pytest -q -p no:cacheprovider
python scripts/smoke_runtime.py
python eval/run_retrieval_eval.py --questions eval/pilot_30_questions.v4.draft.jsonl --allow-unreviewed --output reports/R1_pilot_v4_official44_67_diagnostic.json
```

`eval/pilot_30_questions.v4.draft.jsonl` có 30 câu nháp, trong đó 25 câu có ID nguồn. `eval/heldout_15_questions.v3.draft.jsonl` có 15 câu nháp tách biệt, trong đó 13 câu có ID nguồn. Cả hai đều do AI soạn từ corpus, `reviewed=false`; điểm đo chỉ phục vụ chẩn đoán kỹ thuật, chưa phải benchmark pháp lý hoặc held-out gold.

## PostgreSQL / Docker (chưa xác minh chạy trên máy này)

Docker Desktop đã báo lỗi khởi tạo Inference manager khi thử mở; không reset Docker để chạy dự án. Baseline dùng snapshot JSONL/parquet đã xử lý nên vẫn chạy trực tiếp.

Khi Docker được sửa và người dùng muốn chạy container:

```powershell
Copy-Item .env.example .env
# Đặt POSTGRES_PASSWORD trong .env.
docker compose up -d postgres
$env:VIETLEGAL_DATABASE_URL='postgresql://vietlegal:YOUR_PASSWORD@localhost:25432/vietlegal'
python scripts/load_postgres.py
docker compose up --build backend ui
```

Loader dùng transaction + upsert theo ID TEXT trong database riêng `vietlegal`; không sửa schema BIGINT của mscai cũ. Runtime hiện đọc snapshot đã xuất, **chưa đọc trực tiếp PostgreSQL**. Compose chưa có bước tự động ETL/load DB; phải chạy lệnh trên. Cổng đóng gói máy sạch của Tuần 6 chưa hoàn thành.

## Bật model sau khi đáp ứng cổng kiểm chứng

1. Cài dependencies `models` từ pyproject và Unsloth trong môi trường CUDA hỗ trợ riêng cho QLoRA; chưa kiểm thử training dependencies trên máy hiện tại.
2. Đặt checkpoint đã tải/kiểm tra vào `models/`. Runtime dùng `local_files_only=True`, không tự tải khi có câu hỏi.
3. Xác minh revision embedding gốc, ghi vào corpus manifest, chuẩn bị tối thiểu 5 cặp positive/negative đã review. Chạy `scripts/check_embedding_compatibility.py --model models/nemotron_embed --revision VERIFIED_COMMIT --pairs review/embedding_pairs.jsonl`. Không tự suy ra revision từ model ID.
4. Khi báo cáo passed, đồng bộ query prefix trong corpus manifest và cấu hình `retrieval.mode: hybrid`. Kết quả cosine/latency CPU phải được xem xét trước khi dùng.
5. Sinh các tập raw bằng `data_prep/generate.py` **chỉ ở pha offline** với API key qua biến môi trường. Script không tự chạy. Nó tạo đề xuất; chưa thay thế đầy đủ prompt/quota trap của runbook. Review theo `review/review_checklist.md`.
6. `training/train_phobert.py` hỗ trợ classifier/reranker/NLI; `training/train_qwen.py` tạo QLoRA adapter. Dữ liệu bắt buộc có split train/validation/test, reviewer và cờ reviewed. Pilot/held-out truyền qua `--reserved`, không dùng làm validation train.
7. Export GGUF/merge adapter, đo VRAM và nạp Ollama là các bước **chưa triển khai/chưa chạy**. Sau khi Ollama sẵn sàng, chuyển `generation.mode: ollama`; bật các model PhoBERT từng phần qua config.

## Giới hạn hiện tại

Classifier rule-based chỉ nhận một tập từ khóa; có thể từ chối nhầm câu trong phạm vi. BM25 regex có thể trả tài liệu liên quan yếu; cần benchmark và so sánh underthesea/dense/reranker. L1 chỉ kiểm tra mã trích dẫn tồn tại, không kiểm tra ý nghĩa. L2 ONNX đang chạy thử nghiệm theo `policy: enforce`: chưa xác nhận được thì giữ lại câu trả lời, vẫn hiển thị nguồn. Các cấu hình NLI cũ không khai báo policy vẫn là advisory. Model có thể bỏ sót hoặc chặn nhầm; chưa được chuyên gia pháp lý kiểm chứng độc lập. Excerpt dài có thể bỏ ngữ cảnh pháp lý; phải mở toàn văn nguồn.

GraphRAG, multi-hop và self-correction chưa bật: đây là hướng phát triển từ PDF, không thuộc baseline kiến trúc runbook đang kiểm chứng.

Không có upload dữ liệu/model hoặc gọi API sinh dữ liệu nào được thực hiện trong lần triển khai này. Chưa có train weights, benchmark held-out, ablation, video demo hoặc phát hành HuggingFace.

## Đánh giá tìm kiếm corpus mở rộng

[Báo cáo 68 tình huống](reports/ENTERPRISE_EVALUATION_V2.md) đo cả tìm kiếm trực tiếp và luồng nhận diện/lọc/trích nguồn thực tế. Pipeline tìm được điều tham chiếu ở 29/52 câu (55,8%); không dấu/viết tắt 3/12. Đây là kiểm tra nguồn do AI thực hiện, chưa là độ chính xác pháp lý. Xem [hồ sơ đối chiếu nguồn](eval/ENTERPRISE_SOURCE_REVIEW_V2.md).

```powershell
.venv/Scripts/python.exe eval/run_enterprise_evaluation.py
```

Bộ v2 được khóa trước khi đo; trình chạy từ chối tệp câu hỏi/corpus/nguồn bị thay đổi. V1 bị loại trước đánh giá do lỗi neo nhãn, lưu để truy vết. Muốn thay nhãn cần tạo phiên bản mới. Bộ v2 đã công khai để phân tích lỗi, không được coi là held-out độc lập khi dùng sửa thuật toán.

## Tìm kiếm tiếng Việt đã cập nhật

Mặc định `retrieval.tokenizer: vietnamese`: giữ nhánh có dấu và thêm nhánh bỏ dấu cho truy vấn không dấu; mở rộng BHXH/PCCC và các viết tắt thông dụng. Không đổi nguyên văn bản nguồn. Không tải/chạy model mới.

[Kết quả trước/sau](reports/VIETNAMESE_RETRIEVAL_IMPROVEMENT.md): điều tham chiếu trong top 5 tăng 29/52 → 36/52; không dấu/viết tắt 3/12 → 9/12. Bộ bổ sung 6/12 → 11/12. Đây là bộ hồi quy đã dùng phân tích, không phải điểm đúng pháp luật hoặc held-out độc lập. Có 134 kiểm thử kỹ thuật đạt.

Kết quả gốc được giữ nguyên; chọn tên đầu ra mới khi đo lại để tránh ghi đè baseline. Phần cải thiện này chưa bật dense/hybrid, reranker hoặc model sinh.

## Ưu tiên 2 — hybrid và reranker trên CPU

Mặc định hiện dùng `cpu_hybrid`: BM25 + chỉ mục Potion multilingual 256-D riêng + RRF10 + MiniLM INT8 xét lại 16 ứng viên. Truy vấn không dấu ưu tiên nhánh BM25 đã chuẩn hóa. Không tải/chạy Qwen hoặc huấn luyện.

[Kết quả và giới hạn](reports/PRIORITY2_CPU_RETRIEVAL.md): bộ chính 36/52 → 41/52, bổ sung 11/12 → 12/12; fresh 12/16 giữ nguyên, MRR 0,591 → 0,672. Các bộ do AI soạn/đối chiếu, không phải gold pháp lý độc lập. Xây index một lần khoảng 467 giây trên máy hiện tại; runtime không gọi mạng.

Setup đọc cấu hình để cài extra `cpu-retrieval` và chuẩn bị model/chỉ mục. Nếu muốn giữ BM25 không cần model, chọn `config.bm25.yaml` qua `Start-VietLegal.ps1 -Config`. Model và index không nằm trong Git, được tải/xây lúc cài đặt; dữ liệu gốc và chỉ mục cũ được giữ nguyên.
