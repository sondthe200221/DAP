# DAP - VietLegal AI: Trợ lý Cố vấn & Tra cứu Pháp lý Doanh nghiệp

**Dữ liệu cập nhật (28/10/2026):** đợt mới thêm 134 điều từ bốn nghị định; tổng 70.012 bản ghi / 70.003 tìm kiếm được. Giao diện có danh mục 36 bản công bố kèm tệp gốc và lưu ý chuyển tiếp. [Báo cáo dữ liệu mới](mscai/vietlegal/reports/PRIORITY3_GUIDANCE_20261028.md), [kiểm kê 38 lĩnh vực](mscai/vietlegal/reports/legal_guidance_20261028/COVERAGE_GAPS.md). Chưa xác minh đầy đủ hiệu lực toàn bộ corpus.

**Trạng thái kiểm chứng mới nhất (27/10/2026):** [báo cáo triển khai](mscai/vietlegal/reports/RUNBOOK_STATUS.md). Hai bộ câu hỏi 30/15 hiện là bản nháp AI; model GPU và chất lượng pháp lý chưa được kiểm chứng.

**Tìm kiếm hiện tại:** [hybrid + reranker chạy CPU](mscai/vietlegal/reports/PRIORITY2_CPU_RETRIEVAL.md). Đã [sửa phân biệt BHXH/BHTN và nhãn phiên bản nguồn](mscai/vietlegal/reports/PRIORITY3_INSURANCE_20261028.md): bộ chính phục hồi từ 39/52 lên 40/52, bổ sung 12/12, fresh cũ 12/16. 183 kiểm thử đạt. Đây là chẩn đoán bằng nhãn AI, chưa là độ chính xác pháp lý; nguồn cũ vẫn có thể xếp trước nguồn mới và được gắn cảnh báo. Qwen và huấn luyện vẫn hoãn.

**Ưu tiên hiện tại:** hoàn thiện ứng dụng tra cứu, hoãn tải/chạy Qwen và huấn luyện theo yêu cầu người dùng. [Các mốc bàn giao sản phẩm](mscai/vietlegal/docs/PRODUCT_DELIVERY.md).

**Tính năng mới (28/10):** [chọn ngày tình huống và đối chiếu mốc có chứng cứ](mscai/vietlegal/reports/PRIORITY3_TEMPORAL_20261028.md), giữ ngày trong lịch sử và tệp tải. 198 kiểm thử đạt; chưa tự quyết định luật áp dụng hoặc thay đổi thứ tự nguồn theo ngày.

VietLegal AI là baseline Local Legal RAG (Retrieval-Augmented Generation) cho tra cứu pháp lý doanh nghiệp và thương mại. Runtime hiện đọc dữ liệu đã xử lý từ **Cổng Pháp điển Điện tử (Bộ Tư pháp)** và các bản án nguồn; hai trích đoạn án lệ được đối chiếu riêng với văn bản công bố chính thức.

---

## 🎯 Phạm vi Nghiệp vụ Hỗ trợ

Runtime hiện có **70.012 bản ghi**: 67.382 từ hai dataset, 2.628 điều từ 36 bản công bố Công báo và hai trích đoạn án lệ công bố. Có 70.003 bản ghi đủ điều kiện tìm kiếm; chín bản án gắn nhãn án lệ chưa xác minh vẫn bị chặn.

Đã mở 38 nhóm lĩnh vực liên quan đến doanh nghiệp, gồm doanh nghiệp/thương mại, thuế, lao động, kế toán, hải quan, ngân hàng, bảo hiểm, dân sự, tranh chấp, thi hành án, công nghệ và các ngành kinh doanh. Bổ sung nguồn nền riêng cho đất đai, sở hữu trí tuệ, phá sản, đầu tư, đấu thầu, bất động sản, xây dựng, môi trường, BHXH, PCCC, đường bộ và dữ liệu cá nhân.

Xem [kiểm kê trước mở rộng](mscai/vietlegal/reports/coverage_before_enterprise_expansion.md) và [độ phủ sau mở rộng](mscai/vietlegal/reports/coverage_after_enterprise_expansion.md). Giao diện hiển thị độ phủ từng nhóm. Có nguồn không đồng nghĩa đã đầy đủ mọi quy định hoặc đã kiểm chứng hiệu lực hiện hành. Văn bản Công báo giữ số, ngày, URL, SHA256 và phạm vi bản công bố; tách phần điều luật, chưa nhập đầy đủ phụ lục/chú thích cuối trang DOCX.

---

## 🚀 Trạng thái & Cập nhật Kỹ thuật Mới nhất

* **Corpus runtime (70.012 bản ghi)**: ETL nhập mọi tài liệu có nội dung từ hai dataset, xử lý embedding theo batch; bổ sung 36 công bố luật chính thức và hai trích đoạn án lệ. Bản corpus/chỉ mục trước khi mở rộng được giữ riêng trên máy. Hiệu lực và quan hệ đã đối chiếu chỉ bao phủ một phần.
* **Giao diện Web Hiện đại**:
  * Mở khóa thanh cuộn ngoài toàn trang (Native Full-Page Scroll), loại bỏ giới hạn khung chật hẹp.
  * Thẻ căn cứ pháp lý trải rộng thoáng đãng, font chữ chuẩn 15px, khoảng cách dòng 1.85 dễ đọc.
  * Thanh công cụ lọc tab nhanh: xem tất cả hoặc chuyển đổi nhanh giữa các căn cứ `[E1]`, `[E2]`, `[E3]`, `[E4]`, `[E5]`.
  * Chế độ tra cứu đoạn nguồn; chưa bật mô hình tổng hợp kết luận. Có danh mục bản gốc PDF/DOCX và lưu ý hiệu lực/chuyển tiếp.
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
