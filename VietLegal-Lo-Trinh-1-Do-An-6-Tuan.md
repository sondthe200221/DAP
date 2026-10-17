# VietLegal — Kế hoạch Triển khai Lộ trình 1 (Đồ án Môn học 6 Tuần)
## Kiến trúc Full-Stack Local (PhoBERT + Qwen-7B) Với Cơ Chế Cầu Chì An Toàn (Safe Fallback)

> **Nguyên tắc Tối thượng — Phân Định Rõ Ràng Hai Pha Vận Hành & Chuẩn Bị:**
> 1. **Pha Vận hành / Suy luận (Runtime / Inference — Demo & Vận hành thật):** **100% Local, Air-gapped, tuyệt đối không gọi bất kỳ API LLM ngoài nào** (không OpenAI, không Google Gemini/Claude, không Cloud LLM API). Toàn bộ luồng nhận câu hỏi, truy xuất cơ sở dữ liệu, sinh lập luận và kiểm định trích dẫn đều diễn ra khép kín trên máy tính cá nhân (16GB VRAM). Đây là **ràng buộc kỹ thuật cứng (Hard Constraint)** nhằm triệt tiêu hoàn toàn rủi ro rò rỉ dữ liệu pháp lý doanh nghiệp và giữ chi phí vận hành bằng 0 VNĐ.
> 2. **Pha Chuẩn bị Dữ liệu (Data Preparation / Synthetic Data — Thực hiện một lần, Ngoại tuyến):** **Được phép sử dụng LLM API thương mại mạnh (Claude 3.5 Sonnet / GPT-4o)** làm công cụ hỗ trợ sinh dữ liệu tổng hợp (dưới dạng Knowledge Distillation có kiểm soát). Đây là bước chuẩn bị ngoại tuyến thực hiện duy nhất một lần trước khi train, chỉ áp dụng trên các văn bản quy phạm pháp luật công khai (không dính dữ liệu khách hàng thật), không phát sinh chi phí vận hành định kỳ và hoàn toàn không ảnh hưởng đến tính độc lập khép kín của mô hình khi vận hành thật.
>
> **Đột phá Kiến trúc: Bộ đôi Mô hình Chuyên biệt (Two-Model Architecture):**
> 1. **`PhoBERT-base-v2` (Model Đọc hiểu & Thẩm định):** Chạy trên GPU CUDA (~0.8GB VRAM) phụ trách 3 tác vụ siêu tốc (< 30ms): Phân loại Scope, Tái xếp hạng (Cross-Encoder Reranker) và Đo độ bám sát căn cứ (NLI Auditor).
> 2. **`Qwen2.5-7B-Instruct` (Model Soạn thảo & Sinh lập luận):** Chạy trên GPU qua Ollama bản 8-bit `Q8_0` (~8.5GB VRAM, context 8K) làm nhiệm vụ tổng hợp câu trả lời theo chuẩn IRAC có dẫn nguồn `[Ex]`.
> 3. **Tăng tốc bằng Dữ liệu Tổng hợp (Synthetic Data Generation):** Sử dụng AI mạnh sinh tự động 4 tập dữ liệu huấn luyện trong vòng 1–2 ngày, giải quyết triệt để nút thắt thời gian.
> 4. **Cơ chế Cầu chì An toàn (Safe Fallback / Feature Flags):** Mọi module của PhoBERT đều có chốt fallback về thuật toán tất định (Rule-based, BM25 thuần, Regex L1). Đảm bảo hệ thống đạt điểm tuyệt đối về mặt học thuật nhưng **an toàn 100% khi demo trực tiếp, không bao giờ bị sập do AI đoán nhầm**.

---

## 1. Bản đồ Phân công Công đoạn & Cơ chế Cầu chì An toàn

