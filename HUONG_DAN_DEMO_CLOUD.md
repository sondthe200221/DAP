# Đưa VietLegal bản nâng cấp lên cloud miễn phí

Áp dụng cho bản sao `E:\SonDo\DAP\VietLegal-Upgrade`. Bản gốc và ngrok cũ giữ riêng.
Mã đã được kiểm tra trên máy; chỉ công bố demo sau khi các bước nghiệm thu cloud cuối tài liệu đạt.
Không tự chuyển gói Free sang dịch vụ tính phí khi hết tài nguyên.

## 1. Cách bố trí để vừa tài nguyên Free

- Render Free chạy giao diện Next.js và một backend FastAPI nhẹ: đăng nhập, lịch sử,
  memory, điều phối hội thoại, quyền tải hồ sơ, kiểm tra câu trả lời.
- Hugging Face ZeroGPU chạy Qwen2.5-7B-Instruct trên GPU; CPU của Space xử lý BM25,
  BGE-M3 và MiniLM, cùng worker nhập tài liệu. Backend Render gọi Space qua API Gradio có chữ ký.
- Supabase PostgreSQL lưu toàn bộ bản ghi nguồn, catalog, tài khoản, hội thoại và trạng thái nhập dữ liệu.
- Qdrant Cloud lưu các vector BGE-M3 đang có. Không embedding lại kho gốc.
- Bucket private của Supabase Storage hoặc R2 lưu tệp người dùng tải lên.

Render không nạp toàn bộ corpus/model vào RAM 512 MB. Bản cloud tạo lại một cache tìm
trong văn bản trên đĩa tạm của HF từ dữ liệu PostgreSQL. Đây là chỉ mục phụ có thể xây lại,
không phải nguồn dữ liệu chính hay vector NumPy/JSONL cũ. Nhờ vậy không nhập thêm bảng
tsvector khoảng 197 MB vào Supabase Free. Không xóa các bảng của bản local.

Hạn mức GPU tính theo tài khoản HF token của backend: mọi người demo dùng chung hạn mức đó.
Một lượt hỏi có nhiều lần gọi Qwen để hiểu yêu cầu, sinh và kiểm tra; chưa cam kết số lượt/ngày.
Render có thể ngủ, HF có thể chờ GPU/ngủ hoặc hết quota, worker có thể chậm xử lý khi Space ngủ.

## 2. Tạo các dịch vụ — người dùng thao tác

### Hugging Face

Mở https://huggingface.co/new-space, đặt tên `vietlegal-demo`, chọn **Public**, **Gradio**,
**Blank**, **ZeroGPU Free**. Tài khoản phải đáp ứng điều kiện ZeroGPU của HF.
Không chọn Docker/GPU riêng tính phí. Lưu link `https://huggingface.co/spaces/<owner>/vietlegal-demo`.
Mã Space public; secrets/hồ sơ không nằm trong gói mã.

### Qdrant Cloud

Mở https://cloud.qdrant.io, tạo **Free Cluster** tên `vietlegal-demo`.
Với cluster đã tạo ở Oregon thì giữ nguyên, không tạo thêm cluster trùng.
Lưu **Cluster URL** và **Database API key** riêng trên máy. Cần key đọc/ghi dữ liệu trong
cluster, không dùng key quản lý tài khoản cloud thay cho database key.
Không tự tạo collection bằng tay: script sẽ tạo đúng kích thước, khoảng cách và payload index.

### Supabase

Mở https://supabase.com/dashboard, tạo project riêng `vietlegal-demo` trong tổ chức Free.
Lưu mật khẩu database trên máy. Có thể tắt **Enable Data API** vì backend dùng PostgreSQL trực tiếp.
Không cần liên kết repository GitHub ở màn hình tạo project.

Sau khi project sẵn sàng, bấm **Connect**, chọn **Session pooler**, lấy URI PostgreSQL
cổng **5432** và thêm `sslmode=require` nếu chưa có. Thay chỗ giữ mật khẩu trong URI bằng
mật khẩu thật; ký tự đặc biệt phải được URL-encode. Không gửi URI này vào chat.
Không dùng Transaction pooler cổng 6543: khóa hội thoại cần giữ cùng phiên PostgreSQL.

Trong **Storage**, tạo bucket **private** tên `vietlegal-files`. Lấy S3 endpoint, region,
access key và secret key từ cấu hình S3 của project. Các khóa này chỉ đặt ở backend/worker.
Không cần dùng Cloudinary hoặc tạo R2 nếu đã dùng Supabase Storage phù hợp hạn mức.

## 3. Nhập cấu hình kín trên máy

Chạy bằng cách bấm đúp `Configure-VietLegal-Cloud.cmd` tại thư mục bản nâng cấp,
hoặc PowerShell:

