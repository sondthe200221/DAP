# Hồ sơ thẩm định nhãn án lệ

**Cập nhật:** Codex đã đối chiếu cả 9 hồ sơ. Đọc [kết quả và nguồn chứng minh](ASSESSMENT.md): 3 nhãn sai, 5 bản khớp văn bản nguồn, 1 bản khớp sơ bộ. `decisions.json` ghi rõ thẩm định do AI, không phải người dùng. Không còn yêu cầu người dùng tự kiểm tra toàn bộ danh sách dưới đây. Các hướng dẫn điền thủ công bên dưới chỉ dùng nếu có người bổ sung đánh giá độc lập.

Các số án lệ dưới đây là nhãn từ dataset, chưa được xác nhận.
Đối chiếu số quyết định, tòa án, ngày xét xử và nội dung với bản án lệ công bố chính thức; chỉ trùng số quyết định là chưa đủ.
Không sửa trường reviewed khi chưa kiểm tra. Có thể ghi reject hoặc unresolved nếu nguồn không khớp/không truy cập được.

| Tệp | Nhãn dataset | Quyết định nguồn |
|---|---|---|
| [case-01.md](case-01.md) | 44/2021/AL | 10/2021/KDTM-GĐT |
| [case-02.md](case-02.md) | 67/2023/AL | 40/2021/DS-GĐT |
| [case-03.md](case-03.md) | 67/2023/AL | 40/2021/DS-GĐT |
| [case-04.md](case-04.md) | 53/2022/AL | 4/2021/HNGĐ-GĐT |
| [case-05.md](case-05.md) | 86/2026/AL | 5/2022/KDTM-TT |
| [case-06.md](case-06.md) | 82/2025/AL | 2/2022/HNGĐ-GĐT |
| [case-07.md](case-07.md) | 74/2025/AL | 116/2023/HS-PT |
| [case-08.md](case-08.md) | 87/2026/AL | 30/2023/KDTM-GĐT |
| [case-09.md](case-09.md) | 84/2026/AL | 6/2024/DS-GĐT |

## Cách trả kết quả

Điền `decisions.json`: reviewer, decision (approve/reject/unresolved), URL bản án lệ chính thức và các trường đối chiếu. Giữ unresolved nếu chưa đủ căn cứ.
Tệp này chỉ ghi nhận thẩm định, chưa tự động thay dữ liệu runtime. Bước nhập kết quả sẽ kiểm tra tính đầy đủ trước khi bật lại bản ghi.

SHA-256 corpus đầu vào: `f79f5b69f3eccb7554828cf394f3e9b258050823f40b7ba9f7c778b5aa37b956`
Số bản ghi corpus: 6360; số hồ sơ cần đối chiếu: 9.
