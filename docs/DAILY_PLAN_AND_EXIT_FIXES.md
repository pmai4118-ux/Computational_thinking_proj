# Lịch học và thoát phiên

## Phạm vi triển khai

- Giữ nền dev và hệ màu/font hiện tại.
- Lịch tuần hiển thị việc đọc, bài luyện và thời lượng từng buổi thay vì chỉ tên lesson.
- Đổi nút Duyệt bài học thành Lộ trình hôm nay, mở danh sách hôm nay.
- Hộp thoát có Tiếp tục làm bài, Thoát không lưu, Lưu và thoát. Không xóa bài đã nộp.
- Thay đổi số ngày học có hiệu lực ngay, giữ nguyên số ngày đã luyện.
- Quỹ thời gian ít: chia việc dài thành các buổi nhỏ, tăng số buổi/tuần dự kiến cần học; không tự đánh dấu hoàn thành phần chưa học.
- Dùng cùng dữ liệu phân bổ cho danh sách hôm nay và tuần. Cập nhật sau khi lưu cấu hình.

## Kiểm tra

Kiểm tra phân bổ không vượt quỹ mỗi buổi, tổng thời lượng bảo toàn, thay đổi mục tiêu, autosave khi thoát, lịch sử và hiển thị VI/EN. Dùng fixture riêng cho kiểm tra ứng dụng.

## Thiết kế

Áp dụng ui-ux-pro-max cho nhóm việc theo tuần/buổi, nhãn thời lượng ước tính, hành động rõ ràng và điều khiển bàn phím. Tái sử dụng token dev, giảm chữ phụ và không thêm hệ theme mới.

## Kết quả

- Đã triển khai lịch nhiều tuần với danh sách việc cụ thể theo buổi, mở/thu gọn từng tuần.
- Nút Lộ trình hôm nay mở tab hôm nay; giữ định dạng Markdown ở tên nhiệm vụ.
- Hai lựa chọn thoát tách biệt; thao tác bỏ nháp đợi autosave đang chạy kết thúc rồi xóa nháp hiện tại. Bài đã nộp và lịch sử đã lưu trước đó được giữ.
- Số ngày học thay đổi ngay; dữ liệu thay đổi đã hẹn từ bản cũ cũng được áp dụng khi đọc.
- Phân bổ dùng số phút mỗi buổi làm tròn xuống để không vượt quỹ tuần. Quỹ ít làm tăng số buổi và tuần dự kiến.
- Các phần việc là phân bổ thời gian ước tính; hoàn thành vẫn theo mục người dùng tự đánh dấu, chưa đo số phút học thực tế từng phần.

Kiểm tra: 59 test Python đạt; bộ JavaScript 91 test đạt; 5 luồng trình duyệt fixture đạt, gồm phân bổ ít giờ, danh sách tuần, cập nhật mục tiêu và hai kiểu thoát. Có thêm kiểm tra lại tập mục tiêu/phân bổ sau khi hoàn thiện giữ tiến độ hôm nay.

Bằng chứng: [kết quả trình duyệt](../../outputs/daily-exit-2026-12-13/results.json). Script tái chạy: scripts/check_daily_exit.cjs (cần PLAYWRIGHT_MODULE_PATH).

## Cập nhật lịch tuần và nội dung Markdown

- Khung Kế hoạch học đổi thành lịch chọn tuần, phân trang 12 tuần để giữ giao diện gọn.
- Bấm tuần mở riêng nhiệm vụ tuần đó; mỗi buổi là một cột có tổng thời lượng và nút Mở trên từng việc. Mobile xếp một cột.
- Tuần này X/Y ngày là tag văn bản; gỡ nút và tab Phân bổ theo tuần. Lộ trình hôm nay vẫn mở danh sách hôm nay.
- Tên nhiệm vụ, tiêu đề lesson, tài liệu và xem trước được render inline Markdown nhất quán. Các special method Python như __enter__, __exit__, __repr__ được hiển thị bằng inline code và giữ nguyên định danh.
- Bộ renderer hỗ trợ thêm chữ đậm dùng hai dấu gạch dưới và định dạng lồng nhau. Bài nộp và offset bằng chứng vẫn dùng renderer riêng.
- Skill ui-ux-pro-max được áp dụng qua hướng dẫn Active State: tuần đã chọn có trạng thái aria-pressed và viền/nền rõ; điều khiển dùng button thật, có focus và hỗ trợ bàn phím.

Kiểm tra cập nhật: 39 test Python và 92 test JavaScript đạt. Script trình duyệt có kiểm tra số cột theo buổi, mở lesson, tên __enter__ trong dữ liệu thực, bố cục mobile và các luồng lưu/thoát đã có. Kết quả 5 luồng đạt, không có JavaScript error.

Ảnh: [cột theo buổi trên desktop](../../outputs/daily-exit-2026-12-13/weekly-tasks.png), [mobile](../../outputs/daily-exit-2026-12-13/weekly-columns-mobile.png).