```powershell
& 'E:\SonDo\DAP\VietLegal-Upgrade\Configure-VietLegal-Cloud.ps1'
```

Nhập lần lượt URI Supabase, Qdrant URL/key, HF Space dạng `<owner>/vietlegal-demo`,
HF token có quyền READ Space, và cấu hình bucket. Mã bí mật được nhập ẩn.
Ở HF, tạo token tại https://huggingface.co/settings/tokens. Không gửi token vào chat.
Origin giao diện Render có thể bổ sung sau khi tạo service; chỉ nhập origin HTTPS, không thêm `/vietlegal`.
Chạy lại công cụ để bổ sung; Enter giữ giá trị cũ. Khóa chữ ký giữa Render/HF được tạo tự động.

Tệp cấu hình nằm trong `mscai\vietlegal\data\runtime\cloud-private`:

- `cloud-config.json`: dùng cho các lệnh chuyển dữ liệu/kiểm tra trên máy.
- `huggingface.env`: các biến cần nhập vào **Secrets** của Space.
- `render-api.env`: các biến cần nhập vào **Environment** của backend Render.

Toàn bộ thư mục này bị Git bỏ qua. Không upload các tệp đó vào mục Files của Space,
không đưa vào ZIP công khai và không gửi nội dung vào chat. Công cụ không đổi `private-config.json` của bản local.

## 4. Chuyển kho gốc — có thể tự động sau khi cấu hình xong

Chạy từ `E:\SonDo\DAP\VietLegal-Upgrade\mscai\vietlegal`:

```powershell
& '.\.venv\Scripts\python.exe' scripts/migrate_cloud_free.py
```

Script chỉ nhập snapshot công khai 70.428 bản ghi, catalog và 184.914 vector BGE cũ.
Không chuyển tài khoản, mật khẩu, hội thoại thử hoặc hồ sơ riêng của bản local.
Kiểm tra count, toàn bộ mapping và mẫu vector trước khi kích hoạt release.
Không chạy hai importer cùng lúc. Nếu gián đoạn, kiểm tra log rồi chạy lại cùng release;
script kiểm tra nhận dạng và dùng ID ổn định. Không xóa collection để thử lại tùy tiện.

Đo dung lượng database thực tế sau import. Ước lượng từ bản local cho phương án này khoảng
289 MB trước phần nền Supabase và tăng trưởng; chưa thay thế số đo của project cloud.
Qdrant Free cũng phải đo thực tế bộ nhớ/đĩa, thời gian truy xuất và dung lượng còn lại.

Tạo tài khoản quản trị riêng trên database cloud:

```powershell
$env:VIETLEGAL_PRIVATE_CONFIG_FILE='E:\SonDo\DAP\VietLegal-Upgrade\mscai\vietlegal\data\runtime\cloud-private\cloud-config.json'
& '.\.venv\Scripts\python.exe' scripts/create_upgrade_user.py demo-admin --admin
Remove-Item Env:\VIETLEGAL_PRIVATE_CONFIG_FILE
```

Mật khẩu nhập ẩn, tối thiểu 12 ký tự. Đăng ký công khai mặc định tắt.

## 5. Đưa mã lên Hugging Face

Sau khi cấu hình đủ, có thể tự động upload mã và Secrets bằng lệnh sau. Công cụ hỏi riêng
HF token có quyền WRITE đúng Space, không lưu token WRITE; không tạo hoặc đổi phần cứng.

```powershell
& 'E:\SonDo\DAP\VietLegal-Upgrade\Deploy-VietLegal-HF.ps1'
```

Launcher tự tạo gói source mới, kiểm tra rồi tải lên Space hiện có. Không cần chạy lại
nếu phiên triển khai hiện tại đã hoàn thành và Space đang Running.

Nếu muốn thao tác bằng giao diện, làm theo các bước dưới đây.

Gói source được tạo bằng `scripts/build_free_cloud_bundle.py`; không dùng ZIP dữ liệu cũ.
Giải nén gói mới được công cụ tạo, mở Space → **Files → Add file → Upload files**,
tải các thư mục/tệp *bên trong* gói lên gốc Space. Không upload nguyên tệp ZIP rồi chờ nó tự giải nén.
Ở gốc phải nhìn thấy `app.py`, `bootstrap.py`, `requirements.txt`, `config.cloud-free.yaml`,
`vietlegal/`, `scripts/`, `deploy-assets/` và `README.md`.

Trước khi chạy đầy đủ, vào **Settings → Variables and secrets**, nhập các biến trong
`huggingface.env` bằng **Secrets**. Không công khai API key dưới dạng Variable thường.
Kiểm tra hardware vẫn là **ZeroGPU Free** rồi chờ **Running**.
Lần đầu tải Qwen, BGE, MiniLM nên có thể lâu; model BGE phải đúng digest của chỉ mục cũ.
GPU/cloud startup, mức RAM đỉnh và tốc độ thực tế vẫn cần nghiệm thu; không coi build xong là demo đã đạt.

