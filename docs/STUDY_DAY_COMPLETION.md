# Hoàn thành bài học và chuyển ngày học

- Giữ vị trí nhiệm vụ trong lịch khi đánh dấu tiến độ; bài làm trước lịch hiển thị Đã hoàn thành ở tuần/buổi đã xếp, không bổ sung vào hôm nay.
- Chỉ phân bổ lại lịch khi tạo/áp dụng kế hoạch hoặc đổi quỹ giờ/ngày học. Kế hoạch cũ được bổ sung chữ ký lịch ở lần lưu tiếp theo.
- Lưu chỉ số buổi hiện tại cùng kế hoạch. Khi tất cả nhiệm vụ hiện tại đã xong, hiện Sang học ngày tiếp theo nếu còn buổi chưa hoàn thành. Không tự đánh dấu nhiệm vụ buổi tiếp.
- API chuyển buổi kiểm tra chủ sở hữu, plan_id, chỉ số buổi, trạng thái hoàn thành và ghi CAS để tránh chuyển hai lần do click kép.
- Chúc mừng có minh họa SVG, nội dung gọn và pháo hoa ngắn, không chiếm focus. Thông báo bài học chỉ xuất hiện sau lưu thành công; ngày học hoàn thành dùng thông báo ưu tiên. Tải lại không liên tục phát hiệu ứng.
- Tôn trọng prefers-reduced-motion. Trạng thái đã học do người dùng đánh dấu không được coi là năng lực đã xác minh.

Kiểm tra: làm trước lịch không thay nhiệm vụ hôm nay; hoàn tất buổi rồi chuyển và reload; từ chối chuyển sớm/click kép/tài khoản khác; bỏ hoàn thành; thông báo sau lưu và responsive/reduced motion.

Theo yêu cầu bổ sung: lịch chia theo số nhiệm vụ thực và số tuần/buổi, không chia theo tổng số phút. Gộp các phần của cùng nhiệm vụ trước khi phân bổ. Bỏ thời lượng trong popup tuần/hôm nay; số phút còn trong dữ liệu chỉ để tham khảo. Thay đổi số tuần/ngày tạo chữ ký lịch mới, khiến các tuần được phân lại.

## Hợp đồng cập nhật

- active_plan thêm schedule_signature, schedule_basis=tasks, study_day_index, daily_completed và next_study_day (index/week/day hoặc null).
- POST /api/learning-paths/next-study-day?language=...&plan_id=...&day_index=... chỉ chuyển sau khi xong toàn bộ việc của buổi hiện tại. Mã 409 khi kế hoạch/chỉ số cũ, còn việc chưa xong hoặc không còn buổi tiếp. Ghi CAS và giữ scope theo chủ sở hữu.
- Tiến độ chỉ đổi completed trên các hàng lịch đã gán. Chữ ký tasks-v2 thay đổi khi số tuần/số buổi đổi; kế hoạch mới được phân lại. Giờ là tham khảo và không dùng để chia nhỏ nhiệm vụ.
- Nếu có câu phỏng vấn được gán, giữ cùng buổi khởi đầu với bài đọc/thực hành để không mất luồng luyện đã có.
- Minh họa cúp SVG và thư viện pháo hoa có sẵn được dùng lại. Thông báo đặt trong dialog đang mở để nút đóng vẫn thao tác được, không cướp focus, tự ẩn sau 8 giây; chế độ giảm chuyển động vẫn hiển thị lời chúc mừng.

## Kết quả kiểm tra

- 48 test Python đạt (learning path, mục tiêu luyện tập, chuyển buổi, phân lịch, template và Kho câu hỏi); 92 test JavaScript đạt.
- 6 nhóm trình duyệt đạt, không có lỗi JavaScript. Kiểm tra mark bài trước lịch, trạng thái hoàn thành ở tuần gốc, chúc mừng sau lưu, nút sang ngày, reload giữ chỉ số buổi, từ chối chuyển sớm/lặp, thay 4→8 tuần, giảm chuyển động và mobile không tràn ngang.
- Bằng chứng: [hoàn thành bài học](../../outputs/daily-exit-2026-12-13/lesson-celebration.png), [bài làm trước lịch](../../outputs/daily-exit-2026-12-13/future-lesson-completed.png), [chuyển ngày](../../outputs/daily-exit-2026-12-13/daily-completion-next.png), [mobile](../../outputs/daily-exit-2026-12-13/daily-completion-mobile.png).
- Bổ sung tag độ khó cạnh tag kỹ năng trong Kho câu hỏi, giữ số tiêu chí riêng; 2 test trang và kiểm tra trình duyệt desktop/mobile đạt.
