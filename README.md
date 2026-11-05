> **Đây là bản nâng cấp độc lập.** Xem [README_UPGRADE.md](README_UPGRADE.md) và chạy `Start-VietLegal-Upgrade.cmd`.
> Bản gốc vẫn nằm tại `E:/SonDo/DAP/DAP`. Hướng dẫn cũ bên dưới được giữ để tham khảo lịch sử.

# DAP - VietLegal AI: Trợ lý Cố vấn & Tra cứu Pháp lý Doanh nghiệp

**02/11/2026 — bản dùng hoàn toàn trên CPU:** thêm **Tìm trong văn bản** (cụm từ/mã điều, bộ lọc, đoạn khớp, gom theo bản công bố và mở đúng vị trí trong reader), launcher `Start-VietLegal-CPU.cmd`, sao lưu/khôi phục/so sánh gói dữ liệu. Giữ nguyên cấu hình BGE/Qwen. [Cách dùng và bàn giao CPU](mscai/vietlegal/docs/CPU_PRODUCT_RELEASE.md).

**30/10/2026 — luồng tra cứu thống nhất:** bấm mã trích dẫn hoặc **Đọc và kiểm tra nguồn** để mở nguyên văn, chỉ dẫn thay đổi, lịch sử/so sánh, hướng dẫn thi hành và MIX ngay cạnh kết quả hỏi đáp. Có mở rộng và toàn màn hình trên điện thoại, giữ câu hỏi/ngày tình huống. [Hướng dẫn sử dụng](mscai/vietlegal/docs/UNIFIED_SOURCE_WORKSPACE.md).

**30/10/2026:** [thư viện đọc văn bản](mscai/vietlegal/docs/DOCUMENT_READER.md), lịch sử/so sánh, chỉ dẫn thay đổi, hướng dẫn thi hành và [MIX thử nghiệm theo thời điểm](mscai/vietlegal/docs/CONTROLLED_MIX.md). MIX hỗ trợ 4 điều/5 thao tác, có nguồn, chuyển tiếp tự khai và chặn thiếu căn cứ. 331 kiểm thử và build production đạt; reader không cần GPU/model. Phạm vi thử nghiệm chưa là hợp nhất toàn corpus hoặc chứng nhận hiệu lực.

**Cập nhật 28/10/2026:** [nghiệm thu triển khai dữ liệu ưu tiên 3](mscai/vietlegal/reports/PRIORITY3_ACCEPTANCE_20261028.md): **70.428 bản ghi chính / 70.417 tìm kiếm được**, 39 bản công bố và 1.746 trích đoạn phụ lục/biểu mẫu/chú thích tra riêng. Có truy vết phiên bản, ghi chú lịch sử theo điều, ngày tình huống và sửa lỗi nhập. 210 kiểm thử Python đạt, build production và kiểm tra qua proxy.

**Tìm kiếm:** hybrid BM25 + dense + MiniLM chạy CPU. Mặc định giữ độ liên quan và hiển thị đối chiếu mốc snapshot; có thể bật ưu tiên ngày. Qwen/GPU và training vẫn hoãn theo yêu cầu.

**Giới hạn còn mở:** ưu tiên 3 chưa được coi là hoàn tất dữ liệu pháp luật toàn diện; phần lớn lịch sử hiệu lực chưa thẩm định độc lập, hướng dẫn/xử phạt/ngành/địa phương chưa được chứng nhận đầy đủ. Xem [mốc bàn giao](mscai/vietlegal/docs/PRODUCT_DELIVERY.md).

VietLegal AI là baseline Local Legal RAG (Retrieval-Augmented Generation) cho tra cứu pháp lý doanh nghiệp và thương mại. Runtime hiện đọc dữ liệu đã xử lý từ **Cổng Pháp điển Điện tử (Bộ Tư pháp)** và các bản án nguồn; hai trích đoạn án lệ được đối chiếu riêng với văn bản công bố chính thức.

---

## 🎯 Phạm vi Nghiệp vụ Hỗ trợ

Snapshot hiện có **70.428 bản ghi chính**, trong đó **70.417 bản ghi đủ điều kiện tìm kiếm**; 11 bản ghi bị loại gồm chín bản án gắn nhãn án lệ chưa xác minh và hai bản nhập đã sửa ranh giới. Có 39 bản công bố Công báo và 1.746 trích đoạn bổ sung tra riêng.

Đã mở 38 nhóm lĩnh vực liên quan đến doanh nghiệp, gồm doanh nghiệp/thương mại, thuế, lao động, kế toán, hải quan, ngân hàng, bảo hiểm, dân sự, tranh chấp, thi hành án, công nghệ và các ngành kinh doanh. Bổ sung nguồn nền riêng cho đất đai, sở hữu trí tuệ, phá sản, đầu tư, đấu thầu, bất động sản, xây dựng, môi trường, BHXH, PCCC, đường bộ và dữ liệu cá nhân.

Xem [kiểm kê trước mở rộng](mscai/vietlegal/reports/coverage_before_enterprise_expansion.md) và [độ phủ sau mở rộng](mscai/vietlegal/reports/coverage_after_enterprise_expansion.md). Giao diện hiển thị độ phủ từng nhóm. Có nguồn không đồng nghĩa đã đầy đủ mọi quy định hoặc đã kiểm chứng hiệu lực hiện hành. Văn bản Công báo giữ số, ngày, URL, SHA256 và phạm vi bản công bố; tách phần điều luật và 1.746 trích đoạn bổ sung; chỉ dẫn chú thích đã đối chiếu trong phạm vi tài liệu có chứng cứ, chưa chứng nhận toàn văn.

---

## 🚀 Trạng thái & Cập nhật Kỹ thuật Mới nhất

* **Corpus runtime (70.428 bản ghi chính / 70.417 searchable)**: ETL nhập dữ liệu từ hai dataset, có 39 bản công bố Công báo và hai trích đoạn án lệ đã đối chiếu; 1.746 trích đoạn bổ sung tra riêng. Bản corpus/chỉ mục trước khi mở rộng được giữ riêng trên máy. Hiệu lực và quan hệ đã đối chiếu chỉ bao phủ một phần.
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
