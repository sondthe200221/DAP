# VietLegal — Runbook Triển Khai Theo Ngày (Lộ trình 1, 6 tuần)

> Tài liệu này triển khai chi tiết bản kế hoạch gốc (`VietLegal-Lo-Trinh-1-Do-An-6-Tuan.md`) thành các bước làm theo ngày, mỗi bước ghi rõ: làm gì, bằng công cụ/lệnh/thư viện nào, output cụ thể là file/bảng/số gì, và điều kiện để coi là xong trước khi sang bước kế. Không đổi kiến trúc đã chốt (PhoBERT + Qwen-7B, 2 pha air-gapped/data-prep, cơ chế cầu chì) — chỉ chia nhỏ thành việc làm hằng ngày và bổ sung 3 điều chỉnh đã thống nhất: (a) thẩm định dữ liệu NLI có trọng số theo rủi ro thay vì lấy mẫu đều, (b) đổ bóng kỹ hơn cho các case bẫy pháp lý (Điều 301, Án lệ 44/2021/AL), (c) **dùng dense retrieval (Nemotron embedding, tái dùng vector có sẵn trong parquet) kết hợp BM25 theo kiểu hybrid, thay vì chỉ BM25-only.**

> **Ràng buộc VRAM quan trọng với (c):** model embedding Nemotron 4096-D thường build trên nền ~7B tham số — ngang cỡ Qwen2.5-7B — nên **không thể nạp đồng thời lên GPU cùng Qwen-7B + PhoBERT** trong ngân sách 16GB (xem bảng VRAM đã gần đầy ở Tuần 3-4). Giải pháp: **embedding tại thời điểm truy vấn (query-time) chạy trên CPU** — chỉ cần encode 1 câu hỏi/request (không phải batch cả corpus, việc đó đã làm offline), độ trễ thêm chấp nhận được cho demo. Việc encode toàn bộ corpus (offline, một lần) có thể chạy trên GPU bình thường vì không tranh chấp VRAM với Qwen-7B lúc đó (Qwen-7B chưa cần chạy khi đang build index).

---

## Tuần 1 — ETL dữ liệu & nạp PostgreSQL

**Mục tiêu cuối tuần:** PostgreSQL có bảng `legal_knowledge_records` đầy đủ, sạch; 30 câu hỏi pilot có đáp án chuẩn.

