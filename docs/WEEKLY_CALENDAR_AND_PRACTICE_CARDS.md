# Lịch theo thời hạn và thẻ luyện tập

## Yêu cầu và hướng triển khai

1. View: thẻ ở trang Mô phỏng kỹ thuật (hub Replay) và Kho câu hỏi dùng cùng nền, viền, radius, typography, footer hành động như thẻ lesson. Giữ nội dung nguồn, điểm và liên kết hiện có.
2. Trạng thái: Kho câu hỏi hiện Đã làm/Chưa làm từ bài đã nộp của đúng chủ sở hữu; xem câu hỏi hoặc lưu nháp không tính. Hub Replay phân biệt bài gốc đã nộp với việc đã mở Replay; không gọi việc mở Replay là hoàn thành bài.
3. Lịch luôn có đủ số tuần cấu hình, kể cả chưa có nhiệm vụ. Ô tuần chỉ hiển thị Tuần N và khoảng ngày; không hiển thị số việc/phút. Ngày bắt đầu cố định theo ngày tạo/áp dụng kế hoạch (giờ Việt Nam), không trôi khi reload.
4. Service chia công việc còn lại theo quỹ từng tuần và số tuần cấu hình, thay vì dồn hết vào tuần đầu. Không vượt phút/buổi. Khi thiếu thời gian, giữ công việc vượt hạn và cảnh báo; không cắt bỏ bài. Không tạo nhiệm vụ giả nếu công việc quá ít.
5. Mỗi lần áp dụng thay đổi giờ/tuần hoặc số tuần, tạo và tải lại kế hoạch; số ngày học thay đổi thì phép chiếu lịch tính lại theo mục tiêu hiện hành. Chỉ thao tác thanh chọn chưa áp dụng không ghi đè kế hoạch.

## Thuật toán phân bổ

Tính tổng phút công việc còn lại. Phân ngân sách từng tuần gần đều trong thời hạn, giới hạn bởi phút/buổi × ngày/tuần. Trong mỗi tuần, tiếp tục chia từng nhiệm vụ theo ngân sách buổi, giữ thứ tự tiên quyết và định danh bài. Các phần là ước tính, không tự đánh dấu hoàn thành. Bài hoàn thành hôm nay và câu phỏng vấn đã gán được bảo toàn.

## Kiểm thử

Kiểm tra tổng phút không mất, giới hạn buổi, đủ tuần 4/8, phân bổ khi thay giờ/tuần, reload giữ ngày, trạng thái bài nộp tách khỏi nháp và quyền riêng tư giữa hai tài khoản. Kiểm tra UI desktop/mobile, chọn tuần/buổi, mở bài và các luồng lưu/thoát.

## Kết quả triển khai

- Đã dùng các token thiết kế hiện có và hướng dẫn UI/UX Pro Max về trạng thái chọn, phân cấp thông tin và responsive. Không đổi theme toàn app.
- Tổng phút được bảo toàn; lịch phân bổ lại trong thời hạn và có schedule_overflow_weeks để báo phần vượt hạn. Với quá ít nội dung, tuần trống vẫn hiện, không tự sinh nội dung giả.
- Thẻ Đã làm dựa trên bài nộp thật của chủ sở hữu. Bản dịch VI/EN được liên kết qua question-family đã duyệt. Replay có trạng thái riêng Đã mở/Chưa mở.
- Ngày bắt đầu được lưu cùng kế hoạch; kế hoạch cũ lấy ngày tạo làm mốc. Ngày kết thúc tuần = ngày bắt đầu + 6 ngày.
- Đã đạt 56 test Python trong các nhóm learning path, daily schedule, question controller/page, replay và template; 92 test JavaScript. Sau tinh chỉnh nhãn/CSS/cảnh báo đã chạy lại 21 test daily/template đạt.
- Script trình duyệt đạt 5 nhóm kiểm tra, không có lỗi JavaScript; có kiểm tra cấu hình 4/8 tuần, reload giữ ngày, mở bài/câu hỏi và giao diện Replay ở 390px.

Bằng chứng: [lịch tuần 8](../../outputs/daily-exit-2026-12-13/configured-eight-weeks.png), [Kho câu hỏi](../../outputs/daily-exit-2026-12-13/question-bank-cards.png), [Replay](../../outputs/daily-exit-2026-12-13/replay-cards.png), [Replay mobile](../../outputs/daily-exit-2026-12-13/replay-cards-mobile.png).

## Bộ lọc trạng thái Kho câu hỏi

- Thêm nhóm nút Tất cả / Đã làm / Chưa làm căn phải hàng kết quả. Trên mobile nhóm nút tự xuống dòng và vẫn căn phải.
- Dữ liệu lọc dựa trên practiced từ bài đã nộp; kết hợp với tìm kiếm, dạng câu hỏi và độ khó. Số kết quả và trạng thái rỗng cập nhật theo tất cả điều kiện.
- Trạng thái được lưu trong query completion, giữ lại sau reload. Nút xóa bộ lọc đặt lại trạng thái về Tất cả.
- Nhãn Đã làm dùng token trạng thái xanh lá, Chưa làm dùng token xám; vẫn có chữ để nhận biết ngoài màu sắc. Nhóm nút có aria-pressed và focus bàn phím.
- Đã đạt 19 test trang/template và 92 test JavaScript. Script trình duyệt kiểm tra đủ ba trạng thái, reload, số lượng thẻ, căn phải và không tràn ngang trên màn hình 390px.

Cập nhật mới nhất: [Hoàn thành bài học và chuyển ngày](STUDY_DAY_COMPLETION.md) thay thế cách phân lịch theo tổng phút nêu phía trên. Hiện chia theo nhiệm vụ thực, số tuần và số buổi; phút chỉ là tham khảo.
