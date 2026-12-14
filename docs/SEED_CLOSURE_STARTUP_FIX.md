# Sửa xung đột rubric EN khi khởi động

Nguyên nhân: `prog.c02.closure_late_binding.en.v1` đã thay nội dung rubric nhưng seed vẫn khai báo question/rubric version 1. Database cũ giữ bản 1 khác nội dung, vì vậy import tất định phải chặn việc ghi đè.

Sửa: dùng version 2 cho question và rubric EN; cập nhật tham chiếu trong `question_families.json`. Giữ nguyên ID và nội dung, giữ cơ chế chặn conflict, không xóa database hoặc bài làm. Bản 1 tiếp tục phục vụ phiên/bài cũ.

Kiểm thử: database mới; database chỉ có bản 1 cũ; database có cả bản 1 và 2; khởi động hai lần; giữ nguyên bài nộp/rubric cũ; đồng bộ VI/EN. Kiểm chứng thêm trên snapshot database đang báo lỗi, không gọi AI thật.

Kết quả: 21 kiểm thử seed/song ngữ/quyền sở hữu đạt. Snapshot khởi động `/health` 200; lần sync sau không thay đổi gì. So sánh toàn bộ hàng của sessions, answers, evaluations, answer_drafts và từng rubric đã tồn tại đều giữ nguyên. Chỉ version 2 được kích hoạt cho phiên mới; version 1 vẫn đọc được cho lịch sử.
