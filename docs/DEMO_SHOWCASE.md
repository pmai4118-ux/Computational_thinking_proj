# Dữ liệu demo showcase

Tạo một database fixture riêng với tài khoản demo, 8 phiên phỏng vấn (một phiên chẩn
đoán ban đầu và bảy phiên tiêu chuẩn), 2 phiên luyện tập từng kỹ năng, câu trả lời
minh họa, đánh giá offline, achievement và ngày hoạt
động được lùi lại để dashboard có lịch sử xem được ngay.

## Tạo dữ liệu

Chạy từ thư mục gốc repo trên PowerShell:

```powershell
$env:EVALUATION_PROVIDER = "fixture"
$env:DATABASE_PATH = ".local/interview-demo-showcase.sqlite3"
$env:DEMO_ACCOUNT_EMAIL = "demo@interviewus.test"
$env:DEMO_ACCOUNT_PASSWORD = "Mango-Cedar-Lantern-94!"
uv run --locked python scripts/seed_demo_showcase.py
```

Script chỉ tạo dữ liệu khi tài khoản trong database đích chưa có phiên nào. Nếu
database đã có lịch sử, script dừng để tránh ghi đè; dùng một `DATABASE_PATH` mới
để tạo lại showcase. SQLite database, khóa đăng nhập local và hồ sơ tài khoản vẫn
nằm trong `.local/`, không đưa vào Git.

## Mở ứng dụng

Giữ nguyên bốn biến môi trường ở trên và chạy:

```powershell
uv run --locked uvicorn source.main:create_app --factory --host 127.0.0.1 --port 8000
```

Đăng nhập tại `/auth/login` bằng email và mật khẩu ở trên. Dữ liệu chấm điểm dùng
fixture offline; giao diện sẽ gắn nhãn **Dữ liệu minh họa**. Câu trả lời, điểm số,
ngày hoạt động và thời điểm nhận achievement đều là dữ liệu tổng hợp cho demo,
không đại diện cho kết quả của người học thật.
