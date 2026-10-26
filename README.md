# DAP - VietLegal AI: Trợ lý Cố vấn & Tra cứu Pháp lý Doanh nghiệp

**Trạng thái kiểm chứng mới nhất (26/10/2026):** [báo cáo triển khai](mscai/vietlegal/reports/RUNBOOK_STATUS.md). Hai bộ câu hỏi 30/15 hiện là bản nháp AI; model GPU và chất lượng pháp lý chưa được kiểm chứng.

VietLegal AI là hệ thống Local Legal RAG (Retrieval-Augmented Generation) chuyên biệt cho pháp lý doanh nghiệp, vận hành cục bộ (Air-Gapped) dựa trên dữ liệu chuẩn từ **Cổng Pháp điển Điện tử (Bộ Tư pháp)** và **Cổng Án lệ (Tòa án Nhân dân Tối cao)**.

---

## 🎯 Phạm vi Nghiệp vụ Hỗ trợ

Hệ thống bao phủ toàn diện 3 mảng pháp lý cốt lõi cho vận hành doanh nghiệp với **7.775 điều luật & án lệ** đã được chuẩn hóa:
1. **Pháp luật Doanh nghiệp**: Luật Doanh nghiệp 2020, điều lệ, quản trị công ty, cổ đông, vốn, giải thể.
2. **Pháp luật Thương mại**: Luật Thương mại 2005, hợp đồng thương mại, phạt vi phạm (Điều 301), bồi thường thiệt hại (Điều 302), miễn trách nhiệm bất khả kháng (Điều 294).
3. **Pháp luật Lao động & Nhân sự**: Bộ luật Lao động 2019 (Chủ đề 20), kỷ luật sa thải (Điều 124, 125), hợp đồng lao động, tiền lương, trợ cấp thôi việc.
4. **Án lệ & Bản án Thực tế**: Toàn văn các Án lệ kinh doanh thương mại & lao động đã được Hội đồng Thẩm phán TANDTC thông qua (ví dụ: Án lệ 44/2021/AL về thời hiệu khởi kiện).

---

## 🚀 Trạng thái & Cập nhật Kỹ thuật Mới nhất

* **Cơ sở dữ liệu (7.775 bản ghi)**: Mở rộng ETL tự động tích hợp trọn vẹn Chủ đề 20 (Lao động) và Bản án Lao động giám đốc thẩm của TANDTC.
* **Giao diện Web Hiện đại**:
  * Mở khóa thanh cuộn ngoài toàn trang (Native Full-Page Scroll), loại bỏ giới hạn khung chật hẹp.
  * Thẻ căn cứ pháp lý trải rộng thoáng đãng, font chữ chuẩn 15px, khoảng cách dòng 1.85 dễ đọc.
  * Thanh công cụ lọc tab nhanh: xem tất cả hoặc chuyển đổi nhanh giữa các căn cứ `[E1]`, `[E2]`, `[E3]`, `[E4]`, `[E5]`.
  * Khung hiển thị Lời kết luận & Tư vấn Pháp lý Tổng hợp từ AI.
* **Cơ chế Nhận diện Phạm vi (Scope Classifier)**: Tự động phát hiện từ khóa tiếng Việt có dấu và không dấu (như `sa thai`, `nhan vien`, `hop dong`), bảo đảm không báo nhầm câu hỏi ngoài phạm vi.
* **Tài liệu & Lộ trình**: Đính kèm đầy đủ Báo cáo Tiến độ Kỹ thuật chuẩn đồ án ([VietLegal_Project_Progress_Report_Tasks_and_Methodology_v2.docx](VietLegal_Project_Progress_Report_Tasks_and_Methodology_v2.docx)), [Lộ trình 1 (6 tuần)](VietLegal-Lo-Trinh-1-Do-An-6-Tuan.md) và [Lộ trình 2 (Multi-Agent RAG)](VietLegal-Lo-Trinh-2-Multi-Agent.md).

---

## 📂 Cấu trúc Repository

* `mscai/vietlegal/`: Backend API FastAPI, ETL pipeline, Hybrid Search BM25, bộ lọc và kiểm định trích dẫn L1/L2.
* `mscai/src/ui/`: Giao diện người dùng Next.js 14 (Route `/vietlegal`).
* `mscai/vietlegal/training/notebooks/VietLegal_Colab_Kaggle.ipynb`: Notebook huấn luyện PhoBERT và Fine-tuning Qwen2.5 (QLoRA) trên Google Colab / Kaggle T4 GPU.
* `VietLegal_Project_Progress_Report_Tasks_and_Methodology_v2.docx`: Báo cáo tiến độ phân rã 6 tasks & phương pháp luận nghiên cứu.

---

## ⚡ Hướng dẫn Chạy Thử Local

### 1. Khởi động Backend API (Cổng 8023)
```powershell
cd mscai/vietlegal
python -m uvicorn vietlegal.api:create_app --factory --port 8023
```

### 2. Khởi động Giao diện Next.js (Cổng 5173)
```powershell
cd mscai/src/ui
npm install
npm run dev
# Hoặc chạy bản production đã tối ưu: npm run build && npm run start
```

👉 Mở trình duyệt tại: **`http://localhost:5173/vietlegal`**
