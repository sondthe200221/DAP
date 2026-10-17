# VietLegal — profile triển khai local trong mscai

Baseline đã triển khai: ETL hai dataset, BM25 + tra cứu chính xác mã án lệ, API/SSE, kiểm tra trích dẫn L1, giao diện Next.js `/vietlegal`. Có mã tích hợp Qdrant/dense, PhoBERT classifier/reranker/NLI, Ollama Qwen và các script chuẩn bị/train dữ liệu, nhưng **chưa huấn luyện hoặc xác minh chất lượng các model này**.

## Chạy ngay trên máy hiện tại, không cần Docker

Terminal 1 (PowerShell):

```powershell
Set-Location F:\DAP\r2ai-stage-1\mscai\vietlegal
F:\DAP\.venv-vietlegal\Scripts\python.exe -m uvicorn vietlegal.api:app --host 127.0.0.1 --port 8023
```

Terminal 2:

```powershell
Set-Location F:\DAP\r2ai-stage-1\mscai\src\ui
$env:BACKEND_BASE_URL='http://127.0.0.1:8023'
$env:NEXT_TELEMETRY_DISABLED='1'
npm run dev
```

Mở http://localhost:5173/vietlegal. Health: http://127.0.0.1:8023/health.
Chế độ mặc định hiển thị nguyên văn đoạn trích; chưa sinh kết luận pháp lý. Thẻ nguồn giữ URL, record ID và offset excerpt. NLI hiển thị trạng thái chưa bật thay vì điểm tin cậy giả.

## Dữ liệu thực tế và điều chỉnh runbook

- Pháp điển: 65.967 dòng documents; 65.997 dòng embeddings. Chủ đề **12** là Doanh nghiệp/hợp tác xã, **34** là Thương mại/đầu tư/chứng khoán. Chủ đề 13/14 trong runbook tương ứng Giáo dục/Giao thông ở bản dữ liệu này.
- Lọc 6.249 điều; nhận 6.212, cách ly 37 dòng có embedding mâu thuẫn. Không đoán vector để ghép.
- Án lệ/bản án: 1.844 dòng; nhận 111 dòng (102 Commercial không gắn nhãn án lệ, 9 dòng is_precedent).
- 9 dòng is_precedent có 8 số án lệ khác nhau (67/2023/AL lặp). Nhãn 44/2021/AL cần đối chiếu với nội dung quyết định nguồn. Chưa xác thực nhãn pháp lý.
- Tổng runtime: **6.323 bản ghi**. Vector float64 nguyên gốc nằm trong parquet đã lọc và loader PostgreSQL; Qdrant dùng biểu diễn vector phục vụ tìm kiếm của thư viện, không là bản sao lưu số học thay thế parquet.
- Model dataset: `nvidia/Nemotron-3-Embed-8B-BF16`, 4096 chiều. Thiếu revision nguồn và chưa có đo tương thích query trên CPU. Dense bị chặn dù chỉ mục đã xây.

## Các lệnh có thể lặp lại

Từ thư mục profile, dùng Python của môi trường đã cài hoặc `.venv` riêng tạo bởi `setup.ps1`:

```powershell
# Đọc toàn bộ shard, tạo lại output tự động (không sửa dataset nguồn):
python scripts/etl_vietlegal.py --dataset-root F:\DAP
# Chọn một thư mục mới, không ghi đè chỉ mục đã có:
python scripts/build_vector_index.py --output data/qdrant-new
# Sau đó cập nhật retrieval.dense.path trong config.yaml.
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
python -m pytest -q -p no:cacheprovider
python scripts/smoke_runtime.py
python eval/run_retrieval_eval.py --questions eval/pilot_30_questions.draft.jsonl --allow-unreviewed --output reports/R1_diagnostic_bm25.json
```

`eval/pilot_30_questions.draft.jsonl` là 30 **câu nháp**, 26 câu tra cứu dựa trên tiêu đề/ID và 4 câu ngoài phạm vi. Điểm của nó chỉ là smoke test kỹ thuật, không thay thế benchmark câu hỏi tự nhiên đã thẩm định. Chưa tạo held-out để tránh giả mạo bộ kiểm định độc lập.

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

Classifier rule-based chỉ nhận một tập từ khóa; có thể từ chối nhầm câu trong phạm vi. BM25 regex có thể trả tài liệu liên quan yếu; cần benchmark và so sánh underthesea/dense/reranker. L1 chỉ kiểm tra mã trích dẫn tồn tại, không kiểm tra ý nghĩa. NLI nếu bật chỉ cảnh báo theo thiết kế cầu chì. Excerpt dài có thể bỏ ngữ cảnh pháp lý; phải mở toàn văn nguồn.

GraphRAG, multi-hop và self-correction chưa bật: đây là hướng phát triển từ PDF, không thuộc baseline kiến trúc runbook đang kiểm chứng.

Không có upload dữ liệu/model hoặc gọi API sinh dữ liệu nào được thực hiện trong lần triển khai này. Chưa có train weights, benchmark held-out, ablation, video demo hoặc phát hành HuggingFace.
