# BGE-M3 cho snapshot nhập từ máy khác — 29/10/2026

Cập nhật 30/10/2026: build hoàn tất **184.914 đoạn**, HTTP và SSE đạt; cấu hình
mặc định đã chuyển sang BGE-M3 + Qwen. Kiểm tra live xác nhận 70.428 bản ghi,
70.417 searchable và 1.746 trích đoạn bổ sung. Các đoạn mô tả chuyển cấu hình
bên dưới ghi lại cơ chế đã dùng, không phải một job vẫn đang chờ.

## Quyết định và trạng thái

Theo yêu cầu người dùng, thay dense embedding Potion bằng BGE-M3 cho cả tài liệu
và câu hỏi. Giữ Qwen2.5-7B Q4_K_M để sinh câu trả lời. Các chức năng PhoBERT
được giữ dưới feature flag; chưa bật khi chưa có checkpoint đã huấn luyện.

ZIP Drive đã xác minh có 70.428 bản ghi, trong đó 70.417 đủ điều kiện tìm kiếm.
SHA256 records: `045338cc6721ffe8e47db3921da5c531fb7deb073a3a7dacbeffcb7175cac41c`.
Nguồn đã gồm các điều chính thức và hai trích đoạn án lệ nên cấu hình nhập
đặt `official_laws: []`, `official_precedents: []` để không ghép trùng.
Các registry, edition, provision rules tiếp tục được đối chiếu bằng mã hiện tại.
1.746 trích đoạn bổ sung và 39 công bố được nạp từ `official/` trong repository.

`config.bge.yaml` là cấu hình đích; `config.full.yaml` giữ baseline Potion với
cùng snapshot đầy đủ. Không trộn vector BGE, Potion hoặc Nemotron.

## Phân bổ máy i5-14500, RAM 32 GB, RTX 3050 6 GB

- Nhúng offline: BGE-M3 qua Ollama, GPU, batch 32, checkpoint sau mỗi batch.
- Nhúng câu hỏi: cùng artifact BGE-M3, CPU (`num_gpu: 0`), vector 1.024 chiều,
  L2 normalized, không prefix. API chỉ gọi Ollama loopback, không tải model lúc hỏi.
- BM25, dense similarity và MiniLM reranker chạy CPU.
- Qwen2.5-7B Q4_K_M chạy qua Ollama, context 4.096, tối đa 768 token đầu ra.
- PhoBERT classifier/NLI: chuẩn bị checkpoint rồi đo từng chức năng trên CPU.
  PhoBERT reranker nếu bật sẽ thay MiniLM; không nạp cả hai reranker cùng lúc.
  Cả ba hiện tắt, không coi model pretrained chưa fine-tune là checkpoint tác vụ.

## Ghim model và ranh giới đoạn

BGE Ollama tag `bge-m3:567m`, digest:
`7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab`.
Đây là content digest Ollama, không phải revision Hugging Face của weights.
Tokenizer BAAI/bge-m3 revision `5617a9f61b028005a4858fdac845db406aefb181`.
Artifact manifest lưu hash tokenizer; mỗi batch kiểm tra digest model local.

Đoạn thân tối đa 256 token BGE, overlap 32; header tối đa 64 token.
Giữ offset nguyên văn, không giới hạn số ký tự thay cho token khi tạo vector.
Ollama nhận `truncate: false`; input vượt context gây lỗi thay vì âm thầm cắt.
Truy vấn hỗ trợ context 8.192; đoạn tài liệu dùng 512.

Đây vẫn là retrieval theo đoạn, không tự khôi phục mọi điều kiện/ngoại lệ liên
quan. Bước hoàn thiện context cho LLM cần đánh giá riêng; giới hạn đoạn sinh
hiện vẫn là 1.000 ký tự. NLI chưa bật, L1 chỉ kiểm tra danh tính mã nguồn.

## Xây và tiếp tục sau gián đoạn

Từ `mscai/vietlegal`, sau khi Ollama có BGE và corpus đã được nhập:

```powershell
./.venv/Scripts/python.exe scripts/prepare_bge.py
$env:VIETLEGAL_CONFIG=(Resolve-Path config.bge.yaml).Path
./.venv/Scripts/python.exe scripts/build_bge_index.py --output data/bge-m3-full-20261029 --batch-size 32 --num-gpu 99
```

