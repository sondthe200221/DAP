# Kế hoạch Triển khai Chi tiết: Lộ trình 2 - Hệ thống VietLegal Multi-Agent RAG (Dự án Dài hạn)

Vượt ra khỏi khuôn khổ của một pipeline RAG truyền thống tuyến tính, **Lộ trình 2** hướng tới việc xây dựng một hệ thống **Multi-Agent RAG** tự chủ, có khả năng suy luận đa bước, tự kiểm chứng (Self-Correction) và định tuyến thông minh thông qua framework **LangGraph**.

Bản kế hoạch này cung cấp hướng dẫn chi tiết từng bước (Step-by-Step) từ lúc khởi tạo dự án đến khi nghiệm thu, tối ưu hóa cho phần cứng **16GB VRAM**.

---

## 1. Các Nguyên Tắc Kỹ Thuật Bắt Buộc

1.  **Strict Air-Gapped Runtime:** Khi hệ thống đi vào vận hành trả lời câu hỏi (Inference), 100% quá trình tính toán phải diễn ra trên máy chủ nội bộ. Không một byte dữ liệu nào của doanh nghiệp được gửi ra API bên ngoài.
2.  **AI-Assisted Data Prep:** Pha chuẩn bị dữ liệu ngoại tuyến (Offline) được phép sử dụng API mạnh (**Gemini 1.5 Pro**) để sinh dữ liệu một cách kiểm soát.
3.  **Graceful Degradation (Suy thoái nhẹ nhàng):** Nếu một Agent phức tạp bị quá tải hoặc thiếu tự tin, hệ thống tự động lùi về phương pháp an toàn hơn (Rule-based, BM25) hoặc Soft-Flag thay vì báo lỗi (Crash).
4.  **VRAM Budgeting:** Sử dụng mô hình tạo văn bản chính (Qwen2.5-7B GGUF Q8_0) và các Agent phân loại/kiểm chứng siêu nhẹ (PhoBERT-base-v2 ~135M params) để có thể chạy đồng thời trên cùng 16GB GPU.
5.  **Targeted Repair (Tối đa 1 vòng lặp):** Giới hạn khắt khe số vòng lặp sửa lỗi của Audit Agent là 1 lần duy nhất để chống trễ (latency) và tránh rủi ro thoái lui (regression - sửa chỗ này hỏng chỗ khác).

---

## 2. Kiến Trúc Hệ Thống (LangGraph Design)

### 2.1. Quản lý Trạng thái (Graph State)
Tất cả các Agent sẽ giao tiếp với nhau bằng cách đọc và ghi vào một State (bộ nhớ chung). State này kế thừa cấu trúc dữ liệu chặt chẽ từ Lộ trình 1 và bổ sung thêm context cho Multi-Agent:
*   `query` (str): Câu hỏi gốc của người dùng.
*   `intent` (str): Phân loại mục đích câu hỏi.
*   `contexts` (list): Các đoạn luật trích xuất được.
*   `corpus_version` (str): Phiên bản/Snapshot của hệ thống văn bản pháp luật đang dùng để truy vấn (Ví dụ: `LuatThuongMai_2005_HieuLuc2024`). Đảm bảo không trộn lẫn luật cũ/mới và cảnh báo nếu luật đã hết hiệu lực.
*   `draft_answer` (str): Câu trả lời nháp.
*   `audit_feedback` (str): Phản hồi từ Agent kiểm duyệt (nếu có lỗi).
*   `loop_count` (int): Đếm số vòng lặp (Giới hạn tối đa = 1).
*   `answer_status` (Enum): Trạng thái câu trả lời kế thừa từ Lộ trình 1 (`answered` | `needs_clarification` | `refused`). Đảm bảo hệ thống vẫn có khả năng hỏi ngược lại người dùng nếu thiếu tình tiết (Ví dụ: Thiếu giá trị hợp đồng để tính phạt Điều 301).

