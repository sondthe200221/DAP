# Phương án GPU cloud — 2026-10-16

Người dùng xác nhận máy không có GPU phục vụ train và đề xuất Colab/Kaggle. Kiểm tra máy: Intel i5-8250U, khoảng 15,9 GiB RAM; Intel UHD 620/Radeon 520, không thấy NVIDIA CUDA.

## Điều chỉnh so với runbook

- Pha train chuyển sang GPU Colab/Kaggle. Chạy từng model riêng: PhoBERT classifier, reranker, NLI và Qwen QLoRA.
- Inference sản phẩm vẫn là quyết định riêng. Không mở public endpoint/tunnel từ notebook và không tự đưa câu hỏi người dùng lên cloud.
- Notebook `training/notebooks/VietLegal_Colab_Kaggle.ipynb` đã tạo, kiểm tra cú pháp; chưa chạy trên GPU cloud.
- Script train đã hỗ trợ checkpoint định kỳ và `--resume`. Cần lưu checkpoint trên storage bền vững, cùng model revision lock và dependency freeze.
- Không khẳng định GPU miễn phí luôn sẵn có hoặc model cụ thể luôn vừa VRAM; đo trên GPU thực được cấp.

## Trước khi chạy notebook

1. Hoàn tất dữ liệu reviewed và tập pilot/held-out tách biệt.
2. Chuẩn bị ZIP riêng có code + dữ liệu cần train; không có `.env`, API key, model/vector corpus không cần thiết.
3. Người dùng đăng nhập Colab/Kaggle và bật GPU. Chưa có session cloud được kết nối trong phiên làm việc này.
4. Chạy một job, kiểm tra loss/validation/trap test, lưu kết quả rồi mới chạy job tiếp.
5. Qwen adapter cần bước export/đánh giá riêng trước khi dùng Ollama.

## Giới hạn runtime laptop

Runbook giả định GPU 16GB; máy này không đáp ứng giả định đó. Không thể coi việc train cloud là đủ để chạy đồng thời Qwen-7B + Nemotron-8B BF16 + ba PhoBERT trên RAM 16GB.
Cần benchmark runtime CPU, quantization và lịch nạp model. Nếu đổi sang embedding nhẹ hơn thì phải re-embed corpus, tạo index/manifest mới; tuyệt đối không trộn với vector Nemotron sẵn có. Quyết định model runtime chưa được chốt bằng số đo.

Nguồn kỹ thuật:
- https://research.google.com/colaboratory/faq.html
- https://www.kaggle.com/docs/notebooks
- https://unsloth.ai/docs/get-started/fine-tuning-llms-guide