Lệnh build có thể chạy lại để tiếp tục từ checkpoint. Không chạy hai builder
đồng thời cho cùng đường dẫn. Nếu model/corpus/input view đổi, builder từ chối
checkpoint cũ. Thư mục `.building` chưa được runtime sử dụng; chỉ index hoàn
chỉnh mới có đường dẫn cuối. Index kiểm tra snapshot, artifact, checksum,
dimension, ánh xạ ID, offset và các nguồn bị chặn trước khi phục vụ.

Trong phiên triển khai này log ở `data/bge-build.log`, lỗi ở
`data/bge-build-error.log`; checkpoint ở
`data/bge-m3-full-20261029.building/checkpoint.json`.

## Chuyển cấu hình có điều kiện

Tiến trình `activate_bge_when_ready.py` đã hoàn tất. Nó kiểm tra candidate
trên cổng 8024, xác nhận số bản ghi/model/dimension/phụ lục và chạy smoke LLM.
Chỉ khi đạt mới thay cấu hình mặc định, dừng đúng launcher do phiên chat tạo
và khởi động lại ứng dụng trên cổng 8023/5173. Nếu config bị sửa trong lúc build
hoặc launcher đổi danh tính, không tự ghi đè/dừng tiến trình khác.

Trạng thái: `data/runtime/bge-activation.json`. Báo cáo HTTP:
`reports/bge_ollama_smoke.json`. Backup cấu hình trước chuyển:
`data/runtime/config-before-bge-20261029.yaml`. Nếu khởi động mới lỗi, helper
khôi phục cấu hình cũ và thử chạy lại launcher cũ; cần xem log rollback.

Kiểm thử kỹ thuật không chứng nhận chất lượng pháp lý. Sau khi chuyển cần
đánh giá retrieval trên bộ câu hỏi độc lập, đánh giá đúng căn cứ/phiên bản,
ngoại lệ và chất lượng câu trả lời trước khi mở rộng hoặc fine-tune PhoBERT.

## Tài liệu model

- https://huggingface.co/BAAI/bge-m3
- https://ollama.com/library/bge-m3

## Tái lập trên máy khác

GitHub chỉ chứa mã, cấu hình và báo cáo. Corpus, chỉ mục và weights không được
commit. Với profile nhập snapshot, không chạy `setup.ps1` như một bước thay thế
cho chuyển dữ liệu: script đó phục vụ ETL dataset gốc vào `data/processed`.

Từ `mscai/vietlegal`, sau khi cài Python 3.12, uv, Node.js và Ollama:

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --extra test --extra cpu-retrieval
```

Giải nén gói snapshot đã xác minh vào `data/imported-70428-20261029/`, giữ tên
`records.jsonl`, `manifest.json` và `SHA256SUMS`. Hash records phải khớp giá trị
đã ghi ở đầu tài liệu. Không cộng thêm các file `official_laws` vào snapshot
này: chúng đã có trong gói. Những thành phần bổ sung khác lấy từ repository.

```powershell
ollama pull bge-m3:567m
ollama pull qwen2.5:7b
$env:VIETLEGAL_CONFIG=(Resolve-Path config.yaml).Path
./.venv/Scripts/python.exe scripts/prepare_bge.py
./.venv/Scripts/python.exe scripts/ensure_cpu_assets.py
```

Lệnh ensure tải MiniLM nếu thiếu và nhúng BGE trên CPU nếu chưa có index.
Muốn dùng GPU cho lần nhúng offline, thay bước ensure bằng lệnh build GPU ở
trên rồi chạy ensure để xác minh. Không chạy hai builder trên cùng output.
Có thể chuyển index/model artifacts từ máy cũ, nhưng runtime vẫn kiểm tra
hash và tính tương thích. Model Ollama digest phải khớp artifact đã dùng để
nhúng; nếu tag upstream thay đổi, phải chọn artifact đúng hoặc xây index mới.

Cài giao diện: chạy `npm ci` trong `mscai/src/ui`. Sau đó chạy
`Start-VietLegal.ps1 -NoBrowser` từ repository root. Kiểm thử live:
`python scripts/smoke_ollama.py`. Không chạy lại helper activation với PID cũ
trên máy khác; helper đó chỉ dành cho lần chuyển có kiểm soát trong phiên này.
