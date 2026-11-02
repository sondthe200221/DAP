**Demo VietLegal từ máy đang chạy ứng dụng**

**Sau khi tắt máy rồi bật lại:** mở Ollama nếu chưa tự chạy, vào thư mục repository và mở `Start-VietLegal.cmd`. Giữ cửa sổ này chạy và chờ dòng `VietLegal ready`. Sau đó mở `Start-VietLegal-Demo.cmd` để nhận link Internet đã kiểm tra mật khẩu. Truy cập riêng trên máy chủ dùng `http://127.0.0.1:5173/vietlegal`. Không cần nhập lại Authtoken mỗi lần vì mã đã lưu trên máy. Không cần chạy lại setup hoặc xây embedding. Hệ thống hiện chưa đăng ký tự khởi động cùng Windows.

Ngrok tạo đường truy cập HTTPS tới ứng dụng trên máy này. Model và dữ liệu vẫn nằm trên máy này. Máy phải bật, không ngủ, có mạng; VietLegal, Ollama và ngrok cần tiếp tục chạy trong buổi demo. Việc này độc lập với phương án đóng gói GitHub + dữ liệu/model trên Drive sau này.

Lần đầu, lấy [Authtoken trong tài khoản ngrok](https://dashboard.ngrok.com/get-started/your-authtoken), rồi chạy tại repository root:

```powershell
.\Configure-VietLegal-Ngrok.ps1
```

Dán mã vào chỗ nhập ẩn. Không dùng mật khẩu đăng nhập tài khoản thay cho mã kết nối. Mã lưu tại `mscai/vietlegal/data/runtime/ngrok-demo/agent.yml`, được Git bỏ qua cùng toàn bộ `data/`.

Khởi động VietLegal như bình thường, rồi mở demo:

```powershell
.\Start-VietLegal-Demo.ps1 -Check
.\Start-VietLegal-Demo.ps1
```

Công cụ chuyển tiếp cổng giao diện 5173. Backend và Ollama vẫn ở loopback, không được tạo endpoint Internet riêng. Cổng vào yêu cầu tài khoản demo riêng bằng [HTTP Basic Auth của ngrok](https://ngrok.com/docs/gateway/traffic-policy/actions/basic-auth); mật khẩu demo được tạo ngẫu nhiên, không dùng mật khẩu tài khoản ngrok. Các đường dẫn ngoài trang VietLegal, tài nguyên giao diện và API pháp lý bị từ chối.

Chỉ công bố link sau khi công cụ xác nhận: không đăng nhập bị từ chối, đăng nhập đúng mở được trạng thái dữ liệu 70.428 bản ghi. Thông tin người xem tại `data/runtime/ngrok-demo/viewer-credentials.json`; link và PID tại `status.json`. Đây là dữ liệu riêng trên máy, không đưa vào GitHub hoặc gói Drive chuyển cho người chạy demo khác.

Gửi người xem link đầy đủ có `/vietlegal`, tài khoản và mật khẩu **demo**. Nếu ngrok hiển thị trang giới thiệu trước khi vào ứng dụng, người xem kiểm tra link và chọn Visit Site. Người xem chỉ cần trình duyệt; người xem không cần tải model. Khả năng phục vụ và tốc độ vẫn phụ thuộc máy chủ; các ca hỏi đã kiểm tra chưa chứng nhận sản phẩm nhiều người dùng hoặc chất lượng pháp lý.

Kết thúc buổi demo:

```powershell
.\Stop-VietLegal-Demo.ps1
```

Lệnh chỉ dừng ngrok do dự án mở, kiểm tra danh tính tiến trình trước khi dừng; không dừng VietLegal hoặc Ollama. Không cần tắt bảo vệ Windows. Nếu bản tải trực tiếp bị Windows chặn, dùng bản [Microsoft Store được ngrok khuyến nghị](https://ngrok.com/download/windows).

Đợt kiểm tra link thực tế và phản hồi qua Internet được lưu tại `reports/ngrok_demo_20261102/verification.json`. Không có token hoặc mật khẩu trong báo cáo này.