| Ngày | Việc cụ thể | Công cụ/lệnh | Output | Điều kiện qua |
|---|---|---|---|---|
| **1** | Cài môi trường: Python 3.10+, `uv`/`venv`, PostgreSQL 15+ local, Docker nếu dùng container. Clone/khởi động `mscai`, chạy thử backend+UI mặc định | `uv sync` hoặc `pip install -r requirements.txt`; `docker compose up -d postgres` nếu dùng container | Log khởi động thành công (hoặc danh sách lỗi cụ thể) | Backend trả lời được `/health`, Postgres `psql -c "\dt"` thấy schema mặc định |
| **2** | Đọc cấu trúc 2 file parquet (`phapdien`, `anle`) bằng `pandas`/`pyarrow`; liệt kê cột thật, kiểu dữ liệu, số dòng, giá trị null. **Đồng thời kiểm tra cột vector Nemotron 4096-D**: xác nhận dimension thật, có metadata ghi rõ model/revision/checkpoint đã dùng để sinh vector hay không (ví dụ `nvidia/NV-Embed-v2`), có task prompt/instruction prefix đặc thù không (nhiều model Nemotron yêu cầu prefix riêng cho query vs passage) | `python -c "import pandas as pd; df=pd.read_parquet(...); print(df.dtypes, df.shape, df.isna().sum())"`; kiểm tra `df['embedding'].iloc[0].shape` | File `data_profile_phapdien.txt`, `data_profile_anle.txt`; file `embedding_metadata_check.md` ghi rõ model/revision/prefix tìm được (hoặc ghi rõ "không rõ" nếu thiếu) | Biết chính xác tên cột thật; **nếu không xác định được chính xác checkpoint/revision đã sinh vector, đây là rủi ro chặn (blocker) cho bước dense retrieval — phải quyết định sớm: tìm lại nguồn/tài liệu đi kèm dataset, hoặc chấp nhận rủi ro và tự kiểm chứng bằng cách so sánh cosine similarity thủ công ở bước sau |
| **3** | Lọc Chủ đề 13 (Doanh nghiệp) + 14 (Thương mại) từ `phapdien`; lọc 9 Án lệ `is_precedent=True` + bản án `Kinh doanh thương mại` từ `anle`. Viết script lọc, lưu ra parquet con | `pandas.DataFrame.query()`/`.loc[]`, lưu `to_parquet()` | `phapdien_filtered.parquet`, `anle_filtered.parquet` | Đếm số dòng mỗi tập; xác nhận đúng 9 án lệ bằng cách in `precedent_number` |
| **4** | Viết `scripts/etl_vietlegal.py`: map cột parquet → 8 trường mscai (`id, law_id, law_name, doc_type, article, article_title, content, author`); xử lý trùng/rỗng; tạo `id` ổn định bằng hash nội dung (không dùng index ngẫu nhiên) | `hashlib.sha256(content.encode()).hexdigest()[:16]` làm `id` | `scripts/etl_vietlegal.py` hoàn chỉnh | Script chạy không lỗi trên 2 tập đã lọc, in ra số dòng map thành công/thất bại |
| **5** | Chạy `load_postgres.py` nạp vào bảng `legal_knowledge_records` (bao gồm cả cột vector Nemotron, giữ nguyên không đổi); viết 30 câu hỏi pilot (phủ cả Doanh nghiệp/Thương mại/Án lệ/Ngoài-phạm-vi) kèm đáp án chuẩn (câu trả lời + mã điều luật đúng); viết báo cáo R0 | `python scripts/load_postgres.py`; `psql -c "SELECT count(*) FROM legal_knowledge_records"` | Bảng Postgres đầy đủ (kèm vector); file `eval/pilot_30_questions.jsonl`; `reports/R0_census.md` | 100% bản ghi có `id` hợp lệ, `content` không rỗng; 9 án lệ đúng nhãn; mọi bản ghi có vector hợp lệ (đúng 4096 chiều, không null); 30 câu pilot trỏ đúng vào bản ghi đã nạp (không soạn trước khi biết dữ liệu thật) |

---

## Tuần 2 — Hybrid retrieval (BM25 + dense Nemotron) & sinh dữ liệu tổng hợp

**Mục tiêu cuối tuần:** Có baseline Recall@5 đo được cho cả BM25 và hybrid; 4 bộ dataset JSONL đã sinh và thẩm định xong.

