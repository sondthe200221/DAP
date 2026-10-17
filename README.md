# DAP

VietLegal: chatbot tra cứu văn bản pháp luật doanh nghiệp/thương mại, dùng hai dataset `anle-toaan-gov-vn` và `phapdien-moj-gov-vn`.

## Trạng thái

Đây là bản phát triển, chưa phải sản phẩm hoàn thiện. Backend BM25, trích dẫn và giao diện đã có; các model học sâu chưa được huấn luyện/đánh giá đầy đủ. Notebook Colab/Kaggle có checkpoint/resume, cần dữ liệu đã thẩm định trước khi chạy.

ETL mới đối chiếu hash nhận 6.360 bản ghi theo phạm vi runbook. Baseline/index đã kiểm thử trước đó có 6.323 bản ghi. Nhãn án lệ còn cần xác minh. Xem [báo cáo trạng thái](mscai/vietlegal/reports/RUNBOOK_STATUS.md).

## Cấu trúc và chạy thử

- [Backend, ETL, kiểm thử và hướng dẫn chi tiết](mscai/vietlegal/README.md)
- [Giao diện Next.js](mscai/src/ui)
- [Notebook Colab/Kaggle](mscai/vietlegal/training/notebooks/VietLegal_Colab_Kaggle.ipynb)
- [Runbook triển khai](VietLegal-Runbook-Trien-Khai-Theo-Ngay.md)

Đặt hai thư mục dataset gốc bên ngoài repository. Repo không chứa parquet, vector index, weights, môi trường Python hoặc API key.

PowerShell, từ thư mục repo (cần Python 3.12 và uv):

```powershell
cd mscai/vietlegal
./setup.ps1 -DatasetRoot 'F:\DAP'
./.venv/Scripts/python.exe -m uvicorn vietlegal.api:app --host 127.0.0.1 --port 8023
```

Terminal khác, từ thư mục repo (cần Node.js/npm):

```powershell
cd mscai/src/ui
npm ci
$env:BACKEND_BASE_URL='http://127.0.0.1:8023'
npm run dev
```

Mở `http://localhost:5173/vietlegal`. Mặc định dùng trích đoạn từ nguồn; dense/model generation còn bị chặn bởi các điều kiện kiểm chứng. Các đường dẫn tuyệt đối trong báo cáo là dấu vết môi trường phát triển, cần thay bằng thư mục checkout của bạn.

Giao diện kế thừa mã từ dự án [r2ai-stage-1](https://github.com/aigurutinix/r2ai-stage-1), thư mục `mscai/src/ui`; backend VietLegal nằm riêng tại `mscai/vietlegal`.