### 2.2. Chi tiết Các Đặc vụ (Agents)
1.  **Supervisor (Router):** Tiếp nhận `query`, phân loại `intent`. Phải vượt qua bộ benchmark riêng (Supervisor Classification Accuracy) để đảm bảo không định tuyến sai các câu hỏi rủi ro.
2.  **Scope Agent:** Phân tích `query`. Dùng PhoBERT Text Classifier (fallback: Keyword rules) để xem câu hỏi có thuộc phạm vi Pháp luật Thương mại Việt Nam không.
3.  **Retrieval Agent:** Thực hiện Hybrid Search (Qdrant BM25 + PhoBERT Embeddings) kết hợp Cross-Encoder Reranker. Chỉ truy xuất dữ liệu khớp với `corpus_version`.
4.  **Drafting Agent:** Sử dụng Qwen-7B. Đọc `query` + `contexts` + `audit_feedback` (nếu có) để sinh ra `draft_answer` và thiết lập `answer_status`.
5.  **NLI Audit Agent (Trái tim An toàn):** Dùng PhoBERT NLI đối chiếu từng câu trong `draft_answer` với `contexts`. Nếu phát hiện mâu thuẫn/ảo giác, ghi vào `audit_feedback` và bắt Drafting Agent sửa (Tối đa 1 lần). Nếu vẫn sai, lùi về trạng thái cảnh báo mềm (Soft-flag).

---

## 3. Cấu Trúc Thư Mục Dự Án (Project Structure)
(Giữ nguyên ranh giới tách biệt `data_prep` và `runtime` để thể hiện rõ kiến trúc Air-Gapped)

```text
vietlegal_route_2/
├── config.yaml          # Cấu hình VRAM, threshold, thông số Database
├── .env                 # API Keys (GEMINI_API_KEY) dùng cho Data Prep
├── src/
│   ├── data_prep/       # (Air-Gapped Boundary) Script dùng API ngoài sinh data offline
│   ├── runtime/         # (Runtime Core) 100% Local code
│   │   ├── ingestion/   
│   │   ├── chunking/    
│   │   ├── vectordb/    
│   │   ├── agents/      # Logic của từng Agent độc lập
│   │   │   ├── supervisor.py
│   │   │   ├── scope_agent.py
│   │   │   ├── retrieval_agent.py
│   │   │   ├── drafting_agent.py
│   │   │   └── audit_agent.py
│   │   └── graph/       
│   │       ├── state.py     
│   │       └── workflow.py  
│   ├── api/             
│   └── utils/           
├── tests/               
├── requirements.txt
└── main.py              
```

---

## 4. Lộ Trình Triển Khai Từng Bước (Roadmap Thực Thi)

### Giai đoạn 1: Khởi tạo và Chuẩn bị Dữ liệu (Offline Data Prep)
*   **Bước 1.1 - Setup Môi trường:** Cài đặt Python, vLLM/Ollama, LangGraph, Qdrant.
*   **Bước 1.2 - Sinh dữ liệu bằng Gemini API:** Đưa các chương luật vào Gemini 1.5 Pro để sinh Multi-turn QA và các cặp NLI (bao gồm câu suy luận ĐÚNG và câu bẫy SAI).
*   **Bước 1.3 - Thẩm định (L2 Audit - Rất Quan Trọng):** 
    *   **Thẩm định 100% (Bắt buộc):** Áp dụng cho toàn bộ các cặp NLI liên quan đến các kịch bản bẫy pháp lý đã biết (như Điều 301, Án lệ 44). NLI Audit Agent là "trái tim an toàn" của hệ thống, tuyệt đối không để lọt dữ liệu bẩn (câu sai bị Gemini gán nhãn đúng) làm model "học ngược" ranh giới đúng/sai.
    *   **Lấy mẫu ngẫu nhiên (10-15%):** Chỉ áp dụng cho các dữ liệu QA thông thường không chứa yếu tố gài bẫy.

### Giai đoạn 2: Xây dựng Nền tảng Truy xuất (Retrieval Foundation)
*   **Bước 2.1 - Vector DB Setup:** Triển khai Qdrant/Milvus locally bằng Docker.
*   **Bước 2.2 - Hybrid Pipeline & Reranker:** Tích hợp Dense + Sparse Search và PhoBERT Cross-Encoder. Đảm bảo hỗ trợ lọc theo metadata `corpus_version`.

### Giai đoạn 3: Tối ưu & Khởi tạo Các Mô Hình (Models Setup)
*   **Bước 3.1 - Chuẩn LLM:** Tải Qwen2.5-7B-Instruct (GGUF Q8_0) chạy trên vLLM/Ollama.
*   **Bước 3.2 - Huấn luyện Vệ tinh:** Fine-tune PhoBERT-base-v2 cho Phân loại (Scope) và Kiểm chứng (NLI) bằng tập dữ liệu đã qua thẩm định L2 khắt khe ở Giai đoạn 1.

