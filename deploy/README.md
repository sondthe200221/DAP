# Triển khai VietLegal bản nâng cấp

Phương án được chọn: Hugging Face ZeroGPU Free cho Qwen và phần xử lý nặng;
Render Free cho backend nhẹ/UI; Supabase PostgreSQL/Storage và Qdrant Cloud cho dữ liệu.

Làm theo [hướng dẫn demo cloud](../HUONG_DAN_DEMO_CLOUD.md). Đây là hướng dẫn hiện hành.

- `render.yaml` ở gốc: hai web service Free, không tạo background worker tính phí.
- `Dockerfile.api-free`: backend không nạp corpus hay PyTorch/ONNX.
- `Dockerfile.ui`: giao diện và proxy cùng nguồn để giữ cookie đăng nhập.
- `hf-zerogpu/`: template Space Gradio; gói source chỉ được tạo từ allowlist, không chứa secrets.
- `requirements-api-free.lock`, `hf-zerogpu/requirements.lock`: đã giải phụ thuộc Linux.
- `compose.yaml`: phương án database trên máy tự quản lý, không cần dùng khi đã chọn cloud quản lý.
- `Dockerfile.api`, `model-service/`, `render-paid-reference.yaml`: tài liệu phương án có phí;
  không dùng để triển khai ngân sách 0 đồng.

Chưa coi cloud hoàn tất cho đến khi nhập dữ liệu, chạy Qwen GPU thật và thử toàn bộ luồng
trên URL công khai. Không đưa thư mục data/runtime, khóa, mật khẩu hoặc hồ sơ riêng lên GitHub.