| Công đoạn Pipeline | Mô hình / Công nghệ Đảm nhiệm | Thời gian Xử lý | Cơ chế Cầu chì An toàn (Safe Fallback) |
| :--- | :--- | :---: | :--- |
| **1. Kiểm tra Scope & Ý định** | **`PhoBERT Scope Classifier`**<br>(Fine-tune phân loại 4 nhãn: Doanh nghiệp, Thương mại, Án lệ, Ngoài phạm vi) | ~ 3ms (CUDA) | **Hybrid Fallback:** Nếu PhoBERT có điểm tự tin $< 0.6$, tự động kích hoạt bộ lọc từ khóa Rule-based để kiểm tra chéo, không bao giờ từ chối nhầm câu hỏi hợp lệ. |
| **2. Truy xuất Điều luật thô** | **`BM25 Engine` (`underthesea`) trên CPU**<br>Tìm kiếm trực tiếp trên PostgreSQL local | ~ 30ms (CPU) | Lấy Top-15 đoạn điều luật liên quan nhất đưa sang bước Rerank. |
| **3. Tái xếp hạng Ngữ nghĩa** | **`PhoBERT Cross-Encoder Reranker`**<br>(Chấm điểm cặp Query - Doc, chọn Top-5 tinh tuyển nhất) | ~ 15ms (CUDA) | **Feature Flag:** Cấu hình `reranker.enabled: true/false` trong `config.yaml`. Nếu tắt, hệ thống tự động lấy thẳng Top-5 của BM25 đưa vào Context. |
| **4. Sinh lập luận IRAC** | **`Qwen2.5-7B-Instruct (Q8_0)`**<br>(Fine-tune QLoRA + Unsloth, nạp Ollama local với Context 8K) | ~ 1.5 – 3s (CUDA) | Đọc Top-5 Evidence và viết câu trả lời chuẩn IRAC kèm mã trích dẫn `[E1]`...`[E5]`. |
| **5. Kiểm tra Trích dẫn (L1)** | **`L1 Regex Citation Resolver` (Code Python thuần)**<br>Đối chiếu 100% mã `[Ex]` với metadata PostgreSQL | ~ 1ms (CPU) | **Chốt chặn cứng (Hard Gate):** Nếu phát hiện mã giả mạo hoặc trích dẫn sai $\rightarrow$ Kích hoạt Fail-closed từ chối an toàn ngay lập tức. |
| **6. Đo Độ bám sát Căn cứ (L2)** | **`PhoBERT NLI Auditor` (Natural Language Inference)**<br>Đo độ tương thích giữa Evidence và câu trả lời sinh ra | ~ 10ms (CUDA) | **Confidence Display (Không chặn cứng):** Xuất điểm số tin cậy (vd: *Độ bám sát căn cứ: 94%*) hiển thị lên UI. Nếu NLI cảnh báo mâu thuẫn, gắn cờ cảnh báo người dùng thay vì tự hủy câu trả lời lúc demo. |

---

## 2. Bản đồ Tương thích Dữ liệu: `phapdien-moj-gov-vn` & `anle-toaan-gov-vn`

### 2.1 Hiện trạng Dữ liệu (Raw Corpus vs Training Dataset)
* **Kho Tri thức Nền (Raw Corpus) ĐÃ HOÀN TẤT 100%:** 65.000 điều luật từ `phapdien-moj-gov-vn` và 1.800 bản án từ `anle-toaan-gov-vn` đã được làm sạch và lưu trữ sẵn trong file Parquet. **Không cần cào web, không cần OCR.**
* **Phạm vi lọc Doanh nghiệp:** Lọc Chủ đề 13 (*Doanh nghiệp*) và Chủ đề 14 (*Thương mại*) từ `phapdien`; Lọc 9 Án lệ chính thức (`is_precedent=True`) và các bản án `Kinh doanh thương mại` từ `anle`.
* **Script ETL Chuẩn hóa (`scripts/etl_vietlegal.py`):** Ánh xạ cấu trúc Parquet khớp 100% với 8 trường của `mscai` (`id`, `law_id`, `law_name`, `doc_type`, `article`, `article_title`, `content`, `author`) để nạp vào PostgreSQL.

---

## 3. Kiến trúc Pipeline Tuyến tính Hoàn chỉnh (100% Local)

