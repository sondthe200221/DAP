---
title: VietLegal Demo Worker
emoji: ⚖️
colorFrom: green
colorTo: blue
sdk: gradio
sdk_version: 6.31.0
python_version: '3.12'
app_file: app.py
startup_duration_timeout: 1h
---

# VietLegal Demo Worker

Chọn phần cứng **ZeroGPU Free** trong Settings. Cấu hình này không tự chuyển sang GPU tính phí.
Qwen2.5-7B-Instruct chạy bằng PyTorch trên GPU; BM25, BGE GGUF và MiniLM chạy trên CPU của Space.
PostgreSQL/Qdrant/object storage nằm ngoài Space. Không lưu dữ liệu nghiệp vụ lên đĩa tạm của Space.

API Gradio `/rpc` xác minh chữ ký trước khi gọi GPU. Mọi lượt từ backend dùng chung hạn mức
của HF token đã cấu hình; không phải mỗi người truy cập web đều được thêm 5 phút riêng.

Gói này được tạo bằng `scripts/build_free_cloud_bundle.py`. Chỉ upload nội dung bên trong gói HF,
không upload cả dự án, thư mục data, private-config, model weights hay hội thoại cũ.
Hướng dẫn đầy đủ trong `HUONG_DAN_DEMO_CLOUD.md` của bản nâng cấp.