| Ngày | Việc cụ thể | Công cụ/lệnh | Output | Điều kiện qua |
|---|---|---|---|---|
| **1 (sáng)** | **Smoke test embedding model query-time trên CPU trước khi làm gì khác** (xem ràng buộc VRAM ở đầu tài liệu): nạp model Nemotron/NV-Embed đã xác định ở Tuần 1 bằng `sentence-transformers`/`transformers` trên CPU, encode thử 5-10 câu hỏi pilot, đo thời gian; so sánh cosine similarity giữa vector câu hỏi vừa encode với vector đã có sẵn trong parquet cho văn bản liên quan — xác nhận **cùng không gian vector** (không chỉ cùng dimension) trước khi tin tưởng | `from sentence_transformers import SentenceTransformer; model.encode(query, device="cpu")`; `from sklearn.metrics.pairwise import cosine_similarity` | `reports/embedding_compat_check.md`: thời gian encode trên CPU, bảng cosine similarity cho vài cặp query-passage đã biết đúng/sai | Thời gian encode CPU chấp nhận được cho demo (ví dụ dưới vài giây/câu); cosine similarity cho cặp đúng rõ ràng cao hơn cặp sai — nếu không phân biệt được, nghĩa là embedding không cùng không gian vector, phải dừng lại xử lý (tìm đúng checkpoint, hoặc chuyển sang Phương án B re-embed) trước khi đi tiếp |
| **1 (chiều)** | Cấu hình `mscai`: bật `embeddings.model` trỏ đúng checkpoint Nemotron, `vector_store.mode: hybrid` (BM25 + dense, kết hợp bằng RRF nếu `mscai` có sẵn cơ chế này); tích hợp tokenizer `underthesea` cho nhánh BM25; tắt `hyde`, `llm_filter`, `competition` | Sửa `config.yaml` (xem bản cập nhật ở mục 5) | `config.yaml` cập nhật | Khởi động lại backend, gọi thử 1 câu hỏi, thấy cả hai nhánh BM25 và dense trả về kết quả (log retrieval riêng từng nhánh) |
| **2** | Build vector index (Chroma/Qdrant tùy `mscai` hỗ trợ) từ cột vector Nemotron có sẵn trong Postgres — **không encode lại corpus, chỉ load vector đã có**; ghi manifest (model/revision, dimension, số lượng, thời điểm build). Chạy 30 câu pilot qua 3 cấu hình: BM25-only, dense-only, hybrid (RRF); đo Recall@5/MRR | Script `scripts/build_vector_index.py`; script `eval/run_retrieval_eval.py` tự viết, so khớp `article_id` trả về với ground truth, chạy lặp lại 3 lần với config khác nhau | Vector store (Chroma/Qdrant) + `index_manifest.json`; `reports/R1_retrieval_baseline.md` kèm bảng so sánh Recall@5/MRR giữa 3 cấu hình | Số lượng vector trong index khớp số dòng Postgres; có số đo thật cho cả 3 cấu hình (không phải mục tiêu thiết kế); chọn cấu hình tốt nhất làm mặc định cho các tuần sau, ghi rõ lý do chọn (nếu hybrid không hơn BM25-only đáng kể, có thể giữ BM25-only và ghi rõ dense không mang lại lợi ích đo được — đây là kết quả hợp lệ, không phải thất bại) |
| **3** | Viết prompt + script gọi Claude/GPT-4o sinh **Dataset 1 (SFT ChatML, 200 mẫu)** và **Dataset 2 (Scope Classification, 300 câu)**. Dùng đúng mẫu prompt đã có trong tài liệu gốc (mục 4.2), cố định thêm 3 kịch bản: đủ căn cứ / thiếu dữ kiện / ngoài phạm vi | Script `data_prep/gen_sft_dataset.py`, `data_prep/gen_classifier_dataset.py` gọi API qua `.env` chứa key, **chỉ chạy ở pha offline, không chạm runtime** | `datasets/sft_chatml_raw.jsonl`, `datasets/classifier_raw.jsonl` | Đếm đúng số mẫu sinh ra; kiểm tra nhanh 5-10 mẫu đầu đúng định dạng JSON |
| **4** | Sinh **Dataset 3 (Reranking pairs, 400 cặp)** và **Dataset 4 (NLI entailment, 300 cặp)**, trong đó Dataset 4 bắt buộc có nhóm con "bẫy pháp lý đã biết" (Điều 301, Án lệ 44/2021/AL, các điều khoản hay bị suy diễn sai) tách riêng ra để thẩm định kỹ hơn ở bước sau | Script `data_prep/gen_reranker_dataset.py`, `data_prep/gen_nli_dataset.py`; gắn tag `is_known_trap: true/false` vào từng mẫu NLI | `datasets/reranker_raw.jsonl`, `datasets/nli_raw.jsonl` (có trường `is_known_trap`) | Đếm được bao nhiêu mẫu NLI thuộc nhóm trap đã biết (mục tiêu tối thiểu vài chục mẫu bao phủ các bẫy đã xác định) |
| **5** | **Thẩm định có trọng số** (khác bản gốc — đây là điều chỉnh đã thống nhất): thẩm định **100%** mẫu có `is_known_trap: true` và mọi mẫu SFT liên quan tới Điều 301/Án lệ 44; lấy mẫu ngẫu nhiên ~15% cho phần còn lại của cả 4 tập. Loại bỏ mẫu sai, ghi log lý do loại | Đọc thủ công theo checklist `review/review_checklist.md` (tự soạn: đúng luật, đúng mã trích dẫn, đúng nhãn 0/1 hoặc entailment/contradiction) | `datasets/*_reviewed.jsonl` (bản đã lọc); `reports/R1_dataset_card.md` ghi rõ: tổng mẫu, số bị loại, tỷ lệ thẩm định theo từng nhóm | Không mẫu nào thuộc nhóm trap còn sai sau thẩm định; dataset card ghi rõ ràng buộc giữa dev/held-out — **không để 30 câu pilot hoặc phần dành held-out lọt vào dataset train** |