```mermaid
flowchart TD
  U[Giao diện Next.js UI\nlocalhost:5173] -->|POST /chat/stream| API[Backend FastAPI\nlocalhost:8023]

  subgraph STAGE_1 [1. Phân loại Scope Hybrid - GPU CUDA 3ms]
    API --> CLF{PhoBERT Classifier\nConfidence >= 0.6?}
    CLF -->|Tự tin| ROUTE[Nhãn: DN / TM / Án lệ / Ngoài phạm vi]
    CLF -->|Mơ hồ < 0.6| RULE[Fallback: Rule-based Keyword Matching]
    RULE --> ROUTE
    ROUTE -->|Ngoài Scope| REFUSE_1[Từ chối: Vấn đề ngoài phạm vi hỗ trợ]
  end

  subgraph STAGE_2 [2. Truy xuất & Tái xếp hạng - CPU + GPU 45ms]
    ROUTE -->|Hợp lệ| BM25[BM25 Search PostgreSQL\nLấy Top-15 đoạn điều luật thô]
    BM25 -->|Không có kết quả| REFUSE_2[Từ chối: Không tìm thấy điều luật căn cứ]
    BM25 --> RERANK_FLAG{reranker.enabled?}
    RERANK_FLAG -->|True| RR[PhoBERT Cross-Encoder Reranker\nChấm điểm cặp Query-Doc -> Chọn Top-5 tinh tuyển]
    RERANK_FLAG -->|False| TOP5[Lấy thẳng Top-5 của BM25]
    RR --> PACK[3. Đóng gói Context: Gán mã [E1]...[E5]]
    TOP5 --> PACK
  end

  subgraph STAGE_3 [3. Sinh Lập luận IRAC - GPU CUDA ~2s]
    PACK --> OLLAMA[Ollama Local: Qwen2.5-7B Q8_0 - Context 8K\nSinh câu trả lời lập luận kèm mã trích dẫn [Ex]]
  end

  subgraph STAGE_4 [4. Hậu kiểm 2 Tầng - CPU + GPU CUDA ~11ms]
    OLLAMA --> AUDIT_L1{L1 Regex Resolver:\n100% mã [Ex] hợp lệ?}
    AUDIT_L1 -->|Sai mã/Bịa trích dẫn| REFUSE_3[Từ chối an toàn: Phát hiện trích dẫn sai]
    AUDIT_L1 -->|Hợp lệ 100%| AUDIT_L2[L2 PhoBERT NLI: Tính Confidence Score\nEntailment vs Contradiction]
    AUDIT_L2 --> OK[5. Phát hành câu trả lời + Thẻ nguồn + Điểm tin cậy NLI]
  end

  OK -->|SSE Stream| U
  REFUSE_1 -->|SSE Stream| U
  REFUSE_2 -->|SSE Stream| U
  REFUSE_3 -->|SSE Stream| U
```

---

## 4. Chiến lược Sinh Dữ liệu Bằng AI & Huấn luyện Mô hình

### 4.1 Quy trình Sinh Dữ liệu Tổng hợp Tốc độ cao (Synthetic Data Pipeline)
Tận dụng LLM mạnh (Claude 3.5 Sonnet / GPT-4o) để tự động hóa 100% khâu biên soạn dữ liệu:

| Tập dữ liệu cần sinh | Mục đích sử dụng | Số lượng mẫu | Thời gian AI sinh data |
| :--- | :--- | :---: | :---: |
| **1. Dataset SFT ChatML** | Huấn luyện `Qwen-2.5-7B` sinh lập luận IRAC, dẫn nguồn `[Ex]`, bẫy Điều 301 LTM | 200 mẫu JSONL | **~ 30 phút** |
| **2. Dataset Scope Classification** | Huấn luyện `PhoBERT` phân loại 4 nhãn ý định | 300 câu hỏi có gán nhãn | **~ 15 phút** |
| **3. Dataset Reranking Pairs** | Huấn luyện `PhoBERT Cross-Encoder` (gồm cả Hard Negatives) | 400 cặp `(Query, Doc, 0/1)` | **~ 30 phút** |
| **4. Dataset NLI Entailment** | Huấn luyện `PhoBERT NLI` đo độ bám sát căn cứ | 300 cặp `(Premise, Claim, Label)` | **~ 20 phút** |
| 👉 **TỔNG THỜI GIAN LÀM DATA** | **Tự động hóa hoàn toàn bằng script Python** | **~ 1.200 mẫu** | **Chưa đầy 2 giờ!** |

