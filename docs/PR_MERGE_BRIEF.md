# Brief để merge vào dev

Nguồn: `codex/dev-interview-sidebar-ux` → đích: `dev`. Đã đồng bộ `origin/dev` tại `af036e5`, giữ thay đổi huy hiệu/streak và gỡ hỏi tiếp của nhóm.

- Phỏng vấn: **Lưu và thoát** giữ phiên để tiếp tục; **Thoát không lưu** bỏ phiên dở, lần bắt đầu sau có ID mới từ câu 1. Các câu đã nộp vẫn được giữ trong lịch sử.
- Kho câu hỏi: tag/lọc đã làm–chưa làm, tab lịch sử trả lời riêng từng câu/tài khoản, mở bài và kết quả.
- UI: tiến độ chấm theo số câu thực, khôi phục icon SVG; đề bài full width, code tô màu/số dòng theo đề gốc, code/ràng buộc 60/40; cài đặt nhanh và đăng xuất trong menu user.
- Startup: sửa EN closure question/rubric sang version 2 để tránh conflict; không ghi đè rubric cũ, không xóa database. Không đổi công thức chấm hoặc cấu hình deploy.

Kiểm thử: **70 Python + 110 JavaScript + 7 nhóm browser** đạt; desktop/mobile 320/390/1440 px, VI/EN, sáng/tối, lỗi và thử lại. AI dùng fixture, chưa kiểm thử provider thật.

Sau khi review và CI đạt, chuyển PR khỏi Draft rồi merge vào `dev`. Merge sẽ kích hoạt workflow deploy GCP hiện có; không cần reset database. Sau deploy, kiểm tra health và thử một phiên với provider thực tế.

Ảnh: [khung code 60/40](assets/interview-ux/reference-code.png), [icon và tiến độ chấm](assets/interview-ux/grading-loading.png).