---

## Tuần 3 — Huấn luyện toàn bộ model trên GPU local

**Mục tiêu cuối tuần:** 4 checkpoint (Classifier, Reranker, NLI, Qwen-7B adapter) train xong, đo VRAM/loss thật.

| Ngày | Việc cụ thể | Công cụ/lệnh | Output | Điều kiện qua |
|---|---|---|---|---|
| **1** | Train PhoBERT Scope Classifier: `vinai/phobert-base-v2` + `transformers.Trainer`, 4 nhãn, input là `datasets/classifier_raw_reviewed.jsonl` | `AutoModelForSequenceClassification.from_pretrained("vinai/phobert-base-v2", num_labels=4)`; `Trainer.train()` | `models/phobert_classifier/` (checkpoint) | F1 trên validation split (tách 15-20% từ chính tập train, không phải pilot) đạt mức chấp nhận được; log loss curve lưu lại |
| **2** | Train PhoBERT Cross-Encoder Reranker trên `datasets/reranker_raw_reviewed.jsonl` (cặp query-doc, nhãn 0/1, có hard negatives) | `AutoModelForSequenceClassification.from_pretrained("vinai/phobert-base-v2", num_labels=1)` kiểu regression/score, hoặc `sentence-transformers.CrossEncoder` | `models/phobert_reranker/` | Đo thử trên vài câu pilot: điểm số cho đúng đoạn liên quan cao hơn đoạn không liên quan |
| **3** | Train PhoBERT NLI Auditor trên `datasets/nli_raw_reviewed.jsonl` (premise=evidence, hypothesis=claim, nhãn entailment/contradiction/neutral) | `AutoModelForSequenceClassification` 3 lớp, hoặc fine-tune tiếp từ checkpoint ViNLI công khai nếu có sẵn (ưu tiên vì gần domain hơn train từ đầu) | `models/phobert_nli/` | Kiểm tra riêng độ chính xác trên nhóm `is_known_trap` tách từ hôm Tuần 2 (không cho vào train) — đây là test case quan trọng nhất của cả model này |
| **4** | Train Qwen2.5-7B-Instruct bằng Unsloth + QLoRA 4-bit trên `datasets/sft_chatml_raw_reviewed.jsonl` (200 mẫu); batch_size=2, grad_accum=4, seq_length=2048 | `unsloth.FastLanguageModel`, `trl.SFTTrainer` | `models/qwen_adapter/` (LoRA adapter) | Train chạy hết không OOM; đo peak VRAM thật, ghi vào báo cáo — đối chiếu với con số dự kiến ~9GB |
| **5** | Merge adapter, export GGUF `Q8_0`, nạp vào Ollama; chạy thử 5-10 câu evidence-based, kiểm tra format trích dẫn `[Ex]` đúng; viết báo cáo R2 tổng hợp cả 4 model GPU + embedding CPU (VRAM, loss, F1, thời gian train thật) | `unsloth`/`llama.cpp` convert script; `ollama create qwen2.5-vietlegal-7b-q8_0 -f Modelfile` | File GGUF; `reports/R2_training_logs.md` | **4 model trên GPU** (Qwen-7B + 3 PhoBERT) load được cùng lúc trong 16GB (đo VRAM tổng thật); **embedding Nemotron chạy riêng trên CPU**, không tính vào ngân sách VRAM — xác nhận cả hai tiến trình (GPU + CPU) chạy đồng thời không xung đột tài nguyên khi test full pipeline |

---

## Tuần 4 — Ghép pipeline full-stack với cơ chế cầu chì

**Mục tiêu cuối tuần:** Backend chạy hết pipeline 6 bước, mọi fallback hoạt động đúng.