## 6. Đưa backend và giao diện lên Render

Render cần đọc mã bản nâng cấp từ một nhánh GitHub đã chuẩn bị. Nhánh làm việc hiện tại là
`upgrade/conversational-rag`; không thay `main` hoặc bản cũ. Khi chưa push, service Render
chưa lấy được các tệp mới. Việc chọn nhánh/push sẽ được xác nhận với chủ dự án trước khi công bố.

Trong Render Dashboard, tạo **Blueprint** từ đúng repository/nhánh, dùng `render.yaml` ở gốc.
Blueprint có hai web service Free, không có background worker tính phí:

- `vietlegal-api`: Dockerfile `deploy/Dockerfile.api-free`, health check `/healthz`.
  Nhập cấu hình từ `render-api.env`; giữ `VIETLEGAL_COOKIE_SECURE=true`, đăng ký công khai tắt.
- `vietlegal-ui`: Dockerfile `deploy/Dockerfile.ui`. Đặt `BACKEND_BASE_URL` là URL HTTPS của
  `vietlegal-api`, và `BACKEND_ALLOWED_HOSTS` là hostname của API, không có `https://` hoặc đường dẫn.

Sau khi Render cấp URL UI, đặt `VIETLEGAL_PUBLIC_ORIGINS` của API bằng origin UI đó,
ví dụ `https://ten-ui.onrender.com`; không thêm `/vietlegal`. Bổ sung lại vào cấu hình kín.
Deploy API rồi UI. Không sử dụng `deploy/render-paid-reference.yaml` cho phương án này.
Hai service dùng chung quota giờ miễn phí của workspace, không phải mỗi service có quota riêng.
Không gắn thẻ thanh toán/bật tự nâng gói chỉ để vượt giới hạn demo.

## 7. Nghiệm thu trước khi gửi link

Kiểm tra cấu hình và kết nối (không tự gọi GPU sinh câu trả lời):

```powershell
& '.\.venv\Scripts\python.exe' scripts/check_cloud_readiness.py --private-config data/runtime/cloud-private/cloud-config.json --live --report reports/upgrade/cloud-live-readiness.json
```

Cần xác nhận: 70.428 bản ghi, 70.417 mục tìm kiếm, 184.914 vector, BGE-M3 1024 chiều,
Qwen đúng profile HF. Sau đó test trực tiếp trên UI cloud:

1. Đăng nhập, chào hỏi, hỏi một tình huống còn thiếu thông tin.
2. Hỏi “Cổ đông phổ thông của công ty cổ phần có quyền gì?”, rồi hỏi tiếp về quyền cổ tức.
3. Hỏi bản không dấu, kiểm tra trace có BM25 → BGE → RRF → MiniLM và câu trả lời dẫn đúng nguồn.
4. Hỏi án lệ không tồn tại và câu ngoài phạm vi; không được tạo căn cứ giả.
5. Tải một hồ sơ giả lập, chờ xử lý, hỏi thông tin trong hồ sơ; đăng nhập tài khoản khác
   kiểm tra không thấy hồ sơ đó. Không dùng hồ sơ khách hàng thật để thử nghiệm ban đầu.
6. Tìm văn bản, mở đúng điều và thử một mục đọc theo sửa đổi đã chuẩn bị.
7. Kiểm tra lỗi hết GPU quota không làm mất hội thoại, khởi động lại không làm mất dữ liệu cloud.

Chỉ khi các bước trên đạt mới gửi URL `https://<ten-ui>.onrender.com/vietlegal` để demo.
Tắt máy cá nhân rồi thử lại URL là bước xác nhận hệ thống không còn phụ thuộc ngrok/máy cá nhân.

## Giới hạn phải trình bày đúng

Đây là demo Free, không phải cam kết vận hành thương mại liên tục. GPU dùng chung,
quota có giới hạn và dịch vụ có thể ngủ. Qwen trên HF dùng bản Transformers BF16,
khác định dạng GGUF của Ollama local nên cần chấm lại đầu ra; tokenizer/model gốc được ghim phiên bản.
Chưa có OCR cho PDF scan; memory đang giới hạn cửa sổ; chưa có đầy đủ vòng đời pháp lý
cho mọi phiên bản văn bản mới. Các kiểm thử kỹ thuật không chứng nhận tính đúng pháp lý mọi câu trả lời.

Nguồn chính thức: [HF ZeroGPU](https://huggingface.co/docs/hub/spaces-zerogpu),
[Render Free](https://render.com/docs/free),
[Qdrant Free cluster](https://qdrant.tech/documentation/cloud/create-cluster/),
[Supabase PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres).