### 4.2 Mẫu Prompt Kỹ thuật Chuẩn để Sinh Dữ liệu SFT ChatML
```text
Bạn là chuyên gia huấn luyện AI Pháp lý Doanh nghiệp. Dưới đây là nội dung một điều luật/án lệ:
=== VĂN BẢN PHÁP LÝ GỐC ===
{article_title}: {content}
===========================

Hãy tạo cho tôi 3 mẫu hội thoại ChatML JSON hoàn chỉnh với các kịch bản sau:
1. Kịch bản 1 (Đủ căn cứ): Câu hỏi tình huống thực tế của doanh nghiệp -> Câu trả lời chuẩn phương pháp IRAC, bắt buộc dẫn nguồn bằng mã [E1].
2. Kịch bản 2 (Bẫy thiếu dữ kiện): Người dùng hỏi nhưng thiếu tình tiết quan trọng (VD: thiếu giá trị phần nghĩa vụ vi phạm trong Điều 301 LTM) -> Câu trả lời KHÔNG tự tính toán mà yêu cầu người dùng bổ sung dữ kiện.
3. Kịch bản 3 (Ngoài phạm vi/Không căn cứ): Một câu hỏi liên quan nhưng không có căn cứ trong điều luật trên -> Câu trả lời từ chối an toàn: "Không tìm thấy căn cứ trong dữ liệu được cung cấp".

Yêu cầu định dạng đầu ra: Đúng chuẩn JSON {"messages": [{"role": "system", ...}, {"role": "user", ...}, {"role": "assistant", ...}]}
```

### 4.3 Quy trình Thẩm định Dữ liệu Bắt buộc (Human-in-the-Loop Audit)
Dù sử dụng các LLM thương mại hàng đầu (Claude 3.5 Sonnet / GPT-4o), các mô hình tổng quát này vẫn có thể mắc phải những **lỗi sai pháp lý tinh vi** (ví dụ: tự ý tính 8% phạt trên tổng giá trị hợp đồng thay vì phần nghĩa vụ bị vi phạm theo Điều 301 LTM). Thực tế, văn phong trôi chảy, chuyên nghiệp của Claude/GPT-4o còn khiến các lỗi logic này **khó bị phát hiện hơn khi đọc lướt**!

Do đó, dự án đặt ra **nguyên tắc thẩm định dữ liệu nghiêm ngặt** trước khi nạp vào huấn luyện:
- **Thẩm định 100% (Thủ công tuyệt đối):** Bắt buộc rà soát từng từ đối với toàn bộ các mẫu dữ liệu liên quan đến **4 kịch bản demo chính** và các điều khoản có bẫy pháp lý nhạy cảm (Điều 301 Luật Thương mại, Án lệ số 44).
- **Thẩm định Lấy mẫu (20% – 30%):** Kiểm tra ngẫu nhiên trên các mẫu dữ liệu tổng quát còn lại để lọc lỗi định dạng JSON và ảo giác trích dẫn.
- **Nguyên tắc:** Tuyệt đối không chủ quan cắt giảm khâu thẩm định người chỉ vì nguồn sinh là LLM thương mại uy tín.

### 4.4 Kế hoạch Huấn luyện Trực tiếp trên GPU 16GB Cá nhân (Không Cần Cloud)
- **Train PhoBERT (3 tác vụ):** Dùng thư viện `transformers` chuẩn. Huấn luyện 3 mô hình nhẹ (Classifier, Reranker, NLI) lần lượt trên CUDA Core. Mỗi bài toán train chỉ mất **~5–10 phút**.
- **Train Qwen-2.5-7B (Synthesizer):** Dùng `Unsloth` + `QLoRA` 4-bit (batch size = 2, gradient accumulation = 4). Huấn luyện trên 200 mẫu ChatML mất **~15–20 phút** (VRAM tiêu thụ ~9 GB).
- **Xuất bản:** Merge LoRA và xuất file GGUF bản **`Q8_0`** nạp vào Ollama local với `num_ctx: 8192`.