| Ngày | Việc cụ thể | Công cụ/lệnh | Output | Điều kiện qua |
|---|---|---|---|---|
| **1** | Tích hợp PhoBERT Classifier vào backend: endpoint nội bộ hoặc load trực tiếp trong process FastAPI; cài `confidence_threshold: 0.6` + fallback rule-based (viết danh sách từ khóa cho 4 nhãn). **Đồng thời tích hợp bước query embedding (CPU) vào đầu pipeline retrieval**, chạy song song/trước BM25, gộp kết quả bằng RRF theo cấu hình đã chọn ở Tuần 2 | Module mới `src/classifier/scope_classifier.py`; module `src/retrieval/dense_retriever.py` (encode CPU + query vector store) | Code tích hợp xong | Test 10 câu rõ ràng (nằm trong scope) + 10 câu rõ ràng ngoài scope, confidence đúng hướng; thử ép confidence thấp để kiểm tra fallback có kích hoạt; đo thời gian cộng thêm do bước embedding CPU, xác nhận không làm chậm đáng kể trải nghiệm demo |
| **2** | Tích hợp PhoBERT Reranker với feature flag `reranker.enabled`; test cả hai nhánh (bật/tắt) cho ra kết quả khác nhau đúng như thiết kế | Module `src/reranker/phobert_reranker.py` | Code tích hợp xong | So sánh thủ công Top-5 khi bật vs tắt reranker trên 3-5 câu, xác nhận thứ tự đổi đúng logic |
| **3** | Tích hợp L1 Regex Citation Resolver: viết hàm quét toàn bộ mã `[Ex]` trong câu trả lời, đối chiếu với `evidence_ids` đã cấp cho đúng request; test case cố ý chèn mã giả | Module `src/audit/l1_citation_resolver.py`, dùng `re.findall(r"\[E\d+\]", answer)` | Code + test suite `tests/test_l1_citation.py` | 100% test case có mã giả bị chặn; 100% test case mã đúng được pass |
| **4** | Tích hợp L2 PhoBERT NLI: chạy inference trên từng claim trong câu trả lời đối chiếu với evidence tương ứng, xuất confidence score hiển thị UI (không chặn cứng theo đúng thiết kế cầu chì); đo thời gian xử lý thực tế toàn pipeline | Module `src/audit/l2_nli_auditor.py` | Code + `reports/R3_latency_profile.md` | Đo latency thật từng bước (không dùng số ước lượng ở bảng mục 1 của bản gốc nữa); tổng thời gian end-to-end chấp nhận được cho demo |
| **5** | Viết test suite đầy đủ cho mọi case fallback: classifier confidence thấp, reranker tắt, L1 fail, L2 cảnh báo; chạy toàn bộ, sửa lỗi phát sinh | `pytest tests/` | `tests/` đầy đủ; `reports/R3_full_pipeline.md` | Mọi test case fallback chạy đúng kịch bản thiết kế, không có exception không xử lý |

---

## Tuần 5 — UI, đánh giá đối chứng (ablation)

**Mục tiêu cuối tuần:** UI hoàn chỉnh; có số liệu ablation thật trên held-out.

| Ngày | Việc cụ thể | Công cụ/lệnh | Output | Điều kiện qua |
|---|---|---|---|---|
| **1-2** | Hoàn thiện Next.js UI: hiển thị thẻ nguồn trích dẫn, điểm tin cậy NLI, trạng thái "ngoài phạm vi"/"không tìm thấy căn cứ" rõ ràng; SSE stream tiến độ | Next.js hiện có trong `mscai`, chỉnh component hiển thị | UI chạy local hoàn chỉnh | Test thủ công đủ 4 trạng thái: trả lời có nguồn / ngoài scope / không tìm thấy / citation sai bị chặn |
| **3** | Soạn 15 câu held-out (tách biệt hoàn toàn khỏi 30 câu pilot dùng để đo Recall Tuần 2) nếu chưa tách sẵn từ đầu; **khóa, không ai chạm vào cho tới khi chạy benchmark chính thức** | File `eval/holdout_15_questions.jsonl` | File khóa (ghi hash để tự kiểm tra không bị sửa) | Xác nhận không trùng lặp với 30 câu pilot đã dùng tune |
| **4** | Chạy Ablation 1 (BM25 thuần vs BM25+Reranker, đo Recall@5 trên held-out) và Ablation 2 (base Qwen2.5-7B chưa fine-tune vs bản đã fine-tune, đo Claim Support qua review thủ công) | Script `eval/run_ablation.py`; review thủ công dùng rubric supported/partial/unsupported/contradicted | Bảng số liệu ablation thật | Ghi đúng số đo được dù kết quả không như kỳ vọng — không chỉnh ngưỡng "mục tiêu thiết kế" thành số đã đo được để trông đẹp hơn |
| **5** | Viết báo cáo R4: tổng hợp ablation, phân tích lỗi điển hình (đặc biệt case Điều 301, Án lệ 44/2021/AL), ghi rõ giới hạn (cỡ mẫu 15 câu held-out rất nhỏ) | `reports/R4_ablation_benchmark.md` | Báo cáo hoàn chỉnh | Không dùng ngôn ngữ tuyệt đối ("100% chính xác", "zero hallucination") cho kết quả trên tập nhỏ |

