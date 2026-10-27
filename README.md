# DAP - VietLegal AI: Trợ lý Cố vấn & Tra cứu Pháp lý Doanh nghiệp

**Trạng thái kiểm chứng mới nhất (27/10/2026):** [báo cáo triển khai](mscai/vietlegal/reports/RUNBOOK_STATUS.md). Hai bộ câu hỏi 30/15 hiện là bản nháp AI; model GPU và chất lượng pháp lý chưa được kiểm chứng.

**Ưu tiên hiện tại:** hoàn thiện ứng dụng tra cứu, hoãn tải/chạy Qwen và huấn luyện theo yêu cầu người dùng. [Các mốc bàn giao sản phẩm](mscai/vietlegal/docs/PRODUCT_DELIVERY.md).

VietLegal AI là baseline Local Legal RAG (Retrieval-Augmented Generation) cho tra cứu pháp lý doanh nghiệp và thương mại. Runtime hiện đọc dữ liệu đã xử lý từ **Cổng Pháp điển Điện tử (Bộ Tư pháp)** và các bản án nguồn; hai trích đoạn án lệ được đối chiếu riêng với văn bản công bố chính thức.

---

## 🎯 Phạm vi Nghiệp vụ Hỗ trợ

Runtime hiện có **10.138 bản ghi**: 10.136 bản ghi từ hai dataset và hai trích đoạn án lệ công bố. Trong đó 10.129 bản ghi đủ điều kiện tìm kiếm, còn 9 bản án gắn nhãn án lệ chưa xác minh bị chặn. Phạm vi hiện tại gồm:
1. **Pháp luật Doanh nghiệp**: Luật Doanh nghiệp 2020, điều lệ, quản trị công ty, cổ đông, vốn, giải thể.
2. **Pháp luật Thương mại**: Luật Thương mại 2005, hợp đồng thương mại, phạt vi phạm (Điều 301), bồi thường thiệt hại (Điều 302), miễn trách nhiệm bất khả kháng (Điều 294).
3. **Lao động**: các văn bản thuộc chủ đề 20 và bản án nguồn liên quan trong hai dataset.
4. **Thuế, phí và lệ phí**: văn bản thuộc chủ đề 33; câu hỏi thuế được truy xuất trong nguồn thuế, tách khỏi chế tài hợp đồng thương mại.
5. **Án lệ & bản án nguồn**: Trích đoạn chính thức của Án lệ 44/2021/AL và 67/2023/AL. Chín bản án nguồn bị gắn nhãn án lệ trong dataset chưa được xác minh là toàn văn án lệ nên không được dùng làm chứng cứ án lệ.

---

## 🚀 Trạng thái & Cập nhật Kỹ thuật Mới nhất

* **Corpus runtime (10.138 bản ghi)**: ETL lọc chủ đề 12 (doanh nghiệp), 34 (thương mại), 20 (lao động), 33 (thuế), bản án liên quan và hai trích đoạn án lệ chính thức. Bản trước khi mở rộng được lưu riêng trên máy.
* **Giao diện Web Hiện đại**:
  * Mở khóa thanh cuộn ngoài toàn trang (Native Full-Page Scroll), loại bỏ giới hạn khung chật hẹp.
  * Thẻ căn cứ pháp lý trải rộng thoáng đãng, font chữ chuẩn 15px, khoảng cách dòng 1.85 dễ đọc.
  * Thanh công cụ lọc tab nhanh: xem tất cả hoặc chuyển đổi nhanh giữa các căn cứ `[E1]`, `[E2]`, `[E3]`, `[E4]`, `[E5]`.
  * Khung hiển thị Lời kết luận & Tư vấn Pháp lý Tổng hợp từ AI.
* **Nhận diện phạm vi**: Đang dùng quy tắc từ khóa; PhoBERT classifier chưa được huấn luyện và bật. Kết quả ngoài phạm vi chưa được kiểm định đầy đủ.
* **Tài liệu & Lộ trình**: Đính kèm đầy đủ Báo cáo Tiến độ Kỹ thuật chuẩn đồ án ([VietLegal_Project_Progress_Report_Tasks_and_Methodology_v2.docx](VietLegal_Project_Progress_Report_Tasks_and_Methodology_v2.docx)), [Lộ trình 1 (6 tuần)](VietLegal-Lo-Trinh-1-Do-An-6-Tuan.md) và [Lộ trình 2 (Multi-Agent RAG)](VietLegal-Lo-Trinh-2-Multi-Agent.md).

---

## 📂 Cấu trúc Repository

* `mscai/vietlegal/`: Backend API FastAPI, ETL pipeline, Hybrid Search BM25, bộ lọc và kiểm định trích dẫn L1/L2.
* `mscai/src/ui/`: Giao diện người dùng Next.js 14 (Route `/vietlegal`).
* `mscai/vietlegal/training/notebooks/VietLegal_Colab_Kaggle.ipynb`: Notebook huấn luyện PhoBERT và Fine-tuning Qwen2.5 (QLoRA) trên Google Colab / Kaggle T4 GPU.
* `VietLegal_Project_Progress_Report_Tasks_and_Methodology_v2.docx`: Báo cáo tiến độ phân rã 6 tasks & phương pháp luận nghiên cứu.

---

## ⚡ Hướng dẫn Chạy Thử Local

### Khởi động cả ứng dụng bằng một lệnh
```powershell
.\Start-VietLegal.ps1
```

Hoặc bấm đúp `Start-VietLegal.cmd`. Lần đầu tự build giao diện. Trình duyệt mở trang VietLegal; `Ctrl+C` trong cửa sổ khởi động sẽ dừng các dịch vụ của lượt chạy này. Backend/UI chỉ lắng nghe trên máy local. Không tải hoặc chạy model.

Nếu cổng mặc định đang được ứng dụng khác dùng:

```powershell
.\Start-VietLegal.ps1 -BackendPort 8123 -UiPort 5273
```

Máy mới cần Python 3.12, uv, Node.js và hai thư mục dataset trước khi chạy setup:

```powershell
.\mscai\vietlegal\setup.ps1 -DatasetRoot F:\DAP
.\Start-VietLegal.ps1
```

Setup kiểm tra checksum và số bản ghi khi đã có corpus; nếu chưa có, dữ liệu được xử lý trong thư mục tạm và chỉ đưa vào sử dụng sau khi kiểm tra. Dataset gốc không bị sửa. Corpus và các thư mục dataset lớn không nằm trong GitHub, nên máy khác cần có hai bộ dữ liệu trước khi chạy setup lần đầu.

Lịch sử tra cứu chỉ lưu trong trình duyệt này (tối đa 20 lượt). Giao diện hỗ trợ đọc toàn bộ bản ghi, mở văn bản gốc, sao chép và tải kết quả có nguồn. Mặc định trả đoạn trích; chưa tổng hợp bằng Qwen. Log khởi động nằm ở `mscai/vietlegal/data/runtime/`.