### 4.5 Bảng Phân Bổ 16GB VRAM Lý Tưởng Nhất khi Chạy Live Demo
$$\text{Qwen-7B (Q8\_0)}: 8.5\text{GB} + \text{Context 8K}: 1.8\text{GB} + \text{PhoBERT CUDA (All tasks)}: 0.8\text{GB} + \text{VRAM Đệm Windows}: 2.5\text{GB} = \mathbf{13.6 / 16\text{ GB}}$$
*(Cực kỳ an toàn, khai thác tối đa sức mạnh phần cứng, không bao giờ bị tràn VRAM).*

---

## 5. File Cấu hình `config.yaml` 100% Local trong `mscai`

```yaml
app:
  host: 127.0.0.1
  port: 8023

llm:
  api_key: local-no-auth
  base_url: http://localhost:11434/v1
  default_model: qwen2.5-vietlegal-7b-q8_0
  temperature: 0.1
  max_tokens: 2500
  enable_thinking: false

embeddings:
  base_url: http://localhost:8026/v1
  model: disabled # Vô hiệu hóa server ngoài để tránh lệch vector

legal_assistant:
  chat:
    streaming: true
    token_streaming: true
  competition:
    enabled: false
  rewrite:
    enabled: false
  hyde:
    enabled: false
  classifier:
    enabled: true
    model_path: ./models/phobert_classifier
    confidence_threshold: 0.6 # Dưới 0.6 tự động fallback về Rule-based
  reranker:
    enabled: true # Cầu chì: Chuyển false để fallback về BM25 thuần
    model_path: ./models/phobert_reranker
    initial_top_k: 15 # BM25 lấy 15 đoạn thô
    final_top_k: 5 # PhoBERT chọn 5 đoạn tinh tuyển
  auditor_nli:
    enabled: true # Cầu chì: Hiển thị Confidence Score trên UI thay vì chặn cứng
    model_path: ./models/phobert_nli
  postgres:
    enabled: true
    database_url: postgresql://postgres:postgres@localhost:5432/legal_assistant
    table_name: legal_knowledge_records
  vector_store:
    mode: bm25
    top_k: 15
    bm25_tokenizer: underthesea
```

---

## 6. Kế hoạch Triển khai 6 Tuần Chi tiết & Cổng Kiểm soát

