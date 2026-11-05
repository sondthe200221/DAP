---
title: VietLegal model service
sdk: docker
app_port: 7860
startup_duration_timeout: 1h
---

Dịch vụ model riêng cho VietLegal. Tải đúng ba tệp trong thư mục này
(`Dockerfile`, `server.py`, `README.md`) vào một Docker Space.

Đặt secret `VIETLEGAL_MODEL_API_KEY` ngẫu nhiên dài ít nhất 32 ký tự; dùng cùng
giá trị trong secrets của API/worker. Ollama không được công bố trực tiếp.
Chọn GPU và RAM đủ chạy Qwen2.5 7B; cần build/chạy đo thực tế trước khi nghiệm thu.
BGE-M3 chạy CPU trong dịch vụ này để nhường VRAM cho Qwen.

Nếu có persistent storage, đặt `OLLAMA_MODELS` vào đường dẫn volume đã cấp quyền
ghi cho UID 1000. Mặc định `/models` không bền qua việc tạo lại container;
khởi động lại có thể cần tải lại model. `/healthz` chỉ sẵn sàng sau khi kiểm tra
đúng digest của cả hai model.

Nguồn cấu hình Space: https://huggingface.co/docs/hub/spaces-config-reference