---

## Tuần 6 — Đóng gói, demo, bảo vệ

**Mục tiêu cuối tuần:** Người khác không có sẵn model local vẫn chạy được hệ thống chỉ bằng vài lệnh (clone + setup script tải weights từ HF Hub + docker compose up); demo mượt; báo cáo/slide sẵn sàng, có phần nói rõ hướng phát triển sản phẩm cho doanh nghiệp.

| Ngày | Việc cụ thể | Công cụ/lệnh | Output | Điều kiện qua |
|---|---|---|---|---|
| **1 (sáng)** | **Publish model weights lên HuggingFace Hub (public repo riêng của dự án)**: upload adapter/GGUF Qwen-7B fine-tuned và 3 checkpoint PhoBERT (Classifier, Reranker, NLI). Đây chỉ là phân phối file một lần, không phải chạy inference trên HF — không vi phạm air-gapped, vì bước tải chỉ xảy ra lúc cài đặt, không phải mỗi lần có câu hỏi | `huggingface-cli login`; `huggingface-cli upload <username>/vietlegal-qwen2.5-7b-q8_0 ./models/qwen_adapter`; tương tự cho 3 checkpoint PhoBERT | Repo công khai trên HF Hub chứa đủ 4 bộ weights, kèm model card mô tả ngắn (nguồn dữ liệu, mục đích, giới hạn) | Tải thử từ một máy/tài khoản khác xác nhận file tải về đúng, không lỗi |
| **1 (chiều)** | Viết `docker-compose.yml` gộp Postgres + Backend + UI; viết script/hướng dẫn `setup.sh` tự động tải weights từ HF Hub về đúng thư mục `models/` trước khi `docker compose up` (dùng `huggingface_hub.snapshot_download` hoặc `huggingface-cli download`); test toàn bộ từ máy sạch (xóa cache, xóa `models/`, chạy lại từ đầu bằng đúng các lệnh sẽ ghi trong README) | `docker compose up`; `huggingface-cli download <username>/vietlegal-qwen2.5-7b-q8_0 --local-dir ./models/qwen_adapter` | `docker-compose.yml`, `setup.sh`, `README.md` hướng dẫn cài đặt | Người khác (hoặc chính mình trên máy/tài khoản khác, không có sẵn model local) chạy đúng vài lệnh trong README (clone → setup.sh → docker compose up), hệ thống lên đủ và trả lời được — đây là bài test thật cho đúng tiêu chí Cổng 6 |
| **2-3** | Chuẩn bị kịch bản demo 4 ca cố định: (1) câu hỏi Luật Doanh nghiệp bình thường, (2) bẫy Điều 301 (8% trên phần nghĩa vụ vi phạm, không phải tổng hợp đồng), (3) Án lệ 44/2021/AL, (4) câu hỏi ngoài phạm vi → từ chối đúng. Chạy thử nhiều lần, ghi lại timing | Chạy thủ công qua UI, ghi màn hình | Kịch bản demo đã test ổn định | Cả 4 ca chạy đúng kỳ vọng liên tiếp ít nhất 3 lần không lỗi |
| **4** | Quay video demo dự phòng 1080p (phòng sự cố máy/mạng lúc chấm) | Phần mềm quay màn hình bất kỳ | File video | Video phát lại rõ, đủ 4 ca |
| **5** | Hoàn thiện báo cáo R5, slide; chuẩn bị sẵn phần trả lời phản biện (mục 7 bản gốc, đặc biệt câu hỏi về air-gapped vs data-prep); **thêm mục ngắn "Hướng phát triển sản phẩm"** trong báo cáo, nêu rõ: bản 6 tuần là prototype chạy local (Phương án đóng gói Docker + weights trên HF Hub, không chạy inference trên cloud); nếu triển khai thật cho doanh nghiệp, hướng mở rộng là tự host trên hạ tầng riêng của doanh nghiệp (on-premise/private cloud họ kiểm soát), bổ sung access control, audit log, backup/restore — không claim đây đã là sản phẩm thương mại hoàn chỉnh | — | Báo cáo + slide hoàn chỉnh | Tự đọc lại kiểm tra số liệu trong slide khớp với các báo cáo R0-R4 đã có, không dùng số "mục tiêu thiết kế" thay cho số đo thật; phần "Hướng phát triển sản phẩm" không mâu thuẫn với phần air-gapped đã trình bày ở các mục trước |