| Tuần | Trọng tâm Công việc | Đầu ra Cụ thể | Cổng Phê duyệt & Tiêu chí Đo lường |
| :---: | :--- | :--- | :--- |
| **Tuần 1** | **ETL Dữ liệu & Nạp PostgreSQL**<br>- Trích xuất Chủ đề 13, 14 từ `phapdien-moj-gov-vn`.<br>- Trích xuất Án lệ + KDTM từ `anle-toaan-gov-vn`.<br>- Chạy `load_postgres.py` nạp vào database local.<br>- Soạn 30 câu hỏi Pilot có đáp án chuẩn. | Script `etl_vietlegal.py`<br>Database PostgreSQL đầy đủ bảng `legal_knowledge_records`<br>Báo cáo R0 (Census & Test set). | **Cổng 1:** 100% bản ghi có ID hợp lệ, không rỗng content. 9 Án lệ được gắn đúng nhãn `is_precedent=True`. |
| **Tuần 2** | **Cấu hình BM25 & Chạy Script AI Sinh Dữ liệu**<br>- Cấu hình BM25 Engine (`underthesea`) trong `mscai`.<br>- Đo Retrieval Baseline trên 30 câu pilot.<br>- **Chạy script Python gọi LLM mạnh sinh trọn bộ 1.200 mẫu Synthetic Data** (SFT ChatML, Classifier, Reranker, NLI).<br>- Thẩm định nhanh 1 giờ (lọc bẫy Điều 301 LTM). | File `config.yaml` chuẩn hóa<br>Bộ 4 file dataset JSONL<br>Báo cáo R1 (Retrieval Baseline & Dataset Card). | **Cổng 2:** Đo Recall@5 của BM25 (Mục tiêu thiết kế $\ge 75\%$). Đóng băng 4 tập dữ liệu huấn luyện. |
| **Tuần 3** | **Huấn luyện Toàn bộ Mô hình trên GPU 16GB Local**<br>- Train `PhoBERT` Classifier, Reranker và NLI bằng PyTorch CUDA (~10 phút/model).<br>- Train `Qwen2.5-7B` bằng `Unsloth` QLoRA trên 200 mẫu ChatML (~20 phút).<br>- Xuất file GGUF `q8_0` nạp vào Ollama với Context 8.192 tokens.<br>- Đo kiểm VRAM và loss curves thực tế. | Checkpoints PhoBERT (Classifier, Reranker, NLI)<br>Model `qwen2.5-vietlegal-7b-q8_0.gguf`<br>Báo cáo R2 (Training Logs, Peak VRAM & Loss Curves). | **Cổng 3:** Cả 4 mô hình nạp thành công vào bộ nhớ GPU; Qwen-7B trả lời đúng format trích dẫn `[Ex]`. |
| **Tuần 4** | **Ghép nối Pipeline Full-Stack Với Cơ Chế Cầu Chì**<br>- Tích hợp PhoBERT Classifier (kèm fallback Rule-based).<br>- Tích hợp PhoBERT Reranker (kèm fallback BM25).<br>- Tích hợp L1 Regex Resolver (Hard Gate) + L2 PhoBERT NLI (Confidence Scorer).<br>- Đo kiểm thời gian xử lý thực tế của từng mắt xích. | Backend `mscai` tích hợp full modules<br>Test suite kiểm thử các case Fallback<br>Báo cáo R3 (Full Pipeline Architecture & Latency Profile). | **Cổng 4:** 100% các câu hỏi trích dẫn giả mạo bị chặn bởi L1 Regex; các kịch bản mơ hồ fallback trơn tru. |
| **Tuần 5** | **Hoàn thiện UI Next.js & Đánh giá Đối chứng (Ablation)**<br>- Hiển thị trên UI: Thẻ nguồn trích dẫn + Điểm tin cậy NLI (*NLI Confidence Score*).<br>- Chạy đánh giá đối chứng toàn diện trên 15 câu Held-out test set:<br>  + *Ablation 1:* BM25 thuần vs BM25 + PhoBERT Reranker (đo Recall@5).<br>  + *Ablation 2:* Base Model vs Fine-tuned Qwen-7B (đo Claim Support qua Human Review). | Giao diện Next.js hoàn chỉnh<br>Báo cáo R4 (Ablation Benchmark & Comparison Results). | **Cổng 5:** Báo cáo ghi nhận trung thực sự cải thiện rõ rệt của Reranker và Fine-tuned model so với baseline. |
| **Tuần 6** | **Đóng gói Docker Compose, Demo & Hoàn thiện Thuyết minh**<br>- Cập nhật `docker-compose.yml` (Postgres + Backend + UI).<br>- Chuẩn bị kịch bản demo 4 ca (Luật DN, bẫy 8% LTM, Án lệ 44, Từ chối an toàn).<br>- Quay video demo dự phòng 1080p phòng sự cố lúc chấm.<br>- Hoàn thiện Slide và Báo cáo đồ án. | Mã nguồn hoàn thiện trên Git<br>Video Demo offline<br>Slide bảo vệ đồ án<br>Báo cáo R5 hoàn chỉnh. | **Cổng 6:** Người khác có thể kéo repo về và chạy bằng 1 lệnh trên máy offline; kịch bản demo chạy mượt mà. |

---

## 7. Định Hướng Trả Lời Phản Biện Trước Hội Đồng (Defense Strategy)