### Giai đoạn 4: Lập Trình Orchestration (Xây dựng LangGraph)
*   **Bước 4.1 - Định nghĩa State:** Triển khai `src/graph/state.py` chứa `corpus_version` và `answer_status`.
*   **Bước 4.2 - Cấu hình Graph:** Nối các Node bằng Conditional Edges. Đảm bảo vòng lặp từ Audit quay lại Drafting chỉ diễn ra đúng 1 lần (Targeted Repair).

### Giai đoạn 5: API, Giao Diện & Tối Ưu UX
*   **Bước 5.1 - Streaming API:** Xây dựng endpoint FastAPI (SSE) để giảm cảm giác trễ (latency) khi chạy Multi-Agent.
*   **Bước 5.2 - State UI:** Hiển thị "Luồng tư duy" của các Agent (Ví dụ: Đang phân loại -> Đang truy xuất phiên bản 2024 -> Đang kiểm chứng).

### Giai đoạn 6: Red-teaming & Nghiệm Thu
*   **Bước 6.1 - Legal Red-Teaming:** Cố tình nhập câu hỏi bẫy.
*   **Bước 6.2 - Threshold Tuning (Soft-flag):** Đo đạc trên dữ liệu thật. Nếu Audit Agent quá nhạy (over-flagging), tiến hành hạ cấp (calibrate) nó thành "soft-flag". Thay vì chặn cứng câu trả lời, nó chỉ xuất ra cảnh báo đỏ đi kèm câu trả lời nháp, trao quyền quyết định cuối cùng cho chuyên gia (Human-in-the-loop).

---

## 5. Dự Toán Chi Phí Chi Tiết (Cost Breakdown)

| Hạng mục | Giải pháp đề xuất | Ước tính Chi phí | Ghi chú |
| :--- | :--- | :--- | :--- |
| **API Chuẩn bị Dữ liệu** | **Gemini 1.5 Pro API** | **$0** (Nằm trong Free Tier) | **Tính toán Tokens:** Giới hạn Free Tier hiện tại là 50 requests/ngày. Giả sử 1 chương luật dài tốn khoảng ~30k tokens input. Nếu gọi 50 requests/ngày -> Tổng input ~1.5M tokens/ngày. Con số này nằm an toàn trong giới hạn 2M của Free Tier, nhưng cần viết script batching khéo léo để không vượt quota. |
| **Hạ tầng Vận hành (Local)** | Máy trạm 16GB VRAM | **$0** | 100% xử lý không mất phí duy trì máy chủ Cloud. |

---

## 6. Phân Tích Rủi Ro & Kế Hoạch Dự Phòng (Risk & Mitigation)

1.  **Rủi ro:** Tràn VRAM (OOM) khi xử lý các câu hỏi yêu cầu nhiều tài liệu tham khảo dài.
    *   **Dự phòng:** Áp dụng thuật toán **Context Compression**. Offload tác vụ NLI về chạy trên CPU nếu GPU Spike.
2.  **Rủi ro:** Tốn tài nguyên và dễ gây thoái lui (Regression) nếu vòng lặp Audit - Drafting diễn ra nhiều lần.
    *   **Dự phòng:** Ngắt cứng **`max_iterations = 1`** (Sửa mục tiêu đúng 1 lần). Nếu sau 1 lần sửa mà NLI vẫn bắt lỗi, chuyển sang trạng thái Soft-Flag (hiển thị cảnh báo cùng câu trả lời) thay vì cố sửa tiếp, giúp kiểm soát hoàn toàn latency.
3.  **Rủi ro:** Lỗ hổng an toàn ẩn do Supervisor tự do phân loại sai câu hỏi rủi ro thành "Low-risk" để bỏ qua bước Audit.
    *   **Dự phòng:** **Nghiêm cấm để model tự do định nghĩa "low-risk".** Phải định nghĩa một Danh sách Đóng (Closed list) quy định cứng các kịch bản low-risk (Ví dụ: "Xin chào", "Chức năng của hệ thống là gì"). Bất kỳ câu hỏi nào ngoài danh sách này ĐỀU PHẢI qua NLI Audit. Bắt buộc đo lường benchmark *Supervisor Classification Accuracy* trước khi triển khai để triệt tiêu lỗi False-Positive (gắn nhãn low-risk sai bóp méo luồng an toàn).