---

## `config.yaml` — phần retrieval đã cập nhật (thay cho bản BM25-only gốc)

```yaml
embeddings:
  enabled: true
  provider: local            # chạy local, KHÔNG gọi API ngoài
  device: cpu                # query-time embedding trên CPU, tránh tranh chấp VRAM với Qwen-7B/PhoBERT
  model_path: ./models/nemotron_embed   # checkpoint đã xác nhận tương thích ở Tuần 2, ngày 1
  dimension: 4096

vector_store:
  mode: hybrid                # BM25 + dense, kết hợp bằng RRF
  rrf_k: 60                   # tham số RRF mặc định, có thể tune sau khi có số đo Tuần 2
  dense:
    top_k: 15
  bm25:
    top_k: 15
    tokenizer: underthesea
```

---

## Lưu ý xuyên suốt khi thực thi

- **Mọi script gọi Claude/GPT-4o chỉ chạy trong `data_prep/`, ở pha offline Tuần 2.** Từ Tuần 4 trở đi, backend không được có đường gọi ra ngoài nào — kiểm tra lại bằng cách rút mạng khi test Tuần 4-6, hệ thống vẫn phải chạy bình thường. Embedding Nemotron query-time (chạy local trên CPU) vẫn nằm trong phạm vi "100% local" — không vi phạm air-gapped, vì không gọi API ngoài.
- **Embedding model (Nemotron) chạy trên CPU, không tranh chấp VRAM với Qwen-7B/PhoBERT trên GPU.** Nếu sau này thấy CPU quá chậm và muốn chuyển embedding lên GPU, phải tính lại toàn bộ ngân sách VRAM (hiện đã dùng 13.6/16GB cho 4 model GPU) — khả năng cao phải bớt context window hoặc đổi quantization Qwen-7B để có chỗ, không thể "thêm" một cách đơn giản.
- **Giữ tách biệt 3 tập dữ liệu: train (Tuần 2-3), 30 câu pilot (dùng tune ở Tuần 2), 15 câu held-out (khóa tới Tuần 5).** Không để một câu hỏi nào xuất hiện ở hai tập.
- Nếu một model không đạt chất lượng kịp lúc (ví dụ NLI Auditor cho confidence vô nghĩa), dùng đúng cơ chế cầu chì đã thiết kế: tắt flag tương ứng trong `config.yaml`, ghi rõ trong báo cáo đây là quyết định có chủ đích, không phải lỗi bị bỏ sót.
- **Đóng gói/deploy (Tuần 6) = Docker Compose chạy local + weights phân phối qua HF Hub, không phải host inference trên cloud.** Việc "người khác dùng được" đạt qua cách người dùng tự tải về chạy trên máy/hạ tầng riêng của họ (giữ nguyên bảo mật dữ liệu runtime), không phải qua việc host một endpoint công khai dùng chung. Nếu sau này muốn mở rộng thành sản phẩm thật cho một doanh nghiệp cụ thể, hướng đi đúng là họ tự host trên hạ tầng riêng (on-premise/private cloud họ kiểm soát), không phải dùng free tier chia sẻ (Render/HF Spaces free) cho runtime — hai việc này khác nhau về bản chất bảo mật, đã bàn kỹ ở phần thảo luận deploy.