* **Câu hỏi 1: "Tại sao nhóm kết hợp cả PhoBERT và Qwen-7B thay vì dùng 1 mô hình duy nhất?"**
  - 👉 **Trả lời:** *"Đây là thiết kế theo nguyên lý tối ưu hóa tài nguyên (Resource-optimal Architecture). PhoBERT là kiến trúc Encoder chuyên biệt sâu cho tiếng Việt, xử lý các bài toán đọc hiểu, phân loại và đo mức độ bám sát căn cứ (NLI) trong thời gian siêu tốc (dưới 20ms). Qwen-7B là kiến trúc Decoder mạnh mẽ chuyên sinh văn bản và lập luận logic. Việc phân vai 'PhoBERT đọc hiểu - Qwen lập luận' giúp hệ thống tận dụng tối đa 16GB VRAM, giảm độ trễ phản hồi xuống mức tức thì mà không cần hy sinh độ chính xác."*

* **Câu hỏi 2: "Cơ chế kiểm định câu trả lời hoạt động ra sao và làm thế nào để đảm bảo không bị từ chối nhầm?"**
  - 👉 **Trả lời:** *"Nhóm thiết kế chốt chặn 2 tầng kết hợp: Tầng 1 (L1 Regex) là chốt chặn tất định 100% để triệt tiêu ảo giác trích dẫn; Tầng 2 (L2 PhoBERT NLI) hoạt động như một bộ đo độ tin cậy ngữ nghĩa (Confidence Scorer) hiển thị chỉ số trực tiếp lên giao diện người dùng. Đồng thời, nhóm cài đặt cơ chế Cầu chì an toàn (Fallback flags): nếu mô hình phân loại hoặc NLI có độ tự tin thấp, hệ thống tự động kiểm tra chéo bằng bộ luật Rule-based để đảm bảo không bao giờ từ chối nhầm câu hỏi hợp lệ trong thực tế."*

* **Câu hỏi 3: "Dữ liệu huấn luyện 4 mô hình được thu thập như thế nào trong thời gian 6 tuần ngắn ngủi?"**
  - 👉 **Trả lời:** *"Nhóm đã ứng dụng phương pháp hiện đại nhất hiện nay là Sinh Dữ liệu Tổng hợp (Synthetic Data Generation) kết hợp Thẩm định người (Human-in-the-loop). Nhóm trích xuất các điều khoản cốt lõi từ 2 kho ngữ liệu đã chuẩn hóa, sử dụng LLM mạnh để sinh có kiểm soát các kịch bản hội thoại và cặp dữ liệu đối chứng, sau đó tiến hành rà soát thủ công để lọc bỏ các bẫy pháp lý (đặc biệt là mức phạt Điều 301 Luật Thương mại) trước khi đưa vào huấn luyện."*

* **Câu hỏi 4: "Hệ thống tuyên bố là Air-Gapped / Zero External API nhưng dữ liệu huấn luyện lại dùng Claude/GPT-4o — vậy có mâu thuẫn không?"**
  - 👉 **Trả lời:** *"Không hề mâu thuẫn, bởi vì tính chất 'Air-gapped' là ràng buộc kỹ thuật áp dụng tuyệt đối cho **Pha Vận hành (Runtime / Inference)**: Khi hệ thống phục vụ câu hỏi pháp lý thật từ doanh nghiệp, 100% dữ liệu được xử lý cục bộ trên máy cá nhân, không có bất kỳ byte dữ liệu nào gửi ra ngoài, đảm bảo bí mật kinh doanh tuyệt đối và chi phí vận hành bằng 0 VNĐ. Ngược lại, pha sinh dữ liệu huấn luyện là một bước chuẩn bị kỹ thuật ngoại tuyến (Offline), thực hiện một lần duy nhất trên các văn bản quy phạm pháp luật công khai (không chứa bất kỳ dữ liệu khách hàng nào). Về bản chất khoa học, đây chính là phương pháp **Chắt lọc tri thức (Knowledge Distillation) có kiểm soát** — dùng mô hình lớn sinh dữ liệu chuẩn để định hình hành vi cho mô hình nhỏ (Qwen-7B). Mô hình sau khi fine-tune và đóng gói thành file GGUF hoàn toàn độc lập và không bao giờ gọi ngược lại bất kỳ API bên ngoài nào."*
